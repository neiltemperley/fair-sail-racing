import logging
import sys
from dataclasses import dataclass
from pprint import pformat

import numpy as np
import pandas as pd

from ..columns.canonical import Col, Grp, Lvl
from ..columns.column_spec import COLUMN_SPECS, rename_canonical_to_display_new
from ..columns.semantic import SemanticCol, canonical
from ..series import Series
from ..utils import FleetType
# from .html_tables import HtmlTableSpec, apply_column_kinds
from .series_view import SeriesView

# ##############################################################
logger = logging.getLogger(__name__)
handler = logging.StreamHandler(sys.stdout)
formatter_str: str = '%(levelname)-8s:%(filename)-15s:%(lineno)4d: %(funcName)-12s: %(message)s'
formatter = logging.Formatter(formatter_str)
handler.setFormatter(formatter)
logger.addHandler(handler)
logger.setLevel(logging.DEBUG)  # DEBUG, INFO, WARNING, ERROR

# ##############################################################


@dataclass
class SeriesStyler:
    df: pd.DataFrame

    # def __init__(self, df: pd.DataFrame):
    #     self.df = df

    def race_summary(self):
        df_view = self._build_race_summary(self.df)
        return self._style_race_summary(df_view)

    def series_summary(self):
        df_view = self._build_series_summary(self.df)
        return self._style_series_summary(df_view)
