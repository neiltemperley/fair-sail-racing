"""Rules that apply CSS styles to a DataFrame Styler."""
from __future__ import annotations

import logging
import sys
from typing import Callable, Hashable
import numpy as np
import pandas as pd
from typing import Callable, Hashable, Optional
import pandas as pd

from ...columns.canonical import Col  # , ColumnKey, ColumnKind, canonical
from ...columns.html import HTML_COLUMN_SPECS, ColumnSpec, html_colspec
from ...columns.semantic import SemanticCol, canonical
from ..html_tables import match_labels
from .context import StylerContext

# ##############################################################
logger = logging.getLogger(__name__)
handler = logging.StreamHandler(sys.stdout)
formatter_str: str = '%(levelname)-8s:%(filename)-15s:%(lineno)4d: %(funcName)-12s: %(message)s'
formatter_str: str = '%(levelname)-8s:%(pathname)-15s:%(lineno)4d: %(funcName)-12s: %(message)s'
formatter = logging.Formatter(formatter_str)
handler.setFormatter(formatter)
logger.addHandler(handler)
logger.setLevel(logging.DEBUG)  # DEBUG, INFO, WARNING, ERROR

# ##############################################################

RowSelector = Callable[[StylerContext, Hashable, object], Optional[pd.Series]]

# def rank_style(rank) -> str:
#     """Return the CSS class to style 1st, 2nd, 3rd.
#     Works if there is an equal 1st or 2nd.
#     :param rank:
#     :returns: CSS class name

#     """
#     logger.debug(f'rank \t= {rank}')
#     if rank in [1]:
#         return "race-1st"
#     elif rank in [2]:
#         return "race-2nd"
#     elif rank in [3]:
#         return "race-3rd"
#     return ""


def select_rank(ctx: StylerContext, race: str, placing):
    """

    :param df: 
    :param race: 
    :returns: 

    """
    points_col_name = html_colspec(SemanticCol.COMPACT_RACE_POINTS,
                                   fleet=ctx.table_spec.fleet).display_name
    key = (race, points_col_name)
    if key not in ctx.df.columns:
        return None
    # return df[key].rank(ascending=False) <= 2
    mask = (
        ctx.df[key].astype(str)  #
        .replace(r"\(*([-0-9.]+).*", r"\1", regex=True)  #
        .astype(float) == placing)
    return mask


def select_discard(ctx: StylerContext, race: str, _criteria=None):
    """Select a column that has discard at its base level.

    :param ctx: context 
    :param race: 
    :returns: 

    """
    discard_col: str = html_colspec(SemanticCol.RACE_DISCARD,
                                    fleet=ctx.table_spec.fleet).display_name
    key = (race, discard_col)
    if key not in ctx.df.columns:
        return None
    return ctx.df[key]


def per_race_mask(ctx: StylerContext,
                  row_selector: RowSelector,
                  criteria=None) -> pd.DataFrame:
    """
    Build a per-cell boolean mask based on a per-race row selection rule.

    :param df: DataFrame with MultiIndex columns (GROUP, FIELD)
    :param row_selector: function (df, race) -> boolean Series indexed like df.index
    :return: Boolean DataFrame mask
    """
    df_mask = pd.DataFrame(False, index=ctx.df.index, columns=ctx.df.columns)

    all_groups = ctx.df.columns.get_level_values(Col.GROUP)

    for race in pd.unique(all_groups):
        row_mask_series = row_selector(ctx, race, criteria)  # pyright: ignore

        if row_mask_series is None:
            continue

        row_mask = row_mask_series.fillna(False).astype(bool).to_numpy()
        race_col_mask = (all_groups == race)
        race_mask_2d = row_mask[:, None] & race_col_mask[None, :]
        df_mask |= pd.DataFrame(race_mask_2d,
                                index=ctx.df.index,
                                columns=ctx.df.columns)
    return df_mask


# def per_race_mask_OLD(df: pd.DataFrame, discard_col: str) -> pd.DataFrame:
#     """
#     This masks all values from that discarded race per boat.
#     :param df: Rows are boat Col.IDs;  Columns: Multi-Index (Co.GROUP, FIELDs))
#     :param discard_col:
#     :returns:

#     """
#     df_mask = pd.DataFrame(False, index=df.index, columns=df.columns)
#     all_groups = df.columns.get_level_values(Col.GROUP)
#     for race in all_groups.unique():
#         discard_key = (race, discard_col)
#         if discard_key not in df.columns:
#             continue
#         row_mask = df[discard_key].fillna(False).astype(bool).to_numpy()
#         race_col_mask = (all_groups == race)
#         # build 2D mask for this race
#         race_mask_2d = row_mask[:, None] & race_col_mask[None, :]
#         # accumulate into main mask
#         df_mask |= pd.DataFrame(race_mask_2d,
#                                 index=df.index,
#                                 columns=df.columns)
#     return df_mask


