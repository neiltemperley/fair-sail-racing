import logging
import sys
from pathlib import Path

import pandas as pd

from .utils import (check_headers, create_unique_ids, normalize_preseries_handicap_quality, to_capitalized_with_spaces)

# ##############################################################
logger = logging.getLogger(__name__)
handler = logging.StreamHandler(sys.stdout)
formatter_str: str = '%(levelname)-8s:%(filename)-15s:%(lineno)4d: %(funcName)-12s: %(message)s'
formatter = logging.Formatter(formatter_str)
handler.setFormatter(formatter)
logger.addHandler(handler)
logger.setLevel(logging.DEBUG)  # DEBUG, INFO, WARNING, ERROR
# ##############################################################


def load_competitors(race_series_file: Path, competitors_sheetname="Competitors") -> pd.DataFrame:
    """
        Load competitors from Excel or CSV.
        Must have: 'Sail No', 'Helm', 'Crew', 'Club', optional 'Yardstick'.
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
        "Helm",
        "Crew",
        "Club",
        "Pre-Series Handicap",
        "Handicap Confidence",
    ]
    if check_headers(df, valid_headers, race_series_file, sheetname=competitors_sheetname):
        pass
    create_unique_ids(df, race_series_file, sheetname=competitors_sheetname)
    df["Sail No"] = df["Sail No"].astype(str)
    df["Handicap Confidence"] = df["Handicap Confidence"].apply(normalize_preseries_handicap_quality)  # clean data
    # df.insert(0, "ID", df.pop("ID"))  # move ID column to 1st column
    df = df.set_index("ID")  # use this for lookups.
    # logger.debug(f'Competitor df \t= \n{df}')
    return df
