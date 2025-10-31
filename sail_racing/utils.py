import logging
import os
import re
import sys
# from datetime import datetime, timedelta, time
from pathlib import Path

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


def normalize_preseries_handicap_quality(value: str) -> str:
    """Handicap quality is High, Medium or Zero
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


def check_unique_sailnos(df: pd.DataFrame, filename: Path, sheetname: str = ""):
    # Normalize Sail No for consistent comparison
    df_orig = df.copy()
    source = ""
    if filename:
        source += f" in file '{filename}'"
    if sheetname:
        source += f" and sheet '{sheetname}'"
    # --------------------------------------------------------------
    df["SailNoNorm"] = df["Sail No"].astype(str).str.strip().str.upper()
    # Find missing Sail Numbers
    missing_mask = df["Sail No"].isna() | (df["Sail No"].astype(str).str.strip() == "")
    if missing_mask.any():
        print(f"⚠️ Missing Sail Numbers found{source}:")
        print(df_orig.loc[missing_mask, :])
    else:
        print(f"✅ No missing Sail Numbers{source}!")

    # Find duplicates:
    duplicates = df[df["SailNoNorm"].duplicated(keep=False)]
    if not duplicates.empty:
        print(f'⚠️ Duplicate Sail Numbers found{source}:')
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
        logger.error(f'\n{s}{source}:')
        if missing_headers:
            print("  Missing expected headers:", missing_headers)
        if unexpected_headers:
            print("  Unexpected or misspelt headers:", unexpected_headers)
        print("\
  NOTE: Make sure the first row (only) has the correct header names!\n\
        The second row and following should be data!")
        logger.debug(f'I read this: \n{df.to_string(index=False)}')
        # raise ValueError(f'Bad or missing header!')
        exit(1)
    else:
        print(f"✅ All headers are valid{source}!")
    return bool(missing_headers)
