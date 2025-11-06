import logging
import os
import sys
from pathlib import Path

import pandas as pd

from .competitors import load_competitors
from .io_spreadsheet import add_race_from_excel, write_input_template
from .utils import write_spreadsheet, create_unique_ids

# ##############################################################
logger = logging.getLogger(__name__)
handler = logging.StreamHandler(sys.stdout)
formatter_str: str = '%(levelname)-8s:%(filename)-15s:%(lineno)4d: %(funcName)-12s: %(message)s'
formatter = logging.Formatter(formatter_str)
handler.setFormatter(formatter)
logger.addHandler(handler)
logger.setLevel(logging.DEBUG)  # DEBUG, INFO, WARNING, ERROR

# ##############################################################


class SailingSeries:

    def __init__(self, race_series_workbook: str):
        """
        To get one race: race1 = self.df_races.loc[2] # Race 2
        # To look at all races:
        for race_no, df_race in df.groupby(level="Race No"):
          pass

        """
        self.race_series_workbook = Path(race_series_workbook)
        self.competitors: pd.DataFrame = load_competitors(self.race_series_workbook)
        logger.debug(f'self.competitors \t= \n{self.competitors}')
        self.races = {}  # dict: key = race_number, value = race DataFrame. Raw data.
        self.df_races: pd.DataFrame  # multi-index ["Race No", "ID"] # Working data.
        # logger.debug(f'Race series file \t= "{self.race_series_file}"')

    def add_race(self, race_number: int, sheet_name: str):
        df_race = add_race_from_excel(self.competitors, race_number, workbook_path=self.race_series_workbook, sheet_name=sheet_name)
        # Assign positions and points
        # df_race = self._assign_positions(df_race)
        # Store in the races dict
        self.races[race_number] = df_race
        # df_race["Race No"] = race_number
        create_unique_ids(df_race, self.race_series_workbook, sheetname=sheet_name)
        df_race.insert(0, "ID", df_race.pop("ID"))  # move ID column after "Race No"
        # logger.debug(f'df_race \t= \n{df_race}')
        return

    def races_to_df(self, is_sort: bool = False):
        """Combines all races into a single long format flat DataFrame.
        Use groupby etc to get data for one boat or race.
        e.g.
          df.groupby("ID")["Elapsed"].sum()
          df.groupby("Race No")["Elapsed"].agg(lambda x: hmean(x))
          df[df["ID"] == "2872"]
        :param is_sort: if True sort on boat ID then race.
        """
        # This is a multi-index dataframe:
        # Alter keys to be IDs for boats in each race.
        self.df_races = pd.concat([df_race.set_index("ID") for df_race in self.races.values()], keys=self.races.keys(), names=["Race No", "ID"])  #.sort_index()
        # --------------------------------------------------------------
        # self.df_races["Valid"] = self.df_races["Status"].isin({"OK", "Finished"})  # add a valid column
        # --------------------------------------------------------------
        # logger.debug(f'All races and boats (long format) \t= \n{df}')
        # Test:
        # logger.debug(f'df[df["Sail No"] == 2872]        \t= \n{df[df["Sail No"] == "2872"]}')
        # --------------------------------------------------------------
        # logger.debug(f'Multi-Index Format ["Race No", "ID"] \t= \n{self.df_races}')
        return self.df_races

    def assign_positions(self, race_no: int, is_handicap: bool = False) -> None:
        """
        Assign positions and low-point scoring for a single race in a MultiIndex DataFrame
        (levels: Race No, ID), including DSQ/DNF/DNS/etc. and optional RDG points.

        Updates self.df_races in place.
        """
        time_key = "Corrected Elapsed" if is_handicap else "Elapsed"
        prefix = "Handicap " if is_handicap else ""

        non_finish_codes = ["DNS", "DNF", "OCS", "RET", "BFD", "UFD", "DSQ"]

        # Mask for the current race
        race_mask = self.df_races.index.get_level_values("Race No") == race_no

        # Ensure all non-finish codes are capitalized
        self.df_races.loc[race_mask, "Status"] = (self.df_races.loc[race_mask, "Status"].str.upper().fillna("OK"))
        self.df_races.loc[race_mask & ~self.df_races["Status"].isin(non_finish_codes), "Status"] = "OK"

        # Ensure Corrected Elapsed exists
        self.df_races.loc[race_mask, time_key] = (self.df_races.loc[race_mask, time_key].where(self.df_races.loc[race_mask, time_key].notnull()))

        # Finishers
        finishers_mask = race_mask & (self.df_races["Status"] == "OK")
        finishers = self.df_races.loc[finishers_mask].sort_values(time_key).copy()
        finishers[f"{prefix}Placing"] = range(1, len(finishers) + 1)
        finishers[f"{prefix}Placing"] = finishers[f"{prefix}Placing"].astype(int)
        finishers[f"{prefix}Points"] = finishers[f"{prefix}Placing"]

        # Update MultiIndex df
        self.df_races.loc[finishers.index, [f"{prefix}Placing", f"{prefix}Points"]] = finishers[[f"{prefix}Placing", f"{prefix}Points"]]

        # Non-finishers
        non_finish_mask = race_mask & self.df_races["Status"].isin(non_finish_codes)
        penalty_points = len(finishers) + 1
        self.df_races.loc[non_finish_mask, f"{prefix}Points"] = penalty_points
        self.df_races.loc[non_finish_mask, f"{prefix}Placing"] = None

        # Apply RDG points if present
        if "RDG" in self.df_races.columns:
            rdg_mask = race_mask & self.df_races["RDG"].notnull()
            self.df_races.loc[rdg_mask, f"{prefix}Points"] = self.df_races.loc[rdg_mask, "RDG"]
        return

    # def cross_race_handicap(self, formula=None) -> pd.DataFrame:
    #     """
    #     Example placeholder for cross-race handicapping calculations.
    #     - formula: a function accepting a DataFrame of all races and returning a modified column.
    #     """
    #     combined = pd.concat(self.races.values(), keys=self.races.keys(), names=["Race Number"])
    #     combined = combined.reset_index(level="Race Number").reset_index(drop=True)
    #     if formula:
    #         combined["Handicap"] = formula(combined)
    #     return combined

    @classmethod
    def write_input_template(cls, filename="Sail_Racing-Template.xlsx", num_races=3) -> bool:
        """
        Write an template with multiple sheets:
        - 'Competitors'
        - 'Race 1', 'Race 2', ..., 'Race N'
        """
        return write_input_template(filename=filename, num_races=num_races)


def cross_race_handicap(self, formula=None) -> pd.DataFrame:
    """
    Apply a cross-race handicapping calculation.
    formula: a function(df_combined) -> pd.Series or column
    """
    combined = pd.concat(self.races.values(), keys=self.races.keys(), names=["Race Number"])
    combined = combined.reset_index(level="Race Number").reset_index(drop=True)

    if formula:
        combined["Handicap"] = formula(combined)

    return combined


def average_corrected_ratio(df):
    avg_corrected = df.groupby("Sail No")["Corrected Elapsed"].transform("mean")
    return avg_corrected / df["Corrected Elapsed"].max()


if __name__ == "__main__":
    # write_input_template()
    series = SailingSeries(race_series_workbook="Race_Series.xlsx")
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
