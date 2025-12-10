import logging
import os
import sys
from pathlib import Path

import pandas as pd
import numpy as np

from .competitors import load_competitors
from .io_spreadsheet import parse_race_dataframe, write_input_template, read_races_from_workbook
from .utils import write_spreadsheet, create_unique_ids, non_finish_codes

# ##############################################################
logger = logging.getLogger(__name__)
handler = logging.StreamHandler(sys.stdout)
formatter_str: str = '%(levelname)-8s:%(filename)-15s:%(lineno)4d: %(funcName)-12s: %(message)s'
formatter = logging.Formatter(formatter_str)
handler.setFormatter(formatter)
logger.addHandler(handler)
logger.setLevel(logging.DEBUG)  # DEBUG, INFO, WARNING, ERROR

# ##############################################################


class Races:
    """Races are result for each boat but grouped together for a series.
    Total number of boats determines penalty points for DSQ etc.
    Also manages Performance and Handicapping:
      Harmonic Mean of Corrected Elapsed times is the reference Elapsed Time
      used for handicapping.
    Also contains progressive series scores.
    Note: Series focusses on managing drops and proper scoring using RRS A8.
    """

    def __init__(self, name: str, race_series_workbook: str):
        """
        To get one race: race1 = self.df_races.loc[2] # Race 2
        # To look at all races:
        for race_no, df_race in df.groupby(level="Race No"):
          pass

        """
        self.name = name
        self.race_series_workbook = Path(race_series_workbook)
        self.df_competitors: pd.DataFrame = load_competitors(self.race_series_workbook)
        logger.debug(f'self.competitors \t= \n{self.df_competitors}')
        self.races: list = []  # Raw data.
        self.df_races: pd.DataFrame  # multi-index ["Race No", "ID"] # Working data.
        # self.df_series: pd.DataFrame  # series results
        # logger.debug(f'Race series file \t= "{self.race_series_file}"')

    def read_races_from_workbook(
        self,
        is_members_only: bool = False,
    ):
        """Read all races from the work book.  Optionally ignore participation in races
        by non-members.

        :param is_members_only: 
        :returns: 
        """
        self.races = read_races_from_workbook(self.df_competitors, self.race_series_workbook)
        self.races_to_df()
        if is_members_only:
            # df_competitors has index = ID
            ids_to_remove = self.df_competitors.index[self.df_competitors["Include"] != "YES"].tolist()
            self.df_competitors = self.df_competitors.drop(index=ids_to_remove, errors="ignore")
            self.df_races = self.df_races.drop(index=ids_to_remove, level="ID", errors="ignore")
        logger.warning('FIXME: Maybe this belongs later?')
        mask = self.df_races["Elapsed Time"].isna()
        self.df_races.loc[mask, "Status"] = "DNC"
        # cols_to_fill = ["Finish Time", "Elapsed Time"]
        # for col in cols_to_fill:
        #     self.df_races[col] = self.df_races[col].fillna("DNC")
        return

    # def read_race_sheets(self, required_cols=None):
    #     """Read all sheets named 'Race 1', 'Race 2', ... until none found."""
    #     path = self.race_series_workbook
    #     self.races = {}
    #     i = 1
    #     while True:
    #         sheet_name = f"Race {i}"
    #         try:
    #             df = pd.read_excel(path, sheet_name=sheet_name)
    #         except ValueError:
    #             # pandas raises ValueError if sheet doesn't exist
    #             break
    #         if df is None:  # no data rows
    #             logger.error(f'Missing data rows in "{sheet_name}" in workbook {self.race_series_workbook}')
    #             break
    #         # Optionally, check for required columns
    #         if required_cols and not set(required_cols).issubset(df.columns):
    #             return None
    #         # optional: require key columns to exist
    #         # required_cols = {"Sail No", "Finish Time"}
    #         # if not required_cols.issubset(df.columns):
    #         #     return None  # invalid format
    #         self.races[i] = df
    #         logger.debug(f'Read sheet: "{sheet_name}"')
    #         i += 1
    #     return

    # def add_race(self, race_number: int, sheet_name: str):
    #     df_race = parse_race_dataframe(self.df_competitors, race_number, workbook_path=self.race_series_workbook, sheet_name=sheet_name)
    #     # Assign positions and points
    #     # df_race = self._assign_positions(df_race)
    #     # Store in the races dict
    #     self.races[race_number] = df_race
    #     # df_race["Race No"] = race_number
    #     create_unique_ids(df_race, self.race_series_workbook, sheetname=sheet_name)
    #     df_race.insert(0, "ID", df_race.pop("ID"))  # move ID column after "Race No"
    #     # logger.debug(f'df_race \t= \n{df_race}')
    #     return

    def races_to_df(
        self,
        is_sort: bool = False,
    ):
        """Combines all races into a single multi-index DataFrame.
        Use groupby etc to get data for one boat or race.
        e.g.
          df.groupby("ID")["Elapsed"].sum()
          df.groupby("Race No")["Elapsed"].agg(lambda x: hmean(x))
          df[df["ID"] == "2872"]
        :param is_sort: if True sort on boat ID then race.
        """
        # This is a multi-index dataframe:
        # Alter keys to be IDs for boats in each race.
        # self.df_races = pd.concat([df_race.set_index("ID") for df_race in self.races.values()], keys=self.races.keys(), names=["Race No", "ID"])  #.sort_index()
        # logger.debug(f'Multi-Index Format ["Race No", "ID"] \t= \n{self.df_races}')

        # This is a multi-index dataframe:
        # self.df_races = (pd.concat(self.races, keys=range(1, len(self.races) + 1)).set_index("ID", append=True).drop(columns=["ID"]))
        # self.df_races.index.names = ["Race", "ID"]

        df_all = pd.concat(self.races, keys=range(1, len(self.races) + 1), names=["Race"], ignore_index=False)
        df_all = df_all.reset_index(level=1, drop=True)  # drops the default row indexes.
        df_all = df_all.set_index("ID", append=True)
        df_all.index.names = ["Race No", "ID"]  # final MultiIndex
        self.df_races = df_all

        # logger.debug(f'self.df_races \t= \n{self.df_races}')
        # Drop ID only if present
        # if "ID" in self.df_races.columns:
        #     self.df_races = self.df_races.drop(columns=["ID"])
        return self.df_races

    def assign_positions(self) -> None:
        self._assign_positions(is_handicap=False)
        self._assign_positions(is_handicap=True)
        return

    def _assign_positions(
        self,
        is_handicap: bool = False,
    ) -> None:
        """
        Assign positions and low-point scores for each race based on elapsed or corrected times.

        Operates in-place on ``self.df_races``, which must have a MultiIndex with levels ("Race No", "ID").

        Positions and points are stored in new columns named f"{result_prefix}Position" and f"{result_prefix}Points".
        If discard_count > 0, an additional column f"{result_prefix}Discard" is created.

        Ties are given equal positions and average points (e.g. two tied for 2nd each receive 2.5 points).
        Non-finishers (e.g. DNS, DNF, DSQ) receive points equal to number_of_finishers + 1.

        

        :param time_col: Name of the column containing race times (e.g. "Elapsed" or "Corrected Elapsed").
        :param result_prefix: Prefix for output column names (e.g. "Scratch" or "Handicap").
        :param non_finish_codes: Optional list of result codes indicating non-finishers.  Defaults to ["DNS", "DNF",
            "OCS", "RET", "DSQ"].
        :param discard_count: Number of worst results to discard per competitor.  Default is 0 (no discards).

        :return: None.  Updates self.df_races in place with calculated positions, points, and optional discard flags.
        """
        time_col = "Corrected Elapsed" if is_handicap else "Elapsed"
        result_prefix = "Handicap " if is_handicap else ""

        if non_finish_codes is None:
            raise ValueError(f'Bad or missing non_finish_codes = {non_finish_codes}')

        df = self.df_races.copy()
        if not isinstance(df.index, pd.MultiIndex) or "Race No" not in df.index.names:
            raise ValueError("df_races must have MultiIndex with 'Race No' as one level")

        placing_col = f"{result_prefix}Placing"
        pts_col = f"{result_prefix}Points"

        df[placing_col] = pd.NA
        df[pts_col] = pd.NA

        def non_empty(df):
            """Only non-empty columns."""
            return df.loc[:, df.notna().any()]

        # --- Assign positions within each race ---
        for race_no, df_race in df.groupby(level="Race No", sort=False):
            df_race = df_race.copy()

            valid_mask = df_race["Valid"]
            df_valid = df_race.loc[valid_mask].sort_values(time_col)

            # Assign positions with ties handled (average position)
            logger.warning('FIXME: Check tie breaking.')
            if not df_valid.empty:
                # logger.debug(f'df_valid \t= \n{df_valid}')
                df_valid[placing_col] = (
                    df_valid[time_col].rank(method="min")  # position numbers (ties share same rank)
                    .astype("Int64"))
                # Points with tie averaging (low-point)
                df_valid[pts_col] = (df_valid[time_col].rank(method="average"))

            df_non_finishers = df_race[~valid_mask]
            df.loc[df_non_finishers.index, placing_col] = df.loc[df_non_finishers.index, "Status"]
            non_finisher_points = len(self.df_competitors) + 1
            df.loc[df_non_finishers.index, pts_col] = non_finisher_points

            # Combine back
            # df.update(pd.concat([df_valid, df_non_finishers]))
            df.update(pd.concat([non_empty(df_valid), non_empty(df_non_finishers)]))
        # Update in place:
        self.df_races[[placing_col, pts_col]] = df[[placing_col, pts_col]]
        return

    def slice_races(self, n_races: int) -> pd.DataFrame:
        """
        Use this for progressive scoring.
        :param n_races: count in slice.
        :returns: 1...n of df_races
        """
        n_available = len(self.df_races)
        if n_races > n_available:
            logger.warning(f"n_races {n_races} is larger than available races {n_available}")
            n_races = n_available
        return self.df_races.head(n_races)

    @classmethod
    def write_input_template(cls, filename="Sail_Racing-Template.xlsx", num_races=3) -> bool:
        """
        Write an template with multiple sheets:
        - 'Competitors'
        - 'Race 1', 'Race 2', ..., 'Race N'
        """
        return write_input_template(filename=filename, num_races=num_races)


if __name__ == "__main__":
    # write_input_template()
    series = Races("", race_series_workbook="Race_Series.xlsx")
    series.add_race(1, "Race 1")

    # series.add_race_from_excel(2, "Race_Series.xlsx", "Race 2")
    # Optionally fill RDG points manually before series computation
    #series.races[2].loc[series.races[2]["Sail No"] == "1234", "RDG"] = 2.0

    # Compute series summary with 1 discard
    # df_summary = series.compute_series(discards=1)
    # write_spreadsheet(df_summary, "Series_Results.xlsx", sheet_name="Results", index=False)
    # #    df_summary.to_excel("Series_Results.xlsx", index=False)
    # logger.debug(f'df_summary \t= \n{df_summary}')

    # Compute cross-race handicapping
    # df_handicap = series.cross_race_handicap(average_corrected_ratio)
    # logger.debug(f'df_handicap \t= \n{df_handicap}')
