import logging
import os
import re
import sys
from datetime import timedelta
from enum import StrEnum
# from datetime import datetime, timedelta, time
from pathlib import Path
import warnings
import numpy as np
import pandas as pd

#from sail_racing.seriesscorer import SeriesScorer

# from tabulate import tabulate

# ##############################################################
logger = logging.getLogger(__name__)
handler = logging.StreamHandler(sys.stdout)
formatter_str: str = '%(levelname)-8s:%(filename)-15s:%(lineno)4d: %(funcName)-12s: %(message)s'
formatter = logging.Formatter(formatter_str)
handler.setFormatter(formatter)
logger.addHandler(handler)
logger.setLevel(logging.DEBUG)  # DEBUG, INFO, WARNING, ERROR
# ##############################################################

# Usage: df_races = df_races[preferred_order]  # reorder
# df_races = df_races.reindex(columns=[c for c in preferred_order if c in df.columns]) # handles extra columns
preferred_order = [
    "Sail No", "Boat Name", "Skipper", "Crew", "Club", "Start Date",
    "Start Time", "Finish Time", "Elapsed Time", "Elapsed", "Valid", "Status",
    "Placing", "Points", "Discard", "Corrected Elapsed", "Handicap Placing",
    "Handicap Points", "HER", "Pre-Race Handicap", "Race Performance",
    "Nominal Blend Factor", "Blend Factor", "Performance Increase",
    "Post-Race Handicap", "Handicap Discard"
]

non_finish_codes = ["BFD", "DNC", "DNF", "DNS", "DSQ", "OCS", "RET", "UFD"]

# race_cols_order_OLD = [
#     "Race No", "ID", "Sail No", "Start Date", "Start Time", "Finish Time",
#     "Elapsed Time", "Elapsed", "Valid", "Status", "Placing", "Points",
#     "Corrected Elapsed", "Handicap Placing", "Handicap Points",
#     "Pre-Race Handicap", "Race Performance", "Blend Factor",
#     "Post-Race Handicap", "Start", "Finish", "HER",
#     "Corrected Elapsed Harmonic Mean", "Handicap Performance",
#     "Performance Increase", "Mean Perf. Devn", "Discard"
# ]
race_cols_order = [
    "Race No", "Sheet", "ID", "Sail No", "Boat Name", "Start Date",
    "Start Time", "Finish Time", "Elapsed Time", "Elapsed", "Valid", "Status",
    "Place", "Points", "Corrected Elapsed", "HER", "Handicap Place",
    "Handicap Points", "Pre-Race Handicap", "Race Performance",
    "Nominal Blend Factor", "Blend Factor", "Post-Race Handicap",
    "Corrected Elapsed Harmonic Mean", "Handicap Performance",
    "Performance Increase", "Mean Perf. Devn", "Discard", "Handicap Discard"
]


def order_columns(df: pd.DataFrame, ordered_column_names: list[str]):
    """Reorder columns of a DataFrame.
    Ignore columns that don't match.
    :param df: 
    :param ordered_column_names: 
    :returns: 

    """
    ordered = [c for c in ordered_column_names if c in df.columns]
    rest = [c for c in df.columns if c not in ordered]
    df = pd.DataFrame(df[ordered + rest])
    return df


class FleetType(StrEnum):
    HANDICAP = "Handicap"
    SCRATCH = "Scratch"


# emoji_symbols_extended.py
symbol = {
    # ✅ Status / Results
    "ok": "✅",
    "check": "✔️",
    "fail": "❌",
    "cancel": "✖️",
    "warn": "⚠️",
    "important": "❗",
    "blocked": "🚫",

    # 🧠 Info / Explanation
    "idea": "💡",
    "brain": "🧠",
    "magic": "🪄",
    "inspect": "🔍",
    "component": "🧩",
    "building": "🧱",
    "settings": "⚙️",

    # 📘 Files / Data
    "folder": "📁",
    "document": "📄",
    "save": "💾",
    "chart": "📊",
    "index": "🗂️",

    # 🧭 Flow / Actions
    "retry": "🔁",
    "refresh": "🔄",
    "fast_forward": "⏩",
    "rewind": "⏪",
    "stop": "⏹️",

    # ⛵ Sailing / Timing
    "sail": "⛵",
    "finish": "🏁",
    "clock": "🕒",
    "wind": "🌬️",
    "waves": "🌊",

    # 🔧 Logging / severity
    "info": "ℹ️",
    "debug": "🐞",
    "error": "❌",
    "success": "✅",
    "warning": "⚠️",

    # 📌 Misc / markers
    "note": "📝",
    "star": "⭐",
    "flag": "🚩",
}


