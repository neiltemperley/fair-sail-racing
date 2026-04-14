import logging
import sys
from dataclasses import dataclass, field

import pandas as pd

# # ##############################################################
# logger = logging.getLogger(__name__)
# handler = logging.StreamHandler(sys.stdout)
# formatter_str: str = '%(levelname)-8s:%(filename)-15s:%(lineno)4d: %(funcName)-12s: %(message)s'
# formatter = logging.Formatter(formatter_str)
# handler.setFormatter(formatter)
# logger.addHandler(handler)
# logger.setLevel(logging.DEBUG)  # DEBUG, INFO, WARNING, ERROR
# ##############################################################


@dataclass
class PlacingResults:
    """
    Results of placings in all races.
    We use this to support caching.
    """
    # These are df_races long format with core data and divisions with placings, i.e. points and rank.
    df_scratch: pd.DataFrame
    df_handicap: pd.DataFrame
