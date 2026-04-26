import logging
import sys
from dataclasses import dataclass
from typing import Literal

import numpy as np
import pandas as pd
from pandas.io.formats.style import Styler

from .exporters.html_tables import HtmlTableSpec
from .exporters.styling.context import StylerContext
from .exporters.styling.rules import (apply_discards, apply_formatters,
                                      apply_race_positions)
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
    df: pd.DataFrame  # display dataframe
    series_view: SeriesView

    # table_spec: HtmlTableSpec

    # def __init__(self, df: pd.DataFrame):
    #     self.df = df

    def series_summary(self):
        pass
        # df_view = self._build_series_summary(self.df)
        # return self._style_series_summary(df_view)

    def race_results(
        self,  # pyright: ignore 
        # df: pd.DataFrame,
        # table_spec: HtmlTableSpec,
        table_attributes: str | None = None,
        is_discard_brackets=True,
    ) -> Styler:
        """
        Build a Pandas Styler for a display DataFrame.
        All renaming must be done prior to this method.
        You can't rename styled columns!
        :param df: 
        :param table_spec: 
        :param axis: Whether main labels are "columns", e.g. Race results or "rows" e.g. Race analytics.
        :param is_discard_brackets: if True add real brackets to discard columns which are objects or sting types (not timedeltas)
        :returns: df_display and styler
        """
        # --------------------------------------------------------------
        # Get styler with renamed columns:
        ctx = StylerContext.from_raw_df(
            self.df,
            self.series_view.table_spec,
            axis="columns",
            is_discard_brackets=is_discard_brackets)
        apply_formatters(ctx)
        apply_discards(ctx)
        apply_race_positions(ctx)
        ctx.finalise()
        if table_attributes:
            ctx.styler.set_table_attributes(table_attributes)
        return ctx.styler
