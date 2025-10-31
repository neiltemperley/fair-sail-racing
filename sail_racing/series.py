import logging
import os
import re
import sys
from datetime import datetime, timedelta, time
from pathlib import Path

from .utils import write_spreadsheet, check_unique_sailnos, to_capitalized_with_spaces, check_headers, normalize_preseries_handicap_quality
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


    
class SailingSeries:

    def __init__(self, race_series_file: str):
        self.race_series_file = Path(race_series_file)
        self.competitors = self._load_competitors()
        self.races = {}  # dict: key = race_number, value = race DataFrame
        # logger.debug(f'Race series file \t= "{self.race_series_file}"')

    def _load_competitors(self, competitors_sheetname="Competitors") -> pd.DataFrame:
        """
        Load competitors from Excel or CSV.
        Must have: 'Sail No', 'Helm', 'Crew', 'Club', optional 'Yardstick'.
        Does basic column names cleaning.
        """
        if self.race_series_file.suffix.lower() in [".xlsx", ".xls"]:
            df = pd.read_excel(self.race_series_file, sheet_name=competitors_sheetname)
        else:
            df = pd.read_csv(self.race_series_file)
        # Ensure title case on all header names:
        df.columns = [to_capitalized_with_spaces(c) for c in df.columns]
        valid_headers = [
            "Sail No",
            "Boat Name",
            "Helm",
            "Crew",
            "Club",
            "Pre-Series Handicap",
            "Handicap Confidence",
        ]
        if check_headers(df, valid_headers, self.race_series_file, sheetname=competitors_sheetname):
            pass
        check_unique_sailnos(df, self.race_series_file, sheetname=competitors_sheetname)
        df["Sail No"] = df["Sail No"].astype(str)
        df["Handicap Confidence"] = df["Handicap Confidence"].apply(normalize_preseries_handicap_quality) # clean data
        # logger.debug(f'df \t= \n{df}')
        return df

    def _init_race_df(self) -> pd.DataFrame:
        """Create empty race DataFrame with proper dtypes."""
        return pd.DataFrame({
            "Race": pd.Series(dtype=pd.Int64Dtype()),  # nullable integer
            "Sail No": pd.Series(dtype="str"),
            "Boat Name": pd.Series(dtype="str"),
            "Helm": pd.Series(dtype="str"),
            "Crew": pd.Series(dtype="str"),
            "Club": pd.Series(dtype="str"),
            "Pre-Race Handicap": pd.Series(dtype="float"),
            "Start Date": pd.Series(dtype="datetime64[ns]"),
            "Start Time": pd.Series(dtype="datetime64[ns]"),
            "Finish Time": pd.Series(dtype="datetime64[ns]"),
            "Elapsed": pd.Series(dtype="float"),
            "Corrected Elapsed": pd.Series(dtype="float"),
            "Points": pd.Series(dtype="float"),
            "Placing": pd.Series(dtype=pd.Int64Dtype()),  # nullable integer
            "Handicap Placing": pd.Series(dtype=pd.Int64Dtype()),  # nullable integer
            "Post-Race Handicap": pd.Series(dtype="float"),
            "Status": pd.Series(dtype="str"),
        })

    def add_race_from_excel(self, race_number: int, workbook: str, sheet_name: str):
        """
        Load race from Excel, calculate elapsed/corrected times,
        handle DNS/DNF/OCS, and store in self.races[race_number].
        """
        wb_path = Path(workbook)
        # start_cell = pd.read_excel(wb_path, sheet_name=sheet_name)
        # logger.debug(f'start_cell \t= \n{start_cell}')
        # key, value = start_cell.iloc[0, 0], start_cell.iloc[0, 1]
        # if str(key).lower() != "starttime":
        #     raise ValueError(f"Sheet {sheet_name} A1 must be 'StartTime'")
        df_race_raw = pd.read_excel(wb_path, sheet_name=sheet_name)
        expected_headers = [
            # "Race",
            "Start Date",
            "Start Time",
            "Sail No",
            "Finish Time",
        ]
        if check_headers(df_race_raw, expected_headers, wb_path, sheetname=sheet_name):
            pass  # exit(1)
        st_value = df_race_raw["Start Time"].iloc[0]
        start_time = datetime.strptime(str(st_value), "%H:%M:%S")
        sd_value = df_race_raw["Start Date"].iloc[0]
        start_date = pd.to_datetime(sd_value) # robust works on day month year.
        df_race_raw["Sail No"] = df_race_raw["Sail No"].astype(str)
        #logger.debug(f'df_race_raw \t= \n{df_race_raw}')

        df_race = self._init_race_df()
        rows = []
        for _, row in df_race_raw.iterrows():
            # -------------------------------------------------------------- 
            sail_no_norm = str(row["Sail No"]).strip().upper()
            # logger.debug(f'sail_no_norm                \t= "{sail_no_norm}"')
            # logger.debug(f'self.competitors["Sail No"] \t= \n{self.competitors["Sail No"]}') 
            # Look up matching competitor:
            matches = self.competitors[
                self.competitors["Sail No"].astype(str).str.strip().str.upper() == sail_no_norm
            ]
            if matches.empty:
                logger.error(f'\n⚠️ No competitor found matching Sail No: \"{row["Sail No"]}\" in Race {race_number}.')
                # KeyError(f'No competitor found for Sail No \"{row["Sail No"]}\"')
                exit(1)
            if len(matches) > 1:
                raise KeyError(f"Sail No must be unique! Matching Sail No '{self.competitors["Sail No"]}'")
            competitor = matches.iloc[0]
            # -------------------------------------------------------------- 
            result = {
                "Sail No": competitor["Sail No"],
                "Boat Name": competitor.get("Boat Name", None),
                "Helm": competitor["Helm"],
                "Crew": competitor.get("Crew", None),
                "Club": competitor.get("Club", None),
                "Pre-Race Handicap": None,
                "Start Time": start_time,
                "Start Date": start_date,
                "Finish Time": None,
                "Elapsed": None,
                "Placing": None,
                "Points": None,
                "Corrected Elapsed": None,
                "Handicap Placing": None,
                "Handicap Points": None,
                "Status": "OK",
                "Post-Race Handicap": None,
            }
            finish_str = str(row["Finish Time"]).strip().upper()  # may be a time or "DNS" etc.
            if finish_str in {"DNS", "DNF", "OCS"}:
                result["Status"] = finish_str
            else:
                finish_time = datetime.strptime(finish_str, "%H:%M:%S")
                elapsed = (finish_time - start_time).total_seconds()
                yardstick = competitor.get("Yardstick", None)
                corrected = elapsed * 1000.0 / yardstick if yardstick else elapsed
                result.update({"Finish Time": finish_time, "Elapsed": elapsed, "Corrected Elapsed": corrected})
            rows.append(result)

        df_race = pd.concat([df_race, pd.DataFrame(rows)], ignore_index=True)
        df_race["Start Date"] = df_race["Start Date"].ffill() # forward fill from valid cell
        df_race["Start Time"] = df_race["Start Time"].ffill() # forward fill from valid cell

        with pd.option_context("display.max_columns", None, "display.width", 0, "display.max_colwidth", None, "display.precision", 2,
                               "display.expand_frame_repr", False):
            logger.debug(f'df_race  \t= \n{df_race}')
        # Assign positions and points
        df_race = self._assign_positions(df_race)

        # Store in the races dict
        self.races[race_number] = df_race


    def load_races_from_workbook(workbook_path: str):
        """Load valid race sheets from the workbook."""
        xls = pd.ExcelFile(workbook_path)
        races = {}

        race_pattern = re.compile(r"^Race\s*\d+$", re.IGNORECASE)

        for sheet_name in xls.sheet_names:
            # Only consider sheets that look like "Race 1", "Race 2", etc.
            if not race_pattern.match(sheet_name.strip()):
                print(f"⚠️ Skipping '{sheet_name}': invalid race name.")
                continue

            df = pd.read_excel(xls, sheet_name=sheet_name)
            df.columns = df.columns.str.strip()

            # Drop completely empty rows
            df = df.dropna(how="all")

            # If only headers remain (no real data)
            if len(df) <= 1:
                print(f"⚠️ Skipping '{sheet_name}': contains only headers.")
                continue

            races[sheet_name] = df
            print(f"✅ Added {sheet_name} with {len(df) - 1} entries.")

        if not races:
            print("⚠️ No valid race sheets found in workbook!")

        return races
        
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

    # def _assign_positions(self, df_race: pd.DataFrame) -> pd.DataFrame:
    #     """Assign positions and low-point scoring for a single race."""
    #     finishers = df_race[df_race["Status"] == "OK"].copy()
    #     finishers = finishers.sort_values("Corrected Elapsed")
    #     finishers["Placing"] = range(1, len(finishers)+1)
    #     finishers["Points"] = finishers["Placing"]

    #     df_race.loc[finishers.index, ["Placing", "Points"]] = finishers[["Placing", "Points"]]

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

        pivot = combined.pivot_table(index=["Sail No", "Boat Name", "Helm", "Club"], columns="Race Number", values="Points", aggfunc="first")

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

    @classmethod
    def write_input_template(cls,
        filename="Sail_Racing-Template.xlsx",
        num_races=3 ) -> bool:
        """
        Write an template with multiple sheets:
        - 'Competitors'
        - 'Race 1', 'Race 2', ..., 'Race N'

        Args:
            filename: Name of the ODS file to create
            num_races: Number of race sheets to create
        """
        # --- Competitors sheet ---
        competitors_columns = pd.Series([#
            "Sail No",
            "Boat Name",
            "Helm",
            "Crew",
            "Club",
            "Pre-Series Handicap",
            "Handicap Confidence",
        ])
        competitors_example = [["AUS 1234", "Speedy", "John Doe", "Jane Doe", "Harbour YC", 1.05, "High" ], #
                               ["9101", "Oceanic", "Jill Skipper", "Jane Crews", "Harbour YC", 1.0, "Zero" ],
                               ["5678", "Titanic", "Kerry Skipper", "Mike Crews", "Harbour YC", 0.99, "Medium" ]]
        df_competitors = pd.DataFrame(competitors_example, columns=competitors_columns)
        # --- Create race sheets ---
        races_columns = pd.Series(["Start Date", "Start Time", "Sail No", "Finish Time", "Elapsed Time"])
        # Example: each sheet has one or two sample competitors
        race_example = [
            # [datetime(2025,1,1), datetime(2025,1,1,14,0), "AUS 1234", datetime(2025,1,1,14,45), timedelta(minutes=45)],
           # ["Start Date", time(10,0), "B34", time(10,50), timedelta(minutes=50)]
            # datetime(2024,1,1,10,0), datetime(2024,1,1,10,45), timedelta(minutes=45)
        ]
        if os.path.exists(filename):
            print(f"⚠️  Workbook '{filename}' already exists — skipping write.")
            return False
        with pd.ExcelWriter(filename, engine="openpyxl") as writer: # engine="odf" for ods
            df_competitors.to_excel(writer, sheet_name="Competitors", index=False)
            df_race = pd.DataFrame(race_example, columns=races_columns)
            for i in range(1, num_races + 1):
                df_race.to_excel(writer, sheet_name=f"Race {i}", index=False)
        print(f"✅ Race series template created: {filename} with {num_races} race sheets + 'Competitors' sheet.")
        return True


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
    series = SailingSeries(race_series_file="Race_Series.xlsx")

    series.add_race_from_excel(1, "Race_Series.xlsx", "Race 1")
    # series.add_race_from_excel(2, "Race_Series.xlsx", "Race 2")
    # series.add_race_from_excel(3, "Race_Series.xlsx", "Race 3")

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
