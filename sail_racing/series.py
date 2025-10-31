import logging
import os
import sys
from pathlib import Path

import pandas as pd

from .competitors import load_competitors
from .io_spreadsheet import add_race_from_excel, write_input_template
from .utils import write_spreadsheet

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
        self.race_series_workbook = Path(race_series_workbook)
        self.competitors = load_competitors(self.race_series_workbook)
        self.races = {}  # dict: key = race_number, value = race DataFrame
        # logger.debug(f'Race series file \t= "{self.race_series_file}"')

    def add_race(self, race_number: int, sheet_name: str):
        df_race = add_race_from_excel(self.competitors, race_number, workbook_path=self.race_series_workbook, sheet_name=sheet_name)
        # Assign positions and points
        df_race = self._assign_positions(df_race)
        # Store in the races dict
        self.races[race_number] = df_race

    def _assign_positions(self, df_race: pd.DataFrame) -> pd.DataFrame:
        """
        Assign positions and low-point scoring for a single race,
        including DSQ/DNF/DNS/etc. and optional RDG points.
        """
        non_finish_codes = ["DNS", "DNF", "OCS", "RET", "BFD", "UFD", "DSQ"]

        # Ensure all non-finish codes are capitalized
        df_race["Status"] = df_race["Status"].str.upper().fillna("OK")
        df_race.loc[~df_race["Status"].isin(non_finish_codes), "Status"] = "OK"

        # Apply handicap-adjusted corrected times if yardstick exists
        df_race["Corrected Elapsed"] = df_race.apply(lambda row: row["Corrected Elapsed"] if pd.notnull(row["Corrected Elapsed"]) else None, axis=1)

        # Finishers
        finishers: pd.DataFrame = pd.DataFrame(df_race[df_race["Status"] == "OK"])  # .copy()
        finishers = finishers.sort_values("Corrected Elapsed")
        finishers["Placing"] = range(1, len(finishers) + 1)
        finishers["Points"] = finishers["Placing"]

        df_race.loc[finishers.index, ["Placing", "Points"]] = finishers[["Placing", "Points"]]

        # Non-finishers get points = number of finishers + 1
        penalty_points = len(finishers) + 1
        df_race.loc[df_race["Status"].isin(non_finish_codes), "Points"] = penalty_points
        df_race.loc[df_race["Status"].isin(non_finish_codes), "Placing"] = None

        # Apply RDG points if specified
        if "RDG" in df_race.columns:
            df_race.loc[df_race["RDG"].notnull(), "Points"] = df_race.loc[df_race["RDG"].notnull(), "RDG"]

        return df_race

    def compute_series(self, discards: int = 0) -> pd.DataFrame:
        """
        Combine all races to compute series totals, apply discards, and rank competitors.
        """
        combined = pd.concat(self.races.values(), keys=self.races.keys(), names=["Race Number"])
        combined = combined.reset_index(level="Race Number").reset_index(drop=True)

        pivot = combined.pivot_table(index=["Sail No", "Boat Name", "Helm", "Club"], columns="Race Number", values="Points", aggfunc="first")

        pivot["Total Points"] = pivot.sum(axis=1)
        if discards > 0:
            pivot["Net Points"] = pivot.apply(lambda row: row.sort_values().iloc[:-discards].sum(), axis=1)
        else:
            pivot["Net Points"] = pivot["Total Points"]

        pivot = pivot.sort_values("Net Points").reset_index()
        pivot.insert(0, "Rank", pd.Series(range(1, len(pivot) + 1)))
        return pivot

    def cross_race_handicap(self, formula=None) -> pd.DataFrame:
        """
        Example placeholder for cross-race handicapping calculations.
        - formula: a function accepting a DataFrame of all races and returning a modified column.
        """
        combined = pd.concat(self.races.values(), keys=self.races.keys(), names=["Race Number"])
        combined = combined.reset_index(level="Race Number").reset_index(drop=True)
        if formula:
            combined["Handicap"] = formula(combined)
        return combined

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
    df_summary = series.compute_series(discards=1)
    write_spreadsheet(df_summary, "Series_Results.xlsx", sheet_name="Results", index=False)
    #    df_summary.to_excel("Series_Results.xlsx", index=False)
    logger.debug(f'df_summary \t= \n{df_summary}')

    # Compute cross-race handicapping
    df_handicap = series.cross_race_handicap(average_corrected_ratio)
    logger.debug(f'df_handicap \t= \n{df_handicap}')