def match_last_level_columns(df: pd.DataFrame, spec: ColumnSpec):
    """
    Return a boolean mask of columns matching spec.display_name.
    Works with single or MultiIndex columns; only looks at the last level.

    :param df: DataFrame with columns to match
    :param spec: ColumnSpec with a display_name attribute
    :returns: Boolean mask (pd.Index of bools) for matching columns
    """
    field_cols = df.columns.get_level_values(-1).astype(str)
    # Informative mask:
    mask = pd.Series(field_cols == spec.display_name, index=df.columns)
    # logger.debug(
    #     f"Columns matching {spec.display_name}: {mask.sum()} of {len(mask)}")
    # logger.debug(f'mask \t= \n{mask}')
    return mask


def match_rows(df: pd.DataFrame, spec: ColumnSpec):
    """
    Return a boolean mask of rows matching spec.display_name.
    Works with a single-level row index.

    :param df: DataFrame with rows to match
    :param spec: ColumnSpec with a display_name attribute
    :returns: Boolean mask (pd.Series of bools) for matching rows
    """
    row_labels = df.index.astype(str)  # always safe for single-level index
    # Informative mask:
    mask = pd.Series(row_labels == str(spec.display_name), index=df.index)
    # logger.debug(
    #     f"Rows matching {spec.display_name}: {mask.sum()} of {len(mask)}")
    # logger.debug(f'mask \t= \n{mask}')
    return mask


def apply_formatters(ctx: StylerContext) -> None:
    """Apply formatting to columns or rows that specify it.
    Also track columns or rows that should be hidden.
    :param ctx: context variables.
    :returns: N/A
    """
    all_cols: list[Col] = ((ctx.table_spec.competitor_cols or []) +
                           (ctx.table_spec.race_cols or []) +
                           (ctx.table_spec.series_cols or []))
    label_specs: list[ColumnSpec] = [
        HTML_COLUMN_SPECS[col] for col in all_cols
    ]
    # logger.debug(f'ctx.axis \t= {ctx.axis}')
    ctx.formatters = {}
    ctx.hidden_labels = []
    # Find which label_specs match DataFrame cols/rows headers/ctx.labels:
    for label_spec in label_specs:
        if ctx.axis == "columns":
            mask = match_last_level_columns(ctx.df, label_spec)
        else:
            mask = match_rows(ctx.df, label_spec)
            # mask = match_labels(ctx.labels, label_spec)
        # logger.debug(f'label_spec.display_name \t= {label_spec.display_name}')
        # logger.debug(f'mask.sum()              \t= {mask.sum()}')
        if not mask.any():
            continue
        if label_spec.css_class:
            if ctx.axis == "columns":
                ctx.df_td_classes.loc[:, mask] = (
                    ctx.df_td_classes.loc[:, mask].astype(str) +
                    f" {label_spec.css_class}")
            else:
                ctx.df_td_classes.loc[mask, :] = (
                    ctx.df_td_classes.loc[mask, :].astype(str) +
                    f" {label_spec.css_class}")

        if label_spec.fmt:
            # Apply a format to matching columns/rows:
            if ctx.axis == "columns":
                for col in ctx.df.columns[mask]:
                    ctx.formatters[col] = label_spec.fmt  # type: ignore
            else:
                for row in ctx.df.index[mask]:
                    ctx.formatters[row] = label_spec.fmt  # type: ignore

        if not label_spec.is_visible:
            if ctx.axis == "columns":
                ctx.hidden_labels.extend(ctx.df.columns[mask])
            else:
                ctx.hidden_labels.extend(ctx.df.index[mask])
    # with pd.option_context("display.max_rows", 10, "display.max_columns", None, "display.width", 0, "display.max_colwidth", None, "display.precision", 3, "display.expand_frame_repr", False): # yapf: disable
    #     logger.debug(f'ctx.df_td_classes \t= \n{ctx.df_td_classes}')
    return


