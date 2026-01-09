import logging
import os
import re
import sys
import warnings
from pathlib import Path

import numpy as np
import pandas as pd

from .utils import SheetWarning
#from .excel.sheets import DiscardsSheet, RaceSheet
from .excel.specs.discards import DISCARDS
from .utils import (check_headers, create_unique_id_index, non_finish_codes,
                    normalize_sail_no)

from .excel.normalise import Normalise
from .excel.specs.race import RACE
from .excel.validation import Validator
from .excel.workbook import ExcelWorkbook
# from .seriesscorer import SeriesScorer

# ##############################################################
logger = logging.getLogger(__name__)
handler = logging.StreamHandler(sys.stdout)
formatter_str: str = '%(levelname)-8s:%(filename)-15s:%(lineno)4d: %(funcName)-12s: %(message)s'
formatter = logging.Formatter(formatter_str)
handler.setFormatter(formatter)
logger.addHandler(handler)
logger.setLevel(logging.DEBUG)  # DEBUG, INFO, WARNING, ERROR
# ##############################################################

# def init_df_race() -> pd.DataFrame:
#     """Create empty race DataFrame with proper dtypes."""
#     return pd.DataFrame({
#         "ID": pd.Series(dtype="string"),  # unique ID based on Sail No.
#         # "Race No": pd.Series(dtype=pd.Int64Dtype()),  # nullable integer
#         "Sail No": pd.Series(dtype="string"),
#         "Start Date": pd.Series(dtype="datetime64[ns]"),  # eg. dd/mm/yyy
#         "Start Time": pd.Series(dtype="timedelta64[ns]"),  # hh:mm:ss
#         "Finish Time": pd.Series(dtype="timedelta64[ns]"),  # hh:mm:ss
#         "Elapsed Time": pd.Series(dtype="timedelta64[ns]"),  # hh:mm:ss
#         "Start": pd.Series(
#             dtype="datetime64[ns]"),  # combined "Start Date" + "Start Time"
#         "Finish": pd.Series(dtype="datetime64[ns]"),
#         "Elapsed": pd.Series(dtype="float"),
#         "Valid": pd.Series(dtype="boolean"),
#         "Points": pd.Series(dtype="float"),
#         "Place":  pd.Series(dtype=pd.Int64Dtype()),  # nullable integer
#         "Corrected Elapsed": pd.Series(dtype="float"),
#         "Handicap Points": pd.Series(dtype="float"),
#         "Handicap Place":  pd.Series(dtype=pd.Int64Dtype()),  # yapf: disable
#         "Pre-Race Handicap": pd.Series(dtype="float"),
#         "Race Performance": pd.Series(dtype="float"),
#         "Nominal Blend Factor": pd.Series(dtype="float64"),
#         "Blend Factor": pd.Series(dtype="float64"),
#         "Post-Race Handicap": pd.Series(dtype="float"),
#         "Status": pd.Series(dtype="string"),
#     })                          # yapf: disable


def read_discards_from_workbook(workbook_path: Path,
                                sheet_name: str = "Discards") -> pd.DataFrame:
    """Read discard pattern.

        :param workbook_path: 
        :param sheet_name: usually "Discards"
        :returns: 

        """
    try:
        df_discards = pd.read_excel(workbook_path, sheet_name=sheet_name)
        # expected_headers = [
        #         "Up to and including Race",
        #         "Discards",
        # ]
        # check_headers(df_discards, expected_headers, workbook_path, sheetname=sheet_name)
    except ValueError as e:
        # Check if it's specifically a missing sheet
        if f"'{sheet_name}'" in str(e):
            print(
                f"❌ Error: Sheet \"{sheet_name}\" not found in \"{workbook_path}\"."
            )
            print("   Please check your Excel file for correct sheet names.")
            exit(1)
            # return pd.DataFrame() # empty pattern so rest of code can handle it gracefully
        else:
            # Unknown ValueError, re-raise
            raise
    Normalise.columns(df_discards,
                      specs=DISCARDS.columns,
                      workbook_name=str(workbook_path),
                      sheet_name=sheet_name)
    #DiscardsSheet(df_discards, str(workbook_path), sheet_name=sheet_name)
    return df_discards


