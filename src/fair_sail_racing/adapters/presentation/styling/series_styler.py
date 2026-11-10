# Copyright (c) 2025-2026 Neil Temperley
# SPDX-License-Identifier: MIT
# See the LICENSE file in the project root for full license text.
# https://github.com/neiltemperley/fair-sail-racing

import logging
import sys
from dataclasses import dataclass
from typing import TYPE_CHECKING

import pandas as pd
from fair_sail_racing.schema import ColumnSpec, Grp
from pandas.io.formats.style import Styler

from .context import StylerContext
from .rules import (apply_column_formatters,
                    apply_competitor_metric_formatters, apply_discards,
                    apply_race_positions, apply_single_level_row_formatters)

if TYPE_CHECKING:
    from ..views.series_view import SeriesView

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

    def competitor_info_event(
        self,
        table_attributes: str | None = None,
    ) -> Styler:
        # Basic column styling:
        return self.sign_on_off_event(table_attributes)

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