def apply_discards(ctx: StylerContext) -> None:
    """Apply styling to values in a dicarded race.
    :param ctx: context variables.
    :returns: N/A
    """
    if ctx.axis == "columns":
        discard_label_specs: list[ColumnSpec] = [
            # HTML_COLUMN_SPECS[canonical(SemanticCol.RACE_POINTS,
            #                             fleet=table_spec.fleet)],
            # HTML_COLUMN_SPECS[canonical(SemanticCol.CORRECTED_RACE_POINTS,
            #                             fleet=table_spec.fleet)],
            HTML_COLUMN_SPECS[canonical(SemanticCol.COMPACT_RACE_POINTS,
                                        fleet=ctx.table_spec.fleet)],
            # HTML_COLUMN_SPECS[canonical(Col.ELAPSED_TIME)],
        ]
        # Mask of strings and object columns; these are safe to add discard brackets:
        df_str_cols = ctx.df.select_dtypes(include=["object", "string"])
        str_cols_mask = ctx.df.columns.isin(df_str_cols.columns)
        df_str_cols_mask = pd.DataFrame([str_cols_mask] * len(ctx.df),
                                        index=ctx.df.index, columns=ctx.df.columns)
        df_per_race_mask = per_race_mask(ctx, select_discard, None) # pyright: ignore
        for label_spec in discard_label_specs:
            # logger.debug(
            #     f"Looking for display_name = {label_spec.display_name}")
            # logger.debug(
            #     f"Available FIELD values = {set(df.columns.get_level_values(Col.FIELD))}"
            # )
            label_mask = match_last_level_columns(ctx.df, label_spec)
            df_label_mask = pd.DataFrame([label_mask] * len(ctx.df), index=ctx.df.index, columns=ctx.df.columns)
            df_final_mask = df_per_race_mask & df_label_mask
            df_td_classes = ctx.df_td_classes.fillna("")
            ctx.df_td_classes = df_td_classes.where(
                ~df_final_mask, df_td_classes + " discard")

            if ctx.is_discard_brackets:
                # Only on str columns; don't try and add brackets to timedelta for example:
                df_col_mask_str = df_final_mask & df_str_cols_mask
                ctx.df.where(
                     ~df_col_mask_str, "(" + ctx.df.astype(str) + ")", inplace=True)
        # with pd.option_context("display.max_rows", 10, "display.max_columns", None, "display.width", 0, "display.max_colwidth", None, "display.precision", 3, "display.expand_frame_repr", False): # yapf: disable
        #     logger.debug(f'ctx.df_td_classes \t= \n{ctx.df_td_classes}')
        #     logger.debug(f'ctx.df \t= \n{ctx.df}')
    return


def apply_discards_OLD(ctx: StylerContext) -> None:
    """Apply styling to discards.
    :param ctx: context variables.
    :returns: N/A
    """
    if ctx.axis == "columns":
        discard_label_specs: list[ColumnSpec] = [
            # HTML_COLUMN_SPECS[canonical(SemanticCol.RACE_POINTS,
            #                             fleet=table_spec.fleet)],
            # HTML_COLUMN_SPECS[canonical(SemanticCol.CORRECTED_RACE_POINTS,
            #                             fleet=table_spec.fleet)],
            HTML_COLUMN_SPECS[canonical(SemanticCol.COMPACT_RACE_POINTS,
                                        fleet=ctx.table_spec.fleet)],
            # HTML_COLUMN_SPECS[canonical(Col.ELAPSED_TIME)],
        ]

        discard_col: str = html_colspec(
            SemanticCol.RACE_DISCARD, fleet=ctx.table_spec.fleet).display_name

        # Mark discard columns:df
        # all_groups = ctx.df.columns.get_level_values(Col.GROUP)
        # Mask of strings and object columns; these are safe to add discard brackets:
        df_str_cols = ctx.df.select_dtypes(include=["object", "string"])
        str_cols_mask = ctx.df.columns.isin(df_str_cols.columns)

        for label_spec in discard_label_specs:
            # logger.debug(
            #     f"Looking for display_name = {label_spec.display_name}")
            # logger.debug(
            #     f"Available FIELD values = {set(df.columns.get_level_values(Col.FIELD))}"
            # )
            labels_mask = match_last_level_columns(ctx.df, label_spec)
            # labels_mask = match_labels(ctx.labels, label_spec)
            all_groups = ctx.df.columns.get_level_values(Col.GROUP)
            for race in all_groups.unique():
                discard_key = (race, discard_col)
                if discard_key not in ctx.df.columns:
                    continue
                row_mask = (ctx.df[discard_key] == True)
                if row_mask.sum() > 0:
                    logger.debug(f'row_mask \t= \n{row_mask}')
                    zrow_mask = pd.Series(ctx.df[discard_key] == True, index=ctx.df.index)
                    logger.debug(f'zrow_mask \t= \n{zrow_mask}')
                    logger.warning('FIXME: Remove PDB!')
                    import pdb; pdb.set_trace()  #### FIXME PDB #### yapf: disable

                race_col_mask = (all_groups == race)
                col_mask = race_col_mask & labels_mask
                ctx.df_td_classes.loc[row_mask, col_mask] += " discard"
                # Maybe add real brackets (better for cut-and-paste of final HTML table):
                if ctx.is_discard_brackets:
                    # Only on str columns; don't try and add brackets to timedelta for example:
                    col_mask_str = col_mask & str_cols_mask
                    ctx.df.loc[row_mask, col_mask_str] = "(" + ctx.df.loc[
                        row_mask, col_mask_str].astype(str) + ")"
    return



