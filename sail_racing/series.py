import logging
import sys
from datetime import datetime
from pathlib import Path
import re
import pandas as pd

# ##############################################################
logger = logging.getLogger(__name__)
handler = logging.StreamHandler(sys.stdout)
formatter_str: str = '%(levelname)-8s:%(filename)-15s:%(lineno)4d: %(funcName)-12s: %(message)s'
formatter = logging.Formatter(formatter_str)
handler.setFormatter(formatter)
logger.addHandler(handler)
logger.setLevel(logging.DEBUG)  # DEBUG, INFO, WARNING, ERROR
# ##############################################################


def to_capitalized_with_spaces(s):
    # Add spaces before internal capitals (e.g. FinishTime → Finish Time)
    s = re.sub(r'(?<=[a-z])([A-Z])', r' \1', s)
    # Replace underscores/hyphens with spaces
    s = re.sub(r'[_\-\s]+', ' ', s.strip())
    # Title Case
    return s.title()

    import pandas as pd

    # Read your CSV
    df = pd.read_csv("race_data.csv")

    # Normalize headers (use your preferred version)
    df.columns = (df.columns.str.strip().str.replace(r'[_\-]+', ' ', regex=True).str.replace(r'(?<=[a-z])([A-Z])', r' \1',
                                                                                             regex=True).str.split().str.join(' ').str.title())

    # Define your valid headers


def check_headers(df: pd.DataFrame, valid_headers: list[str], filename: Path, sheetname: str = ""):
    """Check expected headers are valid

    :param df: 
    :param valid_headers: valid headers
    :returns: True if all OK, else False.
    """
    # Compute issues
    missing_headers = [h for h in valid_headers if h not in df.columns]
    unexpected_headers = [h for h in df.columns if h not in valid_headers]
    # Report
    if missing_headers or unexpected_headers:
        s = "⚠️ Header name issues found"
        if filename:
            s += f" in file '{filename}'"
        if sheetname:
            s += f", in sheet '{sheetname}'"
        print(f'{s}:')
        if missing_headers:
            print("  Missing expected headers:", missing_headers)
        if unexpected_headers:
            print("  Unexpected or misspelt headers:", unexpected_headers)
    else:
        print("✅ All headers are valid!")
    return bool(missing_headers)