class WorkBookError(Exception):
    """Neatly print workbook related errors.
    raise WorkBookError(...)
    """

    def __init__(self, message: str, *, workbook_name: str):
        self.message = message
        self.workbook_name = workbook_name
        super().__init__(message)

    def __str__(self):
        return f'❌ {self.message}\n  See workbook \'{self.workbook_name}\'.'


class WorkBookWarning(UserWarning):
    """Usage:
    warnings.warn(
     WorkBookWarning(
      f'Assuming "{sheet_spec.name}" is meant by "{actual}"!',
      workbook=workbook), stacklevel=2, )    """

    def __init__(self, message: str, *, workbook_name: str):
        self.message = message
        self.workbook_name = workbook_name
        super().__init__(message)

    def __str__(self):
        return f'⚠️ {self.message}\n  See workbook \'{self.workbook_name}\'.'


class SheetError(Exception):
    """Neatly print sheet related errors.
    raise SheetError(
        f"Missing column '{spec.name}'. "
        f"Expected something matching /{spec.pattern.pattern}/. "
        f"{spec.help or ''}",
        workbook=self.workbook,
        sheet=self.sheet_name,
    )
    """

    def __init__(self, message: str, *, workbook_name: str, sheet_name: str):
        self.message = message
        self.workbook_name = workbook_name
        self.sheet_name = sheet_name
        super().__init__(message)

    def __str__(self):
        return f'❌ {self.message}\n  See sheet \'{self.sheet_name}\' of workbook \'{self.workbook_name}\'.'


class SheetWarning(UserWarning):
    """Usage:
        warnings.warn(SheetWarning(f'Missing Sail Numbers found!',
                                   workbook_name=workbook_name,
                                   sheet_name=sheet_name),
                      stacklevel=2)
    In cli.py
    import warnings
    warnings.simplefilter("default", SheetWarning)
    """

    def __init__(self, message: str, *, workbook_name: str, sheet_name: str):
        self.message = message
        self.workbook_name = workbook_name
        self.sheet_name = sheet_name
        super().__init__(message)

    def __str__(self):
        return f'⚠️ {self.message}\n  See sheet \'{self.sheet_name}\' of workbook \'{self.workbook_name}\'.'


def simple_showwarning(message,
                       category,
                       filename,
                       lineno,
                       file=None,
                       line=None):
    """warnings.showwarning = simple_showwarning"""
    # Only print the formatted message
    print(message, file=file or sys.stderr)


def seconds_to_hms(seconds) -> str:
    """Convert seconds to HHMMSS format.

    :param seconds: 
    :returns: 

    """
    # Ignore missing or already formatted entries
    if pd.isna(seconds) or isinstance(seconds, str):
        return seconds if isinstance(seconds, str) else ""
    try:
        td = timedelta(seconds=float(round(seconds)))
        s = str(td)
        # Drop leading 0: if no hours
        if s.startswith("0:"):
            s = s[2:]
        return s
    except Exception:
        # Fallback for unexpected types
        return str(seconds)


def is_time_format(hms_str: str) -> bool:
    """HH:MM:SS or H:MM:SS"""
    return bool(re.fullmatch(r"\d{1,2}:\d{2}:\d{2}", hms_str))


# def write_spreadsheet(df: pd.DataFrame,
#                       filename: str,
#                       sheet_name="Sheet1",
#                       index=False):
#     """
#     Write a DataFrame to .xlsx or .ods automatically based on file extension.

#     Args:
#         df: pandas DataFrame to write
#         filename: output file path
#         sheet_name: name of the sheet (default "Sheet1")
#         index: whether to write the DataFrame index (default False)
#     """
#     ext = os.path.splitext(filename)[1].lower()

#     # if ext == ".xls":
#     #     engine = "xlwt"
#     if ext == ".xlsx":
#         engine = "openpyxl"
#     elif ext == ".ods":
#         engine = "odf"
#     else:
#         raise ValueError(
#             f"Unsupported spreadsheet extension: {ext}. Use .xlsx or .ods")