# def parse_race_dataframe(
#     competitors: pd.DataFrame,
#     df_race_raw: pd.DataFrame,
#     workbook_path: Path,
#     sheet_name: str,
# ):
#     """
#     Load race from Excel, calculate elapsed/corrected times,
#     handle DNS/DNF/OCS, and store in self.races[race_number].
#     We convert "Start Time", "Finish Time" and "Elapsed Time" to pd.timedelta for internal consistency.
#     "Start Date" becomes a pd.datetime.
#     TODO: Deal with races that go overnight and Start Time is really a datetime.
#     """
#     workbook_name = str(workbook_path)
#     # For error reporting:
#     source = f", in file '{workbook_path}'"
#     source += f", in sheet '{sheet_name}.'"

#     # wb_path = workbook_path
#     # # start_cell = pd.read_excel(wb_path, sheet_name=sheet_name)
#     # # logger.debug(f'start_cell \t= \n{start_cell}')
#     # # key, value = start_cell.iloc[0, 0], start_cell.iloc[0, 1]
#     # # if str(key).lower() != "starttime":
#     # #     raise ValueError(f"Sheet {sheet_name} A1 must be 'StartTime'")
#     # df_race_raw = pd.read_excel(wb_path, sheet_name=sheet_name)

#     # logger.debug(f'competitors.iloc[0] \t= \n{competitors.iloc[0]}')
#     # Drop completely empty rows
#     df_race_raw = df_race_raw.dropna(how="all")
#     # If only headers remain (no real data)
#     if len(df_race_raw) <= 1:
#         warnings.warn(SheetWarning(
#             f'Skipping sheet "{sheet_name}"; it contains only column headers',
#             workbook_name=workbook_name,
#             sheet_name=sheet_name),
#                       stacklevel=2)
#         return pd.DataFrame()  # test with if df.empty
#     # --------------------------------------------------------------
#     expected_headers = [
#         "Start Date",
#         "Start Time",
#         "Sail No",
#         "Finish Time",
#         "Elapsed Time",
#     ]
#     if check_headers(df_race_raw,
#                      expected_headers,
#                      workbook_path,
#                      sheetname=sheet_name):
#         pass  # exit(1)
#     Normalise.columns(df_race_raw,
#                       specs=RACE.columns,
#                       workbook_name=workbook_name,
#                       sheet_name=sheet_name)
#     Validator.validate_columns(df_race_raw,
#                                specs=RACE.columns,
#                                workbook_name=workbook_name,
#                                sheet_name=sheet_name)
#     # st_value = df_race_raw["Start Time"].iloc[0]
#     # start_time = datetime.strptime(str(st_value), "%H:%M:%S")
#     # start_time: pd.Timedelta = pd.to_timedelta(pd.to_datetime(st_value.dt.strftime('%H:%M:%S')))
#     start_time = excel_to_timedelta(df_race_raw["Start Time"].iloc[0])
#     sd_value = df_race_raw["Start Date"].iloc[0]
#     start_date = pd.to_datetime(sd_value)  # robust works on day month year.
#     #start_date = pd.to_datetime(df_race_raw["Start Date"], dayfirst=True, errors="coerce").dt.strftime("%d/%m/%Y")
#     # --------------------------------------------------------------
#     # Normalise Sail No:
#     #df_race_raw["Sail No"] = df_race_raw["Sail No"].astype(str)
#     df_race_raw['Sail No'] = df_race_raw['Sail No'].apply(normalize_sail_no)
#     # Drop any rows without a valid Sail No:
#     df_race_raw = df_race_raw.dropna(subset=["Sail No"])
#     #logger.debug(f'df_race_raw \t= \n{df_race_raw}')
#     # --------------------------------------------------------------
#     df_race = init_df_race()
#     rows = []
#     for _, row in df_race_raw.iterrows():  # Row by row...
#         # --------------------------------------------------------------
#         sail_no_norm = normalize_sail_no(row["Sail No"])
#         # logger.debug(f'sail_no_norm                \t= "{sail_no_norm}"')
#         # logger.debug(f'competitors["Sail No"] \t= \n{competitors["Sail No"]}')
#         # Look up matching competitor:
#         matches = competitors[
#             # competitors["Sail No"].astype(str).str.strip().str.upper() == sail_no_norm
#             competitors["Sail No"] == sail_no_norm]
#         if matches.empty:
#             logger.error(
#                 f'\n⚠️ No competitor found matching Sail No: \"{row["Sail No"]}\" in \"{sheet_name}\".'
#             )
#             # KeyError(f'No competitor found for Sail No \"{row["Sail No"]}\"')
#             with pd.option_context("display.max_rows", None,
#                                    "display.max_columns", None,
#                                    "display.width", 0, "display.max_colwidth",
#                                    None, "display.precision", 3,
#                                    "display.expand_frame_repr", False):
#                 logger.debug(f'competitors \t= \n{competitors}')
#                 logger.debug(f'row \t= \n{row}')
#                 logger.debug(f'df_race_raw \t= \n{df_race_raw}')
#             exit(1)
#         if len(matches) > 1:
#             raise KeyError(
#                 f'Sail No must be unique! Matching Sail No \'{competitors["Sail No"]}\''
#             )
#         competitor = matches.iloc[0]
#         # --------------------------------------------------------------
#         result = {
#             "Sail No": competitor["Sail No"],
#             "Start Time": start_time,
#             "Start Date": start_date,
#         }
#         elapsed_str: str = str(
#             row["Elapsed Time"]).strip().upper()  # may be a time or "DNS" etc.
#         finish_str: str = str(
#             row["Finish Time"]).strip().upper()  # may be a time or "DNS" etc.
#         elapsed_s: float = 0
#         # --------------------------------------------------------------
#         # If elapsed time data is provided it has priority.  Otherwise we use "Finish Time":
#         if pd.notna(elapsed_str) and elapsed_str not in {"", "NAN"}:
#             if elapsed_str in non_finish_codes:
#                 result.update({
#                     "Status": elapsed_str,
#                     "Valid": False,
#                     "Finish Time": pd.NaT,
#                     "Elapsed Time": pd.NaT,
#                     "Elapsed": np.nan
#                 })
#             else:
#                 # elapsed_str = elapsed_str.split()[-1]
#                 elapsed_td = excel_to_timedelta(row["Elapsed Time"])
#                 elapsed_s = elapsed_td.total_seconds()
#                 #t = datetime.strptime(elapsed_str, "%H:%M:%S")
#                 # elapsed_s = t.hour * 3600 + t.minute * 60 + t.second
#                 assert elapsed_s != 0, "Elapsed == 0!"
#                 if elapsed_s == 0:
#                     s = f'⚠️ Data entry error.  Elapsed time equals zero for Boat {row["Sail No"]}'
#                     logger.error(f'\n{s}{source}')
#                     exit(1)
#                 # elapsed_time = timedelta(seconds=elapsed_s)
#                 finish_time = start_time + elapsed_td
#                 result.update({
#                     "Valid": True,
#                     "Status": "OK",
#                     "Finish Time": finish_time,
#                     "Elapsed Time": elapsed_td,
#                     "Elapsed": elapsed_s
#                 })
#         else:  # Check finish time instead:
#             if finish_str in non_finish_codes:
#                 result.update({
#                     "Status": finish_str,
#                     "Valid": False,
#                     "Finish Time": pd.NaT,
#                     "Elapsed Time": pd.NaT,
#                     "Elapsed": np.nan
#                 })
#             else:
#                 # finish_str = finish_str.split()[-1]  # 0 DAYS H:M:S -> '14:24:12'
#                 # finish_time = datetime.strptime(finish_str, "%H:%M:%S")
#                 with pd.option_context("display.max_rows", None,
#                                        "display.max_columns", None,
#                                        "display.width", 0,
#                                        "display.max_colwidth", None,
#                                        "display.precision", 3,
#                                        "display.expand_frame_repr", False):
#                     logger.debug(f'df_race_raw \t= \n{df_race_raw}')
#                 finish_time = excel_to_timedelta(
#                     df_race_raw["Finish Time"].iloc[0])
#                 elapsed_time = finish_time - start_time
#                 elapsed_s: float = elapsed_time.total_seconds()
#                 result.update({
#                     "Finish Time": finish_time,  #
#                     "Elapsed Time": elapsed_time,
#                     "Elapsed": elapsed_s
#                 })
#                 # result.update({"Finish Time": pd.to_datetime(row["Finish Time"], format="%H:%M:%S", errors="coerce"), #
#                 #                "Elapsed Time": elapsed_time, "Elapsed": elapsed_s})
#                 # assert elapsed_s != 0, f'Elapsed == 0!.  Finish = {finish_time}. Start = {start_time}'
#                 if elapsed_s == 0:
#                     s = f'⚠️ Data entry error.  Elapsed time equals zero for Boat {row["Sail No"]}'
#                     logger.error(f'\n{s}{source}')
#                     exit(1)

