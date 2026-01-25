import logging
import re
import sys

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


def handicap_confidence(
    value: object,
    *,  # means keyword only parameters follow.
    column_name: str = "<unknown column>",
    workbook_name: str = "<unknown workbook>",
    sheet_name: str = "<unknown sheet>",
) -> str | None:
    """Normalises values of handicap confidence.
    df["Confidence"] = df["Confidence"].map(partial(handicap_confidence, workbook_name="x", sheet_name="y"))
    returns: None on empty cell, else canonical value if matched.
    """
    patterns = [
        (re.compile(r"^(Hi|High|H)", re.I), "High"),
        (re.compile(r"^(Med|Medium|M)", re.I), "Medium"),
        (re.compile(r"^(Low|L)", re.I), "Low"),
        (re.compile(r"^(Zero|None|0)", re.I), "Zero"),
    ]
    # logger.debug(f'value \t= \n{value} in {sheet_name}')
    # Is empty cell?
    if pd.isna(value):  # pyright: ignore
        return None
    text = str(value).strip()
    for regex, canonical in patterns:
        if regex.match(text):
            return canonical
    raise ValueError(
        f"\n❌ Invalid value {value!r} in column \"{column_name}\"!\n"
        f"  See sheet '{sheet_name}' in workbook '{workbook_name}'.")


def normalize_preseries_handicap_quality_OLD(value: str) -> str:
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
    if re.search(r"^(hi|high|h)\b", p):
        return "High"
    if re.search(r"^(med|medium|m)\b", p):
        return "Medium"
    if re.search(r"^(low|l)\b", p):
        return "Low"
    if re.search(r"^(zero|none|0)\b", p):
        return "Zero"
    s = "⚠️ Pre-Series Handicap Confidence issues found"
    print(f'\n{s}:')
    print("  Unexpected or misspelt confidence values:", value)
    # print("Note:\n" + self.confidence_help())
    # logger.debug(f'I read this: \n{df.to_string(index=False)}')
    return "Unknown"


def handicap_confidence_series(
    series: pd.Series,
    workbook_name: str = "<unknown workbook>",
    sheet_name: str = "<unknown sheet>",
) -> pd.Series:
    """Validates and normalises values of handicap confidence.
    """
    patterns = [
        (re.compile(r"^high", re.I), "High"),
        (re.compile(r"^(medium|med)", re.I), "Medium"),
        (re.compile(r"^low", re.I), "Low"),
        (re.compile(r"^zero", re.I), "Zero"),
    ]

    def _map(value):
        if pd.isna(value):
            return pd.NA
        text = str(value).strip()
        for regex, canonical in patterns:
            if regex.match(text):
                return canonical
        #raise ValueError(f"Invalid level value: {value!r}")
        raise ValueError(
            f"Invalid 'Confidence Level' value {value!r}.\n"
            f"  See sheet '{sheet_name}' in workbook '{workbook_name}'.")

    return series.map(_map)