#     # Write the DataFrame
#     with pd.ExcelWriter(filename, engine=engine) as writer:
#         df.to_excel(writer, sheet_name=sheet_name, index=index)
#         logger.info(
#             f"✅ DataFrame written to {filename} using engine '{engine}'")


def normalise_member(x):
    """Member is a string yes or no.
    Usage: df['Sail No'] = df['Sail No'].apply(normalize_sail_no)
    :param x:
    :returns:
    """
    # missing values become ""
    if x is None:
        return "NO"
    return str(x).strip().upper()


def normalize_sail_no(x):
    """Sail numbers can be strings or integers.  But pandas excel might read them as floats so fix them all to be
    strings without decimals.
    Usage: df['Sail No'] = df['Sail No'].apply(normalize_sail_no)
    :param x:
    :returns:
    """
    # missing values become ""
    if x is None or (isinstance(x, float) and np.isnan(x)):
        return np.nan  # ""
    # floats like 2890.0 -> "2890"
    if isinstance(x, float) and x.is_integer():
        return str(int(x))
    # int -> str
    if isinstance(x, int):
        return str(x)
    # everything else -> str
    return str(x).strip().upper()


def sail_no_to_ID(sail_no):
    """Conver Sail No to an ID."""
    return sail_no.strip().upper()


def create_unique_id_index(df: pd.DataFrame,
                           workbook_name: str,
                           sheet_name: str = ""):
    """Create unique IDs from Sail Numbers and ensure they are unique.
    Apply this to competitors sheet and to each race sheet."""
    df = df.copy()  # necessary!
    df["ID"] = df["Sail No"].apply(sail_no_to_ID)
    # Find missing Sail Numbers
    missing_mask = df["Sail No"].isna() | (df["ID"] == "")
    if missing_mask.any():
        warnings.warn(SheetWarning(
            f'Missing Sail Numbers!'
            f'{df.loc[missing_mask, :]}',
            workbook_name=workbook_name,
            sheet_name=sheet_name),
                      stacklevel=2)
    else:
        logger.info(f'✅ No missing Sail Numbers in "{sheet_name}".')
        # print(f"✅ No missing Sail Numbers{source}!")

    # Find duplicates:
    duplicates = df[df["ID"].duplicated(keep=False)]
    if not duplicates.empty:
        raise SheetError(
            f'Duplicate IDs based on Sail Numbers found!'
            f'{df.loc[duplicates.index]}',
            workbook_name=workbook_name,
            sheet_name=sheet_name)
    else:
        logger.info(f'✅ All Sail Numbers are unique in "{sheet_name}"!')
    df = df.set_index("ID")
    return df


def to_capitalized_with_spaces(s):
    # Add spaces before internal capitals (e.g. FinishTime → Finish Time)
    s = str(s)  # convert to string for safety
    s = re.sub(r'(?<=[a-z])([A-Z])', r' \1', s)
    # Replace underscores with spaces
    s = re.sub(r'[_\s]+', ' ', s.strip())
    # Title Case
    return s.title()


# def race_label(race_no: int) -> str:
#     """Create a column label for presentation.

#     :param race_no: from Race_No index.
#     :returns: short hand name "R1", "R2" etc.

#     """
#     if race_no < 1:
#         raise ValueError(f"Invalid race number: {race_no}")
#     return f"R{race_no}"

# def normalise_competitor_headers(df: pd.DataFrame, regex_map: dict):
#     """Normalise headers to standard names.
#     A partial match is sufficient.

#     :param df: input dataframe.
#     :param regex_map: map acceptable names to internal preferred names.
#         e.g. competitor_headers_map = {
#           r"helm|skipper|helms?": "Skipper",
#           r"crew": "Crew",
#           r"sail[\\s_]*no|sail[\\s_]*number|sail": "Sail Number",
#           r"boat[\\s_]*name|name": "Boat Name",
#           r"sailing[\\s_]*club|club": "Club",
#           r"tansw[\\s_]*member|member": "Member",
#           r"include": "Include",
#           r"sailing[\\s_]*club|c|club": "Club",
#         }
#     :returns: modified dataframe.