class SailingSeries:

    def __init__(self, competitors_file: str):
        self.competitors_file = Path(competitors_file)
        self.competitors = self._load_competitors()
        self.races = {}  # dict: key = race_number, value = race DataFrame
        logger.debug(f'self.competitors_file \t= "{self.competitors_file}"')

    def _load_competitors(self, sheet_name="Competitors") -> pd.DataFrame:
        """
        Load competitors from Excel or CSV.
        Must have: 'Sail No', 'Helm', 'Crew', 'Club', optional 'Yardstick'.
        """
        if self.competitors_file.suffix.lower() in [".xlsx", ".xls"]:
            df = pd.read_excel(self.competitors_file, sheet_name=sheet_name)
        else:
            df = pd.read_csv(self.competitors_file)
        # Ensure title case on all header names:
        df.columns = [to_capitalized_with_spaces(c) for c in df.columns]
        valid_headers = [
            #            "Race",
            "Sail No",
            "Helm",
            "Crew",
            "Club",
            #           "Finish Time",
            #          "Elapsed Time",
            #         "Start Time",
        ]
        if check_headers(df, valid_headers, self.competitors_file, sheetname=sheet_name):
            print("  Make sure the first row has the correct header names!")
            exit(1)
        #
        df["Sail No"] = df["Sail No"].astype(str)
        logger.debug(f'df \t= \n{df}')
        return df

    def _init_race_df(self) -> pd.DataFrame:
        """Create empty race DataFrame with proper dtypes."""
        return pd.DataFrame({
            "Race": pd.Series(dtype=pd.Int64Dtype()),  # nullable integer pd.Series(dtype="int"),
            "Sail No": pd.Series(dtype="str"),
            "Boat Name": pd.Series(dtype="str"),
            "Helm": pd.Series(dtype="str"),
            "Crew": pd.Series(dtype="str"),
            "Club": pd.Series(dtype="str"),
            "Start Time": pd.Series(dtype="datetime64[ns]"),
            "Finish Time": pd.Series(dtype="datetime64[ns]"),
            "Elapsed": pd.Series(dtype="float"),
            "Corrected": pd.Series(dtype="float"),
            "Points": pd.Series(dtype="float"),
            "Position": pd.Series(dtype="int"),
            "Status": pd.Series(dtype="str"),
        })

        # """Create empty race DataFrame with proper dtypes."""
        # dtypes = {
        #     "Sail No": str,
        #     "Helm": str,
        #     "Crew": str,
        #     "Club": str,
        #     "Start Time": "datetime64[ns]",
        #     "Finish Time": "datetime64[ns]",
        #     "Elapsed": float,
        #     "Corrected": float,
        #     "Points": float,
        #     "Position": pd.Int64Dtype(),
        #     "Status": str
        # }
        # return pd.DataFrame({col: pd.Series(dtype=dtype) for col, dtype in dtypes.items()})

    def add_race_from_excel(self, race_number: int, workbook: str, sheet_name: str):
        """
        Load race from Excel, calculate elapsed/corrected times,
        handle DNS/DNF/OCS, and store in self.races[race_number].
        """
        wb_path = Path(workbook)
        start_cell = pd.read_excel(wb_path, sheet_name=sheet_name, header=None, nrows=1)
        logger.debug(f'start_cell \t= \n{start_cell}')
        key, value = start_cell.iloc[0, 0], start_cell.iloc[0, 1]
        if str(key).lower() != "starttime":
            raise ValueError(f"Sheet {sheet_name} A1 must be 'StartTime'")
        start_time = datetime.strptime(str(value), "%H:%M:%S")

        df_race_raw = pd.read_excel(wb_path, sheet_name=sheet_name, skiprows=1)
        df_race_raw["Sail No"] = df_race_raw["Sail No"].astype(str)
        logger.debug(f'df_race_raw \t= \n{df_race_raw}')

        df_race = self._init_race_df()
        rows = []

        for _, row in df_race_raw.iterrows():
            sail = row["Sail No"]
            finish_str = str(row["Finish Time"]).strip().upper()
            comp = self.competitors[self.competitors["Sail No"] == sail].iloc[0]

            result = {
                "Sail No": sail,
                "Boat Name": comp.get("Boat Name", None),
                "Helm": comp["Helm"],
                "Crew": comp.get("Crew", None),
                "Club": comp.get("Club", None),
                "Start Time": start_time,
                "Finish Time": None,
                "Elapsed": None,
                "Corrected": None,
                "Points": None,
                "Position": None,
                "Status": "OK"
            }

            if finish_str in {"DNS", "DNF", "OCS"}:
                result["Status"] = finish_str
            else:
                finish_time = datetime.strptime(finish_str, "%H:%M:%S")
                elapsed = (finish_time - start_time).total_seconds()
                yardstick = comp.get("Yardstick", None)
                corrected = elapsed * 1000.0 / yardstick if yardstick else elapsed

                result.update({"Finish Time": finish_time, "Elapsed": elapsed, "Corrected": corrected})

            rows.append(result)

        df_race = pd.concat([df_race, pd.DataFrame(rows)], ignore_index=True)
        with pd.option_context("display.max_columns", None, "display.width", 0, "display.max_colwidth", None, "display.precision", 2,
                               "display.expand_frame_repr", False):
            logger.debug(f'df_race  \t= \n{df_race}')
        # Assign positions and points
        df_race = self._assign_positions(df_race)

        # Store in the races dict
        self.races[race_number] = df_race

    def _assign_positions(self, df_race: pd.DataFrame) -> pd.DataFrame:
        """
        Assign positions and low-point scoring for a single race,
        including DSQ/DNF/DNS/etc. and optional RDG points.
        """
        non_finish_codes = {"DNS", "DNF", "OCS", "RET", "BFD", "UFD", "DSQ"}

        # Ensure all non-finish codes are capitalized
        df_race["Status"] = df_race["Status"].str.upper().fillna("OK")
        df_race.loc[~df_race["Status"].isin(non_finish_codes), "Status"] = "OK"

        # Apply handicap-adjusted corrected times if yardstick exists
        df_race["Corrected"] = df_race.apply(lambda row: row["Corrected"] if pd.notnull(row["Corrected"]) else None, axis=1)

        # Finishers
        finishers: pd.DataFrame = pd.DataFrame(df_race[df_race["Status"] == "OK"])  # .copy()
        finishers = finishers.sort_values("Corrected")
        finishers["Position"] = range(1, len(finishers) + 1)
        finishers["Points"] = finishers["Position"]

        df_race.loc[finishers.index, ["Position", "Points"]] = finishers[["Position", "Points"]]

        # Non-finishers get points = number of finishers + 1
        penalty_points = len(finishers) + 1
        df_race.loc[df_race["Status"].isin(non_finish_codes), "Points"] = penalty_points
        df_race.loc[df_race["Status"].isin(non_finish_codes), "Position"] = None

        # Apply RDG points if specified
        if "RDG" in df_race.columns:
            df_race.loc[df_race["RDG"].notnull(), "Points"] = df_race.loc[df_race["RDG"].notnull(), "RDG"]

        return df_race

    # def _assign_positions(self, df_race: pd.DataFrame) -> pd.DataFrame:
    #     """Assign positions and low-point scoring for a single race."""
    #     finishers = df_race[df_race["Status"] == "OK"].copy()
    #     finishers = finishers.sort_values("Corrected")
    #     finishers["Position"] = range(1, len(finishers)+1)
    #     finishers["Points"] = finishers["Position"]

    #     df_race.loc[finishers.index, ["Position", "Points"]] = finishers[["Position", "Points"]]

    #     penalty_points = len(finishers) + 1
    #     non_finishers = df_race[df_race["Status"] != "OK"]
    #     df_race.loc[non_finishers.index, "Points"] = penalty_points

    #     return df_race

    def compute_series(self, discards: int = 0) -> pd.DataFrame:
        """
        Combine all races to compute series totals, apply discards, and rank competitors.
        """
        combined = pd.concat(self.races.values(), keys=self.races.keys(), names=["Race Number"])
        combined = combined.reset_index(level="Race Number").reset_index(drop=True)

        pivot = combined.pivot_table(index=["Sail No", "Helm", "Club"], columns="Race Number", values="Points", aggfunc="first")

        pivot["Total Points"] = pivot.sum(axis=1)
        if discards > 0:
            pivot["Net Points"] = pivot.apply(lambda row: row.sort_values().iloc[:-discards].sum(), axis=1)
        else:
            pivot["Net Points"] = pivot["Total Points"]

        pivot = pivot.sort_values("Net Points").reset_index()
        pivot.insert(0, "Rank", range(1, len(pivot) + 1))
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