def apply_race_positions(ctx: StylerContext) -> None:
    """Apply styling to race positions.
    :param ctx: context variables.
    :returns: N/A

    """
    if ctx.axis == "columns":
        # Style the top few boats:
        # points_col_name = html_colspec(SemanticCol.COMPACT_RACE_POINTS,
        #                                fleet=ctx.table_spec.fleet).display_name
        # points_colspec = html_colspec(SemanticCol.COMPACT_RACE_POINTS,
        #                               fleet=ctx.table_spec.fleet)
        # # points_mask = match_labels(ctx.labels, points_colspec)
        # points_mask = match_last_level_columns(ctx.df, points_colspec)
        # logger.debug(f'points_mask \t= \n{points_mask}')
        # points_mask = (ctx.df.columns.get_level_values(
        #     Col.GROUP).str.match(RACE_PATTERN) &
        #                (ctx.df.columns.get_level_values(Col.FIELD)
        #                 == points_col_name))

        # Kill bracket and any HTML on a condensed score e.g. "(1.05<br>DNS)""
        # df_points_numeric = (ctx.df.loc[:, points_mask].astype(str).replace(
        #     r"\(*([-0-9.]+).*", r"\1", regex=True).astype(float))
        # --------------------------------------------------------------

        placing_css_classes: list[str] = ["race-1st", "race-2nd", "race-3rd"]
        for i, place in enumerate(placing_css_classes):
            df_per_race_mask = per_race_mask(ctx, select_rank, criteria=i+1) # pyright: ignore
            ctx.df_td_classes = ctx.df_td_classes.where(
                ~df_per_race_mask, ctx.df_td_classes + " " + place)

        # # logger.debug(
        # #     f'df.loc[:, points_mask] \t= \n{ctx.df.loc[:, points_mask]}')
        # # logger.debug(f'points_numeric \t= \n{df_points_numeric}')
        # logger.warning('FIXME: Alter to work on rank instead!')
        # if not df_points_numeric.empty:
        #     ctx.df_td_classes.loc[:, points_mask] += np.select([
        #         df_points_numeric.eq(1),
        #         df_points_numeric.eq(2),
        #         df_points_numeric.eq(3),
        #     ], [
        #         " race-1st",
        #         " race-2nd",
        #         " race-3rd",
        #     ],
        #                                                        default="")

        # with pd.option_context("display.max_rows", None, "display.max_columns", None, "display.width", 0, "display.max_colwidth", None, "display.precision", 3, "display.expand_frame_repr", False): # yapf: disable
        #     logger.debug(
        #         f'df_td_classes.loc[:, points_mask] \t= \n{df_td_classes.loc[:, points_mask]}'
        #     )
        return

def apply_race_positions_OLD(ctx: StylerContext) -> None:
    """Apply styling to race positions.
    :param ctx: context variables.
    :returns: N/A

    """
    if ctx.axis == "columns":
        # Style the top few boats:
        points_col_name = html_colspec(SemanticCol.COMPACT_RACE_POINTS,
                                       fleet=ctx.table_spec.fleet).display_name
        points_colspec = html_colspec(SemanticCol.COMPACT_RACE_POINTS,
                                      fleet=ctx.table_spec.fleet)
        # points_mask = match_labels(ctx.labels, points_colspec)
        points_mask = match_last_level_columns(ctx.df, points_colspec)
        # logger.debug(f'points_mask \t= \n{points_mask}')
        # points_mask = (ctx.df.columns.get_level_values(
        #     Col.GROUP).str.match(RACE_PATTERN) &
        #                (ctx.df.columns.get_level_values(Col.FIELD)
        #                 == points_col_name))

        # Kill bracket and any HTML on a condensed score e.g. "(1.05<br>DNS)""
        df_points_numeric = (ctx.df.loc[:, points_mask].astype(str).replace(
            r"\(*([-0-9.]+).*", r"\1", regex=True).astype(float))

        # logger.debug(
        #     f'df.loc[:, points_mask] \t= \n{ctx.df.loc[:, points_mask]}')
        # logger.debug(f'points_numeric \t= \n{df_points_numeric}')
        logger.warning('FIXME: Alter to work on rank instead!')
        if not df_points_numeric.empty:
            ctx.df_td_classes.loc[:, points_mask] += np.select([
                df_points_numeric.eq(1),
                df_points_numeric.eq(2),
                df_points_numeric.eq(3),
            ], [
                " race-1st",
                " race-2nd",
                " race-3rd",
            ],
                                                               default="")

        # with pd.option_context("display.max_rows", None, "display.max_columns", None, "display.width", 0, "display.max_colwidth", None, "display.precision", 3, "display.expand_frame_repr", False): # yapf: disable
        #     logger.debug(
        #         f'df_td_classes.loc[:, points_mask] \t= \n{df_td_classes.loc[:, points_mask]}'
        #     )
        return