#         # --------------------------------------------------------------
#         # yardstick = competitor.get("Yardstick", None)
#         # corrected = elapsed * 1000.0 / yardstick if yardstick else elapsed
#         rows.append(result)
#     df_race = pd.concat([df_race, pd.DataFrame(rows)], ignore_index=True)
#     df_race["Start Time"] = (df_race["Start Time"].ffill()
#                              )  # forward fill from valid cell

#     df_race["Start Date"] = df_race["Start Date"].ffill(
#     )  # forward fill from valid cell
#     # with pd.option_context("display.max_rows", None, "display.max_columns", None, "display.width", 0, #
#     #                        "display.max_colwidth", None, "display.precision", 2,
#     #                        "display.expand_frame_repr", False):
#     #     logger.debug(f'df_race  \t= \n{df_race}')
#     # df_race["Valid"] = df_race["Valid"].astype("boolean") # nullable
#     # Fix types coming from dict that overrided pandas types:
#     df_race = df_race.astype({"Status": "str"})
#     return df_race


def excel_to_timedelta(value):
    """Deal with all the different ways a time might arrive from Excel.
        
        :param value: something from Excel!
        :returns: a pd.Timedelta (this is not really a type??)
        """
    # Case 1 — direct pandas Timedelta
    if isinstance(value, pd.Timedelta):
        return value
    # Case 2 — Excel float (fraction of 1 day)
    if isinstance(value, (float, int)):
        return pd.Timedelta(days=float(value))
    # Ensure string
    s = str(value).strip()
    # Remove weird uppercase / text like "AM", "PM"
    s = s.upper().replace("AM", "").replace("PM", "").strip()
    # If datetime -> extract time
    try:
        dt = pd.to_datetime(s, dayfirst=True)
        return pd.to_timedelta(dt.strftime("%H:%M:%S"))
    except Exception:
        pass
    # Final fallback — parse as timedelta
    return pd.to_timedelta(s, errors="coerce")


