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


def df_races_to_csv(df, basename="debug"):
    """Multi-Index DataFrame to CSV"""
    #from datetime import datetime
    #filename = f"{basename}_{datetime.now():%H%M%S}.csv"
    df = df.reset_index()  # flatten indexes.
    filename = f"{basename}.csv"
    df.to_csv(filename, index=False)
    print(f"→ {filename}")
    return df
