import logging
import sys
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
import pandas as pd

from .io_spreadsheet import read_discards_from_workbook

#from .excel.sheets import DiscardsSheet

# ##############################################################
logger = logging.getLogger(__name__)
handler = logging.StreamHandler(sys.stdout)
formatter_str: str = '%(levelname)-8s:%(filename)-15s:%(lineno)4d: %(funcName)-12s: %(message)s'
formatter = logging.Formatter(formatter_str)
handler.setFormatter(formatter)
logger.addHandler(handler)
logger.setLevel(logging.DEBUG)  # DEBUG, INFO, WARNING, ERROR
# ##############################################################


@dataclass
class Discards:
    """Holds and applies discard rules.
    "If a boat has two or more equal worst scores, the score(s) for the race(s) sailed earliest in the series shall be
    excluded."
    """
    pattern: list[tuple[int, int, int]] = field(
        default_factory=list)  # ("To Race", "Discards")

    @classmethod
    def from_excel(cls, workbook_path: Path, sheet_name: str = "Discards"):
        df = read_discards_from_workbook(workbook_path, sheet_name)
        # Drop any rows without a valid "To Race", "Discards", "Extra Handicap Establishment Discards":
        df = df.dropna(subset=[
            "Up to and including Race", "Discards",
            "Extra Handicap Establishment Discards"
        ]).astype(int).sort_values("Up to and including Race")
        pattern = list(df.itertuples(index=False, name=None))
        # logger.debug(f'pattern \t= \n{pattern}')
        return cls(pattern)

    def get_discards_allowed(self, n_races: int) -> int:
        """Calc number of discards.

        :param n_races: 
        :returns: n discards
        """
        discards = 0
        # logger.warning('FIXME: Remove PDB!')
        # import pdb; pdb.set_trace()  #### FIXME PDB ####
        for min_races, n_scratch_discards, n_hcp_discards in self.pattern:
            if n_races <= min_races:
                discards = n_scratch_discards
                break
            else:
                continue
        logger.info(f'No. of races = {n_races}, No. of discards = {discards}.')
        return discards

    def apply_in_place_OLD(self,
                           df_races: pd.DataFrame,
                           is_handicap: bool = False):
        """Mark discards in df_races in place."""
        if not self.pattern:
            raise ValueError("Discard pattern not set!")

        result_prefix = "Handicap " if is_handicap else ""
        # Sort in-place, preserving MultiIndex
        df_races.sort_index(level=["ID", "Race No"], inplace=True)
        df_races[f"{result_prefix}Discard"] = False
        # logger.debug(f'df_races\t= \n{df_races}')

        # Group by boat ID
        for boat_id, df_boat in df_races.groupby(level="ID", sort=False):
            # points = df_boat[f"{result_prefix}Points"].to_numpy(dtype=float)
            # There should be no invalid points at this stage
            points = df_boat[f"{result_prefix}Points"].replace({
                pd.NA: np.nan
            }).to_numpy(dtype=float)
            valid_mask = np.isfinite(points)
            logger.debug(f'valid_mask \t= \n{valid_mask}')
            logger.debug(f'Length valid_mask \t= \n{len(valid_mask)}')
            logger.warning('FIXME: Maybe add assert here??')
            n_races = valid_mask.sum()
            n_discards = self.get_discards_allowed(n_races)
            if n_discards == 0:
                continue

            # Find which races to discard
            valid_indices = np.flatnonzero(valid_mask)  # should be all races?
            discard_local = np.argsort(points[valid_mask])[-n_discards:]
            discard_indices = valid_indices[discard_local]

            # Map to the original MultiIndex and mark
            discard_idx = df_boat.index[discard_indices]
            df_races.loc[discard_idx, f"{result_prefix}Discard"] = True
        # Sort back again:
        df_races = df_races.assign(
            _race_no=df_races.index.get_level_values("Race No"))
        df_races.sort_values(by=["_race_no", "Points"], inplace=True)
        df_races.drop(columns="_race_no", inplace=True)
        # logger.debug(f'df_races \t= \n{df_races}')
        return df_races

    # def calc_sort_accum_points(self, df_races: pd.DataFrame):