# class SailingSeries:
#     def __init__(self, competitors_file: str):
#         """
#         Load the competitor register and initialize an empty results DataFrame.
#         """
#         self.competitors_file = Path(competitors_file)
#         self.competitors = self._load_competitors()
#         self.df = self._init_results_df()

#     def _load_competitors(self) -> pd.DataFrame:
#         """
#         Load competitors from Excel or CSV.
#         Must have columns: 'Sail No', 'Helm', 'Crew', 'Club', optional 'Yardstick'.
#         """
#         if self.competitors_file.suffix.lower() in [".xlsx", ".xls"]:
#             df = pd.read_excel(self.competitors_file, sheet_name="Competitors")
#         else:
#             df = pd.read_csv(self.competitors_file)

#         # Ensure 'Sail No' is string
#         df["Sail No"] = df["Sail No"].astype(str)
#         return df

#     def _init_results_df(self) -> pd.DataFrame:
#         """
#         Create an empty results DataFrame with predefined columns and dtypes.
#         """
#         dtypes = {
#             "Race": pd.Int64Dtype(),
#             "Sail No": str,
#             "Helm": str,
#             "Crew": str,
#             "Club": str,
#             "Start Time": "datetime64[ns]",
#             "Finish Time": "datetime64[ns]",
#             "Elapsed": float,
#             "Corrected": float,
#             "Points": float,
#             "Position": pd.Int64Dtype(),
#             "Status": str
#         }
#         return pd.DataFrame({col: pd.Series(dtype=dtype) for col, dtype in dtypes.items()})

#     def add_race_from_excel(self, workbook: str, sheet_name: str, race_number: int):
#         """
#         Add a race from an Excel sheet.
#         The sheet must have:
#           - Cell A1: 'StartTime', Cell B1: 'HH:MM:SS'
#           - Column headers from row 2: 'Sail No', 'Finish Time'
#         """
#         wb_path = Path(workbook)
#         # Read start time
#         start_cell = pd.read_excel(wb_path, sheet_name=sheet_name, header=None, nrows=1)
#         key, value = start_cell.iloc[0, 0], start_cell.iloc[0, 1]
#         if str(key).lower() != "starttime":
#             raise ValueError(f"Sheet {sheet_name} A1 must be 'StartTime'")
#         start_time = datetime.strptime(str(value), "%H:%M:%S")

#         # Read race results
#         df_race = pd.read_excel(wb_path, sheet_name=sheet_name, skiprows=1)
#         df_race["Sail No"] = df_race["Sail No"].astype(str)

#         rows_to_append = []

#         for _, row in df_race.iterrows():
#             sail = row["Sail No"]
#             finish_str = str(row["Finish Time"]).strip().upper()
#             competitor = self.competitors[self.competitors["Sail No"] == sail].iloc[0]

