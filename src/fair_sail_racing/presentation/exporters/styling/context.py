"""Define the different kinds of HTML tables possible."""
from __future__ import annotations

import logging
import sys
from dataclasses import dataclass, field
from typing import Literal

import pandas as pd
from pandas.io.formats.style import Styler

from fair_sail_racing.excel.specs.base import ColumnSpec

from ..display import rename_for_display
from ..html_tables import TABLE_STYLES, HtmlTableSpec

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
class StylerContext:
    """Lightweight context data container for styler.
    Holds state information of the styler as it is built from
    various functions.
    Usage: pass this around to functions that build a styled dataframe."""
    df: pd.DataFrame
    table_spec: "HtmlTableSpec"
    label_meta: dict  # row OR column name (can be MultiIndex)
    axis: Literal["columns", "rows"]
    is_discard_brackets: bool = True
    df_td_classes: pd.DataFrame = field(init=False)
    formatters: dict[tuple[str, str], str] = field(default_factory=dict)
    hidden_labels: list[tuple[str, str]] = field(default_factory=list)

    _styler: Styler = field(init=False, repr=False)

    def __post_init__(self):
        self.df_td_classes = pd.DataFrame("",
                                          index=self.df.index,
                                          columns=self.df.columns)
        # This assignment creates a new styler SO ONLY DO IT ONCE!
        self._styler = self.df.style

    @property
    def styler(self) -> Styler:
        return self._styler

    @property
    def labels(self) -> pd.Index:
        """Get 'labels' column headers or row indexes
        depending on type of table defined by self.axis.

        :returns: pd.Index
        """
        return self.df.columns if self.axis == "columns" else self.df.index

    def add_css_class(self, row_mask, col_mask, css_cls: str):
        self.df_td_classes.loc[row_mask, col_mask] += f" {css_cls}"

    @classmethod
    def from_raw_df(
        cls,
        df: pd.DataFrame,
        table_spec: "HtmlTableSpec",
        label_meta: dict,  # row OR column label names
        axis: Literal["columns", "rows"],
        is_discard_brackets: bool = True,
    ):
        """Usage: ctx, df_display = StylerContext.from_raw_df(df, table_spec, axis)

        :param cls: 
        :param df: 
        :param table_spec: 
        :param axis: 
        :returns: StylerContext object and display dataframe.

        """
        logger.warning('FIXME: No rename here any longer. 2026-04-21 21:09')
        df_display = df
        return cls(df_display,
                   table_spec,
                   label_meta,
                   axis,
                   is_discard_brackets=is_discard_brackets)

    @classmethod
    def from_raw_df_renamed(
        cls,
        df: pd.DataFrame,
        table_spec: "HtmlTableSpec",
        axis: Literal["columns", "rows"],
        is_discard_brackets: bool = True,
    ):
        """Usage: ctx, df_display = StylerContext.from_raw_df(df, table_spec, axis)

        :param cls: 
        :param df: 
        :param table_spec: 
        :param axis: 
        :returns: StylerContext object and display dataframe.

        """
        df_display = rename_for_display(df, table_spec, axis)
        return cls(df_display,
                   table_spec,
                   axis,
                   is_discard_brackets=is_discard_brackets)

    def safe_formatter(self, fmt):

        def f(x):
            """If we try to format a string with
            a float ".f" or int we fail and return no change.
            :param x: 
            :returns: 
            """
            try:
                return fmt.format(x)
            except Exception:
                return x

        return f

    def finalise(self):
        """Activate styler formatters and hiding.
        This is the final step in producing a valid styler.

        :returns: 

        """
        if self.axis == "columns":
            self.styler.format(self.formatters, na_rep="")  # type: ignore
        else:
            idx = pd.IndexSlice
            for label, fmt in self.formatters.items():
                self.styler.format(self.safe_formatter(fmt),
                                   subset=idx[label, :],
                                   na_rep="")

        # Apply classes:
        self.styler.set_td_classes(self.df_td_classes)

        if self.hidden_labels:
            self.styler.hide(subset=self.hidden_labels,
                             axis=1 if self.axis == "columns" else 0)
        # Hide the index column in rendered output
        if self.axis == "columns":
            self.styler.hide(axis="index")
        # It's probably best to set table styles in each template
        # instead of this!
        self.styler.set_table_styles(TABLE_STYLES)  # type: ignore
        return