# def read_races_from_workbook(df_competitors: pd.DataFrame,
#                              workbook_path: Path):
#     """Load valid race sheets from the workbook."""
#     xls = pd.ExcelFile(workbook_path)
#     races = []
#     skip_pattern = re.compile(r"^(Competitors|Discards|Notes|Comments)",
#                               re.IGNORECASE)
#     race_pattern = re.compile(r"^Race\s*\d+$", re.IGNORECASE)
#     for sheet_name in xls.sheet_names:
#         # Only consider sheets that look like "Race 1", "Race 2", etc.
#         if skip_pattern.match(sheet_name.strip()):
#             continue
#         if not race_pattern.match(sheet_name.strip()):
#             logger.error(
#                 f"\n⚠️ Skipping \"{sheet_name}\": invalid race/sheet name in workbook \"{workbook_path}\".\n Should be one race per sheet with the sheet names: Race 1, Race 2, etc."
#             )
#             continue
#         df_race_raw = pd.read_excel(xls, sheet_name=sheet_name)
#         df_race = parse_race_dataframe(df_competitors, df_race_raw,
#                                        workbook_path, sheet_name)
#         if df_race.empty:
#             continue
#         races.append(df_race)
#         create_unique_id_index(df_race, workbook_path, sheet_name=sheet_name)
#         df_race.insert(0, "ID",
#                        df_race.pop("ID"))  # move ID column after "Race No"
#         print(f"✅ Added \"{sheet_name}\" with {len(df_race) - 1} entries.")
#     if not races:
#         logger.error(
#             f'\n⚠️ No valid race sheets found in workbook "{workbook_path}"!')
#     return races