#             result = {
#                 "Race": race_number,
#                 "Sail No": sail,
#                 "Helm": competitor["Helm"],
#                 "Crew": competitor.get("Crew", None),
#                 "Club": competitor.get("Club", None),
#                 "Start Time": start_time,
#                 "Finish Time": None,
#                 "Elapsed": None,
#                 "Corrected": None,
#                 "Points": None,
#                 "Position": None,
#                 "Status": "OK"
#             }

#             # Handle non-finish codes
#             if finish_str in {"DNS", "DNF", "OCS"}:
#                 result["Status"] = finish_str
#             else:
#                 finish_time = datetime.strptime(finish_str, "%H:%M:%S")
#                 elapsed = (finish_time - start_time).total_seconds()
#                 yardstick = competitor.get("Yardstick", None)
#                 corrected = elapsed * 1000.0 / yardstick if yardstick else elapsed

#                 result.update({
#                     "Finish Time": finish_time,
#                     "Elapsed": elapsed,
#                     "Corrected": corrected
#                 })

#             rows_to_append.append(result)

#         # Append to main DataFrame
#         self.df = pd.concat([self.df, pd.DataFrame(rows_to_append)], ignore_index=True)

#         # Assign positions and points
#         self._assign_positions(race_number)

#     def _assign_positions(self, race_number: int):
#         """
#         Assign positions and low-point scoring for a race.
#         Non-finishers get points = number of finishers + 1
#         """
#         race_df = self.df[self.df["Race"] == race_number]
#         finishers = race_df[race_df["Status"] == "OK"].copy()
#         finishers = finishers.sort_values("Corrected")

#         # Assign position
#         finishers["Position"] = range(1, len(finishers)+1)
#         finishers["Points"] = finishers["Position"]

#         # Update main DataFrame
#         self.df.loc[finishers.index, ["Position", "Points"]] = finishers[["Position", "Points"]]

#         # Assign penalty points for non-finishers
#         penalty_points = len(finishers) + 1
#         non_finishers = race_df[race_df["Status"] != "OK"]
#         self.df.loc[non_finishers.index, "Points"] = penalty_points

#     def compute_series(self, discards: int = 0) -> pd.DataFrame:
#         """
#         Compute series totals, apply discards, and rank competitors.
#         """
#         pivot = self.df.pivot_table(
#             index=["Sail No", "Helm", "Club"],
#             columns="Race",
#             values="Points",
#             aggfunc="first"
#         )

#         pivot["Total Points"] = pivot.sum(axis=1)
#         if discards > 0:
#             pivot["Net Points"] = pivot.apply(lambda row: row.sort_values().iloc[:-discards].sum(), axis=1)
#         else:
#             pivot["Net Points"] = pivot["Total Points"]

#         pivot = pivot.sort_values("Net Points").reset_index()
#         pivot.insert(0, "Rank", range(1, len(pivot)+1))
#         return pivot

#     def save_series_summary(self, output_file: str, discards: int = 0):
#         df_summary = self.compute_series(discards)
#         df_summary.to_excel(output_file, index=False)

# df_race["Adjusted Points"] = df_race["Points"] * (df_race["Corrected"] / df_race["Corrected"].max())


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
    avg_corrected = df.groupby("Sail No")["Corrected"].transform("mean")
    return avg_corrected / df["Corrected"].max()


if __name__ == "__main__":
    # workbook = "Race_Series.xlsx"
    # register = CompetitorRegister(workbook)
    # series = SeriesResults(register, workbook)

    # series.load_all_races()
    # df_series = series.compute_series(discards=1)

    # print(df_series)
    # df_series.to_excel("Series_Results.xlsx", index=False)

    series = SailingSeries(competitors_file="Race_Series.xlsx")

    series.add_race_from_excel(1, "Race_Series.xlsx", "Race 1")
    # series.add_race_from_excel(2, "Race_Series.xlsx", "Race 2")
    # series.add_race_from_excel(3, "Race_Series.xlsx", "Race 3")

    # Optionally fill RDG points manually before series computation
    #series.races[2].loc[series.races[2]["Sail No"] == "1234", "RDG"] = 2.0

    # Compute series summary with 1 discard
    df_summary = series.compute_series(discards=1)
    df_summary.to_excel("Series_Results.xlsx", index=False)
    logger.debug(f'df_summary \t= \n{df_summary}')

    # Compute cross-race handicapping
    df_handicap = series.cross_race_handicap(average_corrected_ratio)
    logger.debug(f'df_handicap \t= \n{df_handicap}')
