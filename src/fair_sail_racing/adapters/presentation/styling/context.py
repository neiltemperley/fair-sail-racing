# Copyright (c) 2025-2026 Neil Temperley
# SPDX-License-Identifier: MIT
# See the LICENSE file in the project root for full license text.
# https://github.com/neiltemperley/fair-sail-racing

from __future__ import annotations

import logging
import sys
from dataclasses import dataclass, field
from typing import Literal

import pandas as pd
from fair_sail_racing.schema import (ColumnSpec, Grp, Lvl, SemanticCol,
                                     resolve_column_spec, resolve_semantic_col)
from pandas.io.formats.style import Styler

from ..specs.html_tables import HtmlTableSpec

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
    Usage: pass this around to functions that build a styled dataframe.
    """
    df: pd.DataFrame
    table_spec: "HtmlTableSpec"
    # Reverse lookup: display Column label map to col_spec
    label_meta: dict[str | tuple[Grp, ...], ColumnSpec]
    # Data presentation as columns e.g. race data or rows e.g. series summary:
    axis: Literal["columns", "rows"]
    is_discard_brackets: bool = True
    df_td_classes: pd.DataFrame = field(init=False)
    # dict[column_label, fmt str]
    formatters: dict[tuple[str, str], str] = field(default_factory=dict)
    # list[tuple[column_label]
    hidden_labels: list[tuple[str, str]] = field(default_factory=list)

    _styler: Styler = field(init=False, repr=False)

    # FIXME: This may be redundant?
    # map_label_to_grp_display: dict[tuple[str, str],
    #                                tuple[Grp, str]] = field(init=False)

    def __post_init__(self):
        # self.map_label_to_grp_display = self._map_label_to_grp_display()
        self.df_td_classes = pd.DataFrame("",
                                          index=self.df.index,
                                          columns=self.df.columns)
        # This assignment creates a new styler SO ONLY DO IT ONCE!
        self._styler = self.df.style

    def get_race_group_names(self):
        """Get Group level names that match races, e.g. ['R1<br>CC1', ...]
        Uses the discard column name to distinguish a race column from others.
        :returns: race group names, discard column name
        """
        # Find the discard_col_name that can be used to identify race column groups.
        #  e.g. ('R1<br>CC1', discard_col_name)
        semantic_cols = [
            SemanticCol.DISCARD_RACE, SemanticCol.DISCARD_RACE_TEAM
        ]
        discard_col_name: str | None = None
        for semantic_col in semantic_cols:
            # All names:
            all_col_fields = self.df.columns.get_level_values(Lvl.FIELD)
            discard_col = resolve_semantic_col(
                semantic_col,
                fleet=self.table_spec.fleet,
            )
            discard_col_name, _, _ = resolve_column_spec(discard_col)
            if discard_col_name in all_col_fields:
                break
        else:  # executes if no break
            raise ValueError(
                f'Discard column names not found {semantic_cols!r}.\n Add one to the table specification!'
            )
        mask_discard_cols = self.df.columns.get_level_values(
            Lvl.FIELD) == discard_col_name
        race_group_names = self.df.columns[mask_discard_cols].get_level_values(
            Lvl.GROUP).unique().tolist()
        return race_group_names, discard_col_name

    def _map_label_to_grp_display_REDUNDANT(
            self) -> dict[tuple[str, str], tuple[Grp, str]]:
        """2026-10-15 11:37: REDUNDANT OR FIX FOR GENERIC TABLES.
        Map the display column name tuple back to
            a tuple key to map_grp_display_to_canonical.
            Key looks like (Grp, display_name)
            Part of mapping back to ColumnSpec for each column.
            :param df: 
            :returns: 

            """
        map: dict = {}
        for column in self.df.columns:
            (grp, display_name) = column
            # e.g. ['R1<br>CC1', ...]
            race_group_names, _ = self.get_race_group_names()
            if grp in race_group_names:
                grp = Grp.RACE
            map[column] = (grp, display_name)
        # from pprint import pformat
        # logger.debug(f'map \t= \n{pformat(map, width=140, sort_dicts=False)}') # yapf: disable
        return map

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
        df_display = df
        return cls(df_display,
                   table_spec,
                   label_meta,
                   axis,
                   is_discard_brackets=is_discard_brackets)

    # def safe_formatter(self, fmt):
    #     # ++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++
    #     def f(x):
    #         """If we try to format a string with
    #         a float ".f" or int we fail and return no change.
    #         :param x:
    #         :returns:
    #         """
    #         try:
    #             return fmt.format(x)
    #         except Exception:
    #             return x

    #     # ++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++
    #     return f

    def finalise(self):
        """Activate styler formatters and hiding.
        This is the final step in producing a valid styler.
        """
        if self.axis == "columns":
            for label, fmt in self.formatters.items():
                kwargs = {} if callable(fmt) else {"na_rep": ""}
                self.styler.format(fmt,
                                   subset=pd.IndexSlice[:, label],
                                   **kwargs,) # type: ignore
            # self.styler.format(self.formatters, na_rep="")  # type: ignore
        else:  # rows:
            idx = pd.IndexSlice
            # The first column in the row is the row heading so skip it for formatting:
            cols = self.styler.data.columns[1:]
            for label, fmt in self.formatters.items():
                # Callables handle NAs, otherwise NAs are empty cells.
                kwargs = {} if callable(fmt) else {"na_rep": ""}
                self.styler.format(fmt, subset=idx[label, cols], **kwargs) # type: ignore
                # na_rep="",
                #)

        # Apply classes:
        self.styler.set_td_classes(self.df_td_classes)

        if self.hidden_labels:
            self.styler.hide(subset=self.hidden_labels,
                             axis=1 if self.axis == "columns" else 0)
        # Hide the index column in rendered output
        if self.axis == "columns":
            self.styler.hide(axis="index")

        # It's probably best to set table styles in each template
        # instead of this alternative...
        # self.styler.set_table_styles(TABLE_STYLES)  # type: ignore
        return