def write_input_template(filename="Sail_Racing-Template.xlsx",
                         num_races=3) -> bool:
    """
    Write an template with multiple sheets:
    - 'Competitors'
    - 'Race 1', 'Race 2', ..., 'Race N'

    Args:
        filename: Name of the ODS file to create
        num_races: Number of race sheets to create
    """
    # --- Competitors sheet ---
    competitors_columns = pd.Series([  #
        "Sail No",
        "Boat Name",
        "Skipper",
        "Crew",
        "Club",
        "Pre-Series Handicap",
        "Pre-Series Handicap Confidence",
    ])
    competitors_example = [
        [
            "AUS 1234", "Speedy", "John Doe", "Jane Doe", "Harbour YC", 1.05,
            "High"
        ],  #
        [
            "9101", "Oceanic", "Jill Skipper", "Jane Crews", "Harbour YC", 1.0,
            "Zero"
        ],
        [
            "5678", "Titanic", "Kerry Skipper", "Mike Crews", "Harbour YC",
            0.99, "Medium"
        ]
    ]
    df_competitors = pd.DataFrame(competitors_example,
                                  columns=competitors_columns)
    # --- Create race sheets ---
    races_columns = pd.Series(
        ["Start Date", "Start Time", "Sail No", "Finish Time", "Elapsed"])
    # Example: each sheet has one or two sample competitors
    race_example = [
        # [datetime(2025,1,1), datetime(2025,1,1,14,0), "AUS 1234", datetime(2025,1,1,14,45), timedelta(minutes=45)],
        # ["Start Date", time(10,0), "B34", time(10,50), timedelta(minutes=50)]
        # datetime(2024,1,1,10,0), datetime(2024,1,1,10,45), timedelta(minutes=45)
    ]
    if os.path.exists(filename):
        print(f"⚠️  Workbook '{filename}' already exists — skipping write.")
        return False
    with pd.ExcelWriter(filename,
                        engine="openpyxl") as writer:  # engine="odf" for ods
        df_competitors.to_excel(writer, sheet_name="Competitors", index=False)
        df_race = pd.DataFrame(race_example, columns=races_columns)
        for i in range(1, num_races + 1):
            df_race.to_excel(writer, sheet_name=f"Race {i}", index=False)
    print(
        f"✅ Race series template created: {filename} with {num_races} race sheets + 'Competitors' sheet."
    )
    return True


# def series_to_spreadsheet(scratch_scorer: SeriesScorer, handicap_scorer: SeriesScorer, filename: str, index=False):
#     """Write a results DataFrames to .xlsx or .ods automatically based on file extension.

#     :param scratch_scorer:
#     :param handicap_scorer:
#     :param filename: output file path
#     :param index:
#     :returns:

#     """

#     # """
#     #

#     # Args:
#     #     df: pandas DataFrame to write
#     #     filename: output file path
#     #     sheet_name: name of the sheet (default "Sheet1")
#     #     index: whether to write the DataFrame index (default False)
#     # """
#     ext = os.path.splitext(filename)[1].lower()
#     if ext == ".xlsx":
#         engine = "openpyxl"
#     elif ext == ".ods":
#         engine = "odf"
#     else:
#         raise ValueError(f"Unsupported spreadsheet extension: {ext}. Use .xlsx or .ods")

#     # Write the DataFrame
#     with pd.ExcelWriter(filename, engine=engine) as writer:
#         scratch_scorer.series.df_races.to_excel(writer, sheet_name="Races", index=index)
#         scratch_scorer.df_scores.to_excel(writer, sheet_name="Scratch Scores", index=index)
#         handicap_scorer.df_scores.to_excel(writer, sheet_name="Handicap Scores", index=index)
#     print(f"✅ DataFrame written to {filename} using engine '{engine}'")
