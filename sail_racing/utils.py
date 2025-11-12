import logging
import os
import re
import sys
# from datetime import datetime, timedelta, time
from pathlib import Path
from datetime import timedelta

import pandas as pd
from tabulate import tabulate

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
    "Sail No", "Boat Name", "Helm", "Crew", "Club", "Start Date", "Start Time", "Finish Time", "Elapsed Time", "Elapsed", "Valid", "Status", "Placing",
    "Points", "Discard", "Corrected Elapsed", "Handicap Placing", "Handicap Points", "HER", "Pre-Race Handicap", "Race Performance", "Blend Factor",
    "Performance Increase", "Post-Race Handicap", "Handicap Discard"
]

non_finish_codes = ["DNS", "DNF", "OCS", "RET", "BFD", "UFD", "DSQ"]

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


def seconds_to_hms(seconds) -> str:
    """TODO describe function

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


def normalize_preseries_handicap_quality(value: str) -> str:
    """Handicap quality is Very, High, Medium or Zero
    Usage:
    df["Handicap Quality"] = df["Handicap Quality"].apply(normalize_handicap_quality)
    """
    if pd.isna(value):
        return "Unknown"
    text = str(value).lower()
    # Split on common separators
    # parts = re.split(r"[|/,;]+", text)
    # for p in parts:
    p = text
    p = p.strip()
    if re.search(r"\b(hi|high|h)\b", p):
        return "High"
    if re.search(r"\b(med|medium|m)\b", p):
        return "Medium"
    if re.search(r"\b(zero|none|0)\b", p):
        return "Zero"
    return "Unknown"


def write_spreadsheet(df: pd.DataFrame, filename: str, sheet_name="Sheet1", index=False):
    """
    Write a DataFrame to .xlsx or .ods automatically based on file extension.
    
    Args:
        df: pandas DataFrame to write
        filename: output file path
        sheet_name: name of the sheet (default "Sheet1")
        index: whether to write the DataFrame index (default False)
    """
    ext = os.path.splitext(filename)[1].lower()

    # if ext == ".xls":
    #     engine = "xlwt"
    if ext == ".xlsx":
        engine = "openpyxl"
    elif ext == ".ods":
        engine = "odf"
    else:
        raise ValueError(f"Unsupported spreadsheet extension: {ext}. Use .xlsx or .ods")

    # Write the DataFrame
    with pd.ExcelWriter(filename, engine=engine) as writer:
        df.to_excel(writer, sheet_name=sheet_name, index=index)
    print(f"✅ DataFrame written to {filename} using engine '{engine}'")


def sail_no_to_ID(sail_no):
    """Conver Sail No to an ID."""
    return sail_no.strip().upper()


def create_unique_ids(df: pd.DataFrame, filename: Path, sheetname: str = ""):
    """Create unique IDs from Sail Numbers and ensure they are unique.
    Apply this to competitors sheet and to each race sheet."""
    df_orig = df.copy()
    source = ""
    if filename:
        source += f" in file '{filename}'"
    if sheetname:
        source += f" and sheet '{sheetname}'"
    # --------------------------------------------------------------
    df["ID"] = df["Sail No"].astype(str).apply(sail_no_to_ID)  # astype(str).str.strip().str.upper()
    # Find missing Sail Numbers
    missing_mask = df["Sail No"].isna() | (df["ID"] == "")
    if missing_mask.any():
        print(f"⚠️ Missing Sail Numbers found{source}:")
        print(df_orig.loc[missing_mask, :])
    else:
        print(f"✅ No missing Sail Numbers{source}!")

    # Find duplicates:
    duplicates = df[df["ID"].duplicated(keep=False)]
    if not duplicates.empty:
        print(f'⚠️ Duplicate IDs base on Sail Numbers found{source}:')
        print(df_orig.loc[duplicates.index])
    else:
        print(f"✅ All Sail Numbers are unique{source}!")


def to_capitalized_with_spaces(s):
    # Add spaces before internal capitals (e.g. FinishTime → Finish Time)
    s = re.sub(r'(?<=[a-z])([A-Z])', r' \1', s)
    # Replace underscores with spaces
    s = re.sub(r'[_\s]+', ' ', s.strip())
    # Title Case
    return s.title()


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
    source = ""
    if filename:
        source += f" in file '{filename}'"
    if sheetname:
        source += f", in sheet '{sheetname}'"
    if missing_headers or unexpected_headers:
        s = "⚠️ Header name issues found"
        logger.error(f'\n{s}{source}:', stacklevel=2)
        if missing_headers:
            print("  Missing expected headers:", missing_headers)
        if unexpected_headers:
            print("  Unexpected or misspelt headers:", unexpected_headers)
        print("\
  NOTE: Make sure the first row (only) has the correct header names!\n\
        The second row and following should be data!")
        logger.debug(f'I read this: \n{df.to_string(index=False)}', stacklevel=2)
        # raise ValueError(f'Bad or missing header!')
        exit(1)
    else:
        print(f"✅ All headers are valid{source}!")
    return bool(missing_headers)


def df_races_to_csv(df, basename="debug"):
    """Multi-Index DataFrame to CSV"""
    #from datetime import datetime
    #filename = f"{basename}_{datetime.now():%H%M%S}.csv"
    df = df.reset_index()  # flatten indexes.
    filename = f"{basename}.csv"
    df.to_csv(filename, index=False)
    print(f"→ {filename}")
    return df


def format_and_export(df: pd.DataFrame,
                      preferred_order: list[str],
                      filename: str | Path | None = None,
                      sheet_name: str = "Sheet1",
                      show: bool = True,
                      justify: str = "center") -> pd.DataFrame:
    """
    Reorders DataFrame columns, prints a neat preview, and optionally exports to Excel.

    Parameters
    ----------
    df : pd.DataFrame
        The DataFrame to process.
    preferred_order : list[str]
        List of column names in desired order.
        Missing columns are ignored; extras appear at the end.
    filename : str | Path | None
        Path to Excel file to save (if None, no export is done).
    sheet_name : str
        Excel sheet name (default: 'Sheet1').
    show : bool
        Whether to print a pretty version in the console.
    justify : str
        Text justification for console display ('left', 'center', 'right').

    Returns
    -------
    pd.DataFrame
        The reordered DataFrame.
    """

    # Reorder columns (keeping only those that exist)
    cols = [c for c in preferred_order if c in df.columns]
    extras = [c for c in df.columns if c not in cols]
    df = df[cols + extras]

    if show:
        print("\n" + tabulate(df, headers="keys", tablefmt="psql", showindex=False, numalign=justify))

    if filename:
        filename = Path(filename)
        with pd.ExcelWriter(filename, engine="openpyxl") as writer:
            df.to_excel(writer, index=False, sheet_name=sheet_name)
        print(f"\n✅ Saved to {filename.resolve()}")

    return df