#     """
#     new_cols = []
#     for col in df.columns:
#         col_clean = col.strip().lower()
#         replaced = None

#         for pattern, preferred in regex_map.items():
#             if re.fullmatch(pattern, col_clean) or re.search(
#                     pattern, col_clean):
#                 replaced = preferred
#                 break

#         new_cols.append(replaced if replaced else col)
#     df.columns = new_cols
#     return df

# def check_headers(df: pd.DataFrame,
#                   valid_headers: list[str],
#                   filename: Path,
#                   sheetname: str = "",
#                   is_report_unexpected: bool = False):
#     """Check expected headers are valid

#     :param df:
#     :param valid_headers: valid headers
#     :returns: True if all OK, else False.
#     """
#     # Compute issues
#     missing_headers = [h for h in valid_headers if h not in df.columns]
#     unexpected_headers = [h for h in df.columns if h not in valid_headers]
#     # Report
#     source = ""
#     if filename:
#         source += f" in file \"{filename}\""
#     if sheetname:
#         source += f", in sheet \"{sheetname}\""
#     if missing_headers or (unexpected_headers and is_report_unexpected):
#         s = "⚠️ Header name issues found"
#         logger.error(f'\n{s}{source}:', stacklevel=2)
#         if missing_headers:
#             print("  Missing expected headers:", missing_headers)
#         if unexpected_headers:
#             print("  Unexpected or misspelt headers:", unexpected_headers)
#         print("\
#   NOTE: Make sure the first row (only) has the correct header names!\n\
#         The second row and following should be data!")
#         logger.debug(f'I read this: \n{df.to_string(index=False)}',
#                      stacklevel=2)
#         # raise ValueError(f'Bad or missing header!')
#         exit(1)
#     else:
#         print(f"✅ All headers are valid{source}!")
#     return bool(missing_headers)


def df_races_to_csv(df, basename="debug"):
    """Multi-Index DataFrame to CSV"""
    #from datetime import datetime
    #filename = f"{basename}_{datetime.now():%H%M%S}.csv"
    df = df.reset_index()  # flatten indexes.
    filename = f"{basename}.csv"
    df.to_csv(filename, index=False)
    print(f"→ {filename}")
    return df


# def df_series_to_csv(df_scores, basename="debug"):
#     """Multi-Index DataFrame to CSV"""
#     #from datetime import datetime
#     #filename = f"{basename}_{datetime.now():%H%M%S}.csv"
#     df_scores = df_scores.reset_index()  # flatten indexes.
#     filename = f"{basename}.csv"
#     df_scores.to_csv(filename, index=False)
#     print(f"→ {filename}")
#     return df_scores

# def format_and_export_OLD(df: pd.DataFrame,
#                           preferred_order: list[str],
#                           filename: str | Path | None = None,
#                           sheet_name: str = "Sheet1",
#                           show: bool = True,
#                           justify: str = "center") -> pd.DataFrame:
#     """
#     Reorders DataFrame columns, prints a neat preview, and optionally exports to Excel.

#     Parameters
#     ----------
#     df : pd.DataFrame
#         The DataFrame to process.
#     preferred_order : list[str]
#         List of column names in desired order.
#         Missing columns are ignored; extras appear at the end.
#     filename : str | Path | None
#         Path to Excel file to save (if None, no export is done).
#     sheet_name : str
#         Excel sheet name (default: 'Sheet1').
#     show : bool
#         Whether to print a pretty version in the console.
#     justify : str
#         Text justification for console display ('left', 'center', 'right').

#     Returns
#     -------
#     pd.DataFrame
#         The reordered DataFrame.
#     """

#     # Reorder columns (keeping only those that exist)
#     cols = [c for c in preferred_order if c in df.columns]
#     extras = [c for c in df.columns if c not in cols]
#     df = pd.DataFrame(df[cols + extras])

#     if show:
#         logger.warning('FIXME: tabulate')
#         # print("\n" + tabulate(df, headers="keys", tablefmt="psql", showindex=False, numalign=justify))

#     if filename:
#         filename = Path(filename)
#         with pd.ExcelWriter(filename, engine="openpyxl") as writer:
#             df.to_excel(writer, index=False, sheet_name=sheet_name)
#         print(f"\n✅ Saved to {filename.resolve()}")

#     return df
