import logging
import sys
from pathlib import Path

import pandas as pd

from .utils import (check_headers, create_unique_ids, normalise_member, normalize_preseries_handicap_quality, to_capitalized_with_spaces,
                    normalise_competitor_headers, normalize_sail_no, normalise_member)

# ##############################################################
logger = logging.getLogger(__name__)
handler = logging.StreamHandler(sys.stdout)
formatter_str: str = '%(levelname)-8s:%(filename)-15s:%(lineno)4d: %(funcName)-12s: %(message)s'
formatter = logging.Formatter(formatter_str)
handler.setFormatter(formatter)
logger.addHandler(handler)
logger.setLevel(logging.DEBUG)  # DEBUG, INFO, WARNING, ERROR
# ##############################################################

# Use this to convert various names to the standard names:
competitor_headers_map: dict = {
    r"sail[\s_]*no|sail[\s_]*number|sail": "Sail No",
    r"boat[\s_]*name|name": "Boat Name",
    r"helm|skipper|helms?": "Skipper",
    r"crew": "Crew",
    r"sailing[\s_]*club|club": "Club",
    r"tansw[\s_]*member|member": "Member",
}


def load_competitors(
    race_series_file: Path,
    competitors_sheetname="Competitors",
    # is_members_only: bool = True,
) -> pd.DataFrame:
    """
        Load competitors from Excel or CSV.
        Must have: 'Sail No', 'Skipper', 'Crew', 'Club', optional 'Yardstick'.
        Does basic column names cleaning.
        """
    if race_series_file.suffix.lower() in [".xlsx", ".xls"]:
        df = pd.read_excel(race_series_file, sheet_name=competitors_sheetname)
    else:
        df = pd.read_csv(race_series_file)
    # Ensure title case on all header names:
    df.columns = [to_capitalized_with_spaces(c) for c in df.columns]
    valid_headers = [
        "Sail No",
        "Boat Name",
        "Skipper",
        "Crew",
        "Club",
        "Pre-Series Handicap",
        "Handicap Confidence",
    ]
    df = normalise_competitor_headers(df, competitor_headers_map)
    if check_headers(df, valid_headers, race_series_file, sheetname=competitors_sheetname, is_report_unexpected=False):
        pass
    df['Sail No'] = df['Sail No'].apply(normalize_sail_no)
    df["Handicap Confidence"] = df["Handicap Confidence"].apply(normalize_preseries_handicap_quality)  # clean data
    df["Member"] = df["Member"].apply(normalise_member)
    df["Include"] = df["Include"].apply(normalise_member)
    # if is_members_only:
    #     df = df[df["Member"].astype(str).str.strip() == "YES"]
    # Remove rows with missing Sail No
    df = df.dropna(subset=["Sail No"])
    df = df[df["Sail No"].astype(str).str.strip() != ""]
    # logger.debug(f'df["Sail No"] \t= \n{df["Sail No"]}')
    # --------------------------------------------------------------
    create_unique_ids(df, race_series_file, sheetname=competitors_sheetname)
    # df.insert(0, "ID", df.pop("ID"))  # move ID column to 1st column
    df = df.set_index("ID")  # use this for lookups.
    # logger.debug(f'Competitor df \t= \n{df}')
    return df
