import logging
import sys
from dataclasses import dataclass
from typing import TYPE_CHECKING

import pandas as pd
from pandas.io.formats.style import Styler

from ..columns.column_spec import ColumnSpec
from ..columns.canonical import Grp
from .exporters.styling.context import StylerContext
from .exporters.styling.rules import (apply_column_formatters,
                                      apply_competitor_metric_formatters,
                                      apply_discards, apply_race_positions,
                                      apply_single_level_row_formatters)

if TYPE_CHECKING:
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
    series_view: "SeriesView"
    label_meta: dict[str | tuple[Grp, ...], ColumnSpec]

    # Default styling method set by instantiator:
    # e.g. SeriesStyler(df_display, self, table_styler=SeriesStyler.race_results)
    # table_styler: Callable[[], Styler]
    # style_key: str

    # @staticmethod
    # def _registry():
    #     return {
    #         "race_results": SeriesStyler.race_results,
    #         # "summary": SeriesStyler.summary,
    #     }

    # def table_styler(self):
    #     func = self._registry()[self.style_key]
    #     return func(self.df, self.view)

    def competitor_metrics_event(
        self,
        table_attributes: str | None = None,
    ) -> Styler:
        """
        Style an competitor metrics event table with labels in rows.
        All renaming must be done prior to this method. You can't rename styled columns!
        :returns: styler
        """
        # Data to pass to each "apply_...()" stage:
        ctx = StylerContext.from_raw_df(self.df,
                                        self.series_view.table_spec,
                                        self.label_meta,
                                        axis="columns")
        apply_competitor_metric_formatters(ctx)
        ctx.finalise()
        if table_attributes:
            ctx.styler.set_table_attributes(table_attributes)
        # Hide row indexes; assumes copy of index is a column for display.
        # ctx.styler.hide(axis="index")
        return ctx.styler

    def fleet_metrics_event(
        self,
        table_attributes: str | None = None,
    ) -> Styler:
        """
        Style an fleet metrics event table with labels in rows.
        All renaming must be done prior to this method. You can't rename styled columns!
        :returns: styler
        """
        # Data to pass to each "apply_...()" stage:
        ctx = StylerContext.from_raw_df(self.df,
                                        self.series_view.table_spec,
                                        label_meta=self.label_meta,
                                        axis="rows")
        apply_single_level_row_formatters(ctx)
        ctx.finalise()
        if table_attributes:
            ctx.styler.set_table_attributes(table_attributes)
        # Hide row indexes; assumes copy of index is a column for display.
        ctx.styler.hide(axis="index")
        return ctx.styler

    def fleet_metrics_by_race(
        self,
        table_attributes: str | None = None,
    ) -> Styler:
        """
        Style an fleet metrics by race table with labels in rows.
        All renaming must be done prior to this method. You can't rename styled columns!
        :returns: styler
        """
        # Data to pass to each "apply_...()" stage below:
        ctx = StylerContext.from_raw_df(self.df,
                                        self.series_view.table_spec,
                                        self.label_meta,
                                        axis="rows")
        apply_single_level_row_formatters(ctx)
        ctx.finalise()
        if table_attributes:
            ctx.styler.set_table_attributes(table_attributes)
        # Hide row indexes; assumes copy of index is a column for display.
        ctx.styler.hide(axis="index")
        return ctx.styler

    def race_results(
        self,
        table_attributes: str | None = None,
        is_discard_brackets=True,
    ) -> Styler:
        """
        Build a Pandas Styler for a race results display DataFrame.
        All renaming must be done prior to this method.
        You can't rename styled columns!
        :param is_discard_brackets: if True add real brackets to discard columns which are objects or sting types (not timedeltas)
        :returns: styler
        """
        # Data to pass to each "apply_...()" stage:
        ctx = StylerContext.from_raw_df(
            self.df,
            self.series_view.table_spec,
            label_meta=self.label_meta,
            axis="columns",
            is_discard_brackets=is_discard_brackets)
        apply_column_formatters(ctx)
        # apply_race_result_formatters(ctx)
        apply_discards(ctx)
        apply_race_positions(ctx)
        ctx.finalise()
        if table_attributes:
            ctx.styler.set_table_attributes(table_attributes)
        return ctx.styler

    def sign_on_off_event(
        self,
        table_attributes: str | None = None,
    ) -> Styler:
        """
        Build a Pandas Styler for a sign on/off sheet display DataFrame.
        All renaming must be done prior to this method.
        You can't rename styled columns!
        :returns: styler
        """
        # Data to pass to each "apply_...()" stage:
        ctx = StylerContext.from_raw_df(
            self.df,
            self.series_view.table_spec,
            label_meta=self.label_meta,
            axis="columns",
        )
        apply_column_formatters(ctx)
        ctx.finalise()
        if table_attributes:
            ctx.styler.set_table_attributes(table_attributes)
        return ctx.styler
