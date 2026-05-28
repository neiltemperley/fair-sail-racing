import logging
import sys
from dataclasses import dataclass

import numpy as np
import pandas as pd

from fair_sail_racing.schema import Code, Col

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
class HandicapModel:

    def assign_blend_factors(self, df_races: pd.DataFrame,
                             n_her_required: int) -> pd.DataFrame:
        raise NotImplementedError(
            'Subclasses must implement "assign_blend_factors()"')

    def calc_handicap_data(self, df_competitors: pd.DataFrame,
                           df_races: pd.DataFrame):
        raise NotImplementedError(
            'Subclasses must implement "calc_handicap_data()"')

    def log_performance_to_performance(self, log_performance):
        """Convert log value back to peformance
        :param log_performance: float or vector
        :returns: 
        """
        return (np.exp(log_performance) - 1)

    def _calculate_her(self, df_races: pd.DataFrame,
                       n_her_required: int) -> pd.DataFrame:
        """
        Calculate which races will be Handicap Establishment Races.
        For each boat, these are the first n_her_required races that have valid finishes.
        Updates df_races with extra columns indicating HER status.
        _, n_her_required = self.series.handicap_settings.get_discards_allowed(race_count=len(self.series.df_races))
     
        :param df_races: 
        :param n_her_required: 
        :returns: modified df_races Col.VALID_COUNT and Col.NOMINAL_HER added.

        """
        # if self.fleet is not FleetType.HANDICAP:
        #     logger.warning(f'Call to calculate_her() without handicap.')
        #     return
        # _, n_her_required = self.series.handicap_settings.get_discards_allowed(race_count=len(self.series.df_races))
        # logger.debug(f'n_her_required \t= {n_her_required}')

        df_work = df_races.copy()
        # with pd.option_context("display.max_rows", 10, "display.max_columns", None, "display.width", 0, "display.max_colwidth", None, "display.precision", 3, "display.expand_frame_repr", False): # yapf: disable
        #     logger.debug(f'df_work \t= \n{df_work}')
        # logger.debug(f'df_work[Col.VALID).dtype    \t= \n{df_work[Col.VALID].dtype}')
        # logger.debug(f'df_work[Col.VALID].head(10) \t= \n{df_work[Col.VALID].head(10)}')

        # --------------------------------------------------------------
        # Numpy sum won't work on pandas dtype:
        # df_work[Col.VALID_PLACING_TIME] = df_work[Col.VALID_PLACING_TIME].astype(bool)
        logger.warning('FIXME: OLD CODE....')
        # df_work[Col.VALID_COUNT] = df_work.groupby(level=Col.ID)[Col.VALID_PLACING_TIME].cumsum() # yapf: disable

        valid_time = df_work[Col.TIME_YARDSTICK_HANDICAP_REDRESS].notna()
        df_work[Col.VALID_COUNT] = (
            valid_time.groupby(level=Col.ID).cumsum()
        )

        # --------------------------------------------------------------
        # Note: We convert a Redress RDG into a revised finishing time for handicapping.
        # This means that a result with an Col.SCORING_PENALTY_OR_REDRESS == "RDG" is a valid HER
        logger.warning('FIXME: ')
        mask_rdg = (df_work[Col.SCORING_PENALTY_OR_REDRESS] == Code.REDRESS)
        # is_valid_for_her = df_work[Col.VALID_PLACING_TIME] | mask_rdg
        is_valid_for_her = df_work[Col.TIME_YARDSTICK_HANDICAP_REDRESS].notna() # | mask_rdg
        df_work[Col.NOMINAL_HER] = (
            is_valid_for_her
            & (df_work[Col.VALID_COUNT] <= n_her_required))

        with pd.option_context("display.max_rows", None, "display.max_columns", None, "display.width", 0, "display.max_colwidth", None, "display.precision", 3, "display.expand_frame_repr", False): # yapf: disable
            logger.debug(f'df_work \t= \n{df_work}') # yapf: disable
        logger.warning('FIXME: Remove PDB!')
        import pdb; pdb.set_trace()  #### FIXME PDB #### yapf: disable

        # --------------------------------------------------------------
        df_work[Col.FIRST_VALID_PRE_RACE_HANDICAP] = False
        df_work[Col.FIRST_VALID_PRE_RACE_HANDICAP] = (df_work[Col.VALID_COUNT] == n_her_required+1)

        her_counts: pd.Series = pd.Series(df_work.groupby(level=Col.ID)[Col.NOMINAL_HER].sum())
        assert her_counts.le(
            n_her_required).all(), "A boat has more HERs scored than allowed"

        # df_placings = pd.DataFrame(index=df_work.index)
        # df_placings[Col.NOMINAL_HER] = df_work[Col.NOMINAL_HER]

        # self.df_placings = self.df_placings.assign(xHER=df_work[Col.NOMINAL_HER]) # write back
        # with pd.option_context("display.max_rows", 10, "display.max_columns", None, "display.width", 0, "display.max_colwidth", None, "display.precision", 3, "display.expand_frame_repr", False): # yapf: disable
        #     logger.debug(f'df_work \t= \n{df_work}')
        #     logger.debug(f'df_placings \t= \n{df_placings}')
        return df_work

    def race_statistics_OLD(self, df_races, race_n, ids_valid, read_name: str,
                        write_name: str):
        """Helper  function
        :param df_races: 
        :param race_n: 
        :param ids_valid: 
        :param read_name: 
        :param write_name: 
        :returns: 
        """
        subset = df_races.loc[(race_n, ids_valid), f"{read_name}"]
        mean = subset.mean() if not subset.empty else np.nan
        std = subset.std() if not subset.empty else np.nan
        df_races.loc[(race_n, ids_valid), f"{write_name} Mean"] = mean
        df_races.loc[(race_n, ids_valid), f"{write_name} Std Devn"] = std

    def performance_mean_abs_deviation_OLD(self, df_race: pd.DataFrame):
        """Mean Absolute Deviation.
        Shows how well handicapping is working.
        Absolute Deviation is less liable to be affected by outliers than a variance-style residual.
        

        :param df_race: 
        :returns: 

        """
        # Expected vs Predicted
        deviations = df_race[Col.PERFORMANCE_RACE_SCRATCH] - df_race[Col.HANDICAP_PRE_RACE]
        mad = deviations.abs().mean()
        # Alternative [more robust in large fleets.]
        #median_residual = deviations.median()
        #mad = (deviations - median_residual).abs().median()
        return mad

    def carry_forward_by_id(
        self,
        df: pd.DataFrame,
        *,
        race_from: int,
        race_to: int,
        src_col: str,
        dst_col: str,
        initialise: object = np.nan,
    ) -> None:
        """Carry values forward from one race to the next by ID.

        Assumes df has a MultiIndex: (Col.RACE_NO, Col.ID).

        - Values are aligned by ID
        - Missing IDs are skipped
        - Extra IDs are left initialised
        - Never raises KeyError or length-mismatch errors

        :param df: 
        :param race_from: 
        :param race_to: 
        :param src_col: 
        :param dst_col: 
        :param initialise: 
        :returns: 

        """

        idx = pd.IndexSlice

        # --- Initialise destination race
        df.loc[idx[race_to, :], dst_col] = initialise

        # --- Source values
        src = df.loc[idx[race_from, :], src_col]

        if src.empty:
            logger.warning(f"No source values to carry forward "
                           f"(race {race_from} → race {race_to})")
            return

        # --- Destination IDs
        dst_ids = df.loc[idx[race_to, :]].index.get_level_values(Col.ID)
        src_ids = src.index.get_level_values(Col.ID)

        # --- Align by ID
        common_ids = src_ids.intersection(dst_ids)

        if common_ids.empty:
            logger.warning(f"No common competitors between race {race_from} "
                           f"and race {race_to}")
            return

        # --- Assign aligned values
        df.loc[idx[race_to, common_ids],
               dst_col] = src.loc[idx[race_from, common_ids]].values

        # --- Domain-aware logging
        missing = set(src_ids) - set(dst_ids)
        extra = set(dst_ids) - set(src_ids)

        if missing:
            logger.warning(
                f"Competitors missing in race {race_to}: {sorted(missing)}")

        if extra:
            logger.info(f"New competitors in race {race_to}: {sorted(extra)}")
        return
