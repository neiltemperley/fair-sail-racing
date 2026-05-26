"""Rules that apply CSS styles to a DataFrame Styler."""
from __future__ import annotations

import logging
import re
import sys
from typing import Callable, Hashable, Optional

import pandas as pd
from fair_sail_racing.schema import (COLUMN_SPECS, Col, ColumnSpec, Grp, Lvl,
                                     SemanticCol, canonical,
                                     resolve_column_spec, resolve_semantic_col)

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
#RACE_AND_SERIES_PATTERN = r"^(?:(?:R|Race)\s*\d+|Series)"
RACE_AND_SERIES_PATTERN = r"^(?:(?:R|Race)\s*\d+)"
RACE_AND_SERIES_PATTERN = r"^(?:(?:R|Race)\s*\d+).*"


def select_rank(ctx: StylerContext, race: str, placing):
    """
    Mask rank data matching placing.
    :param ctx: 
    :param race: 
    :returns: 

    """

    rank_col = resolve_semantic_col(SemanticCol.RANK_RACE,
                                    fleet=ctx.table_spec.fleet)
    rank_col_name, _, _ = resolve_column_spec(rank_col)

    # rank_col_name = resolve_semantic_column_spec(
    #     SemanticCol.RANK_RACE, fleet=ctx.table_spec.fleet).display_name

    # points_col_name = html_colspec(SemanticCol.COMPACT_RACE_POINTS,
    #                                fleet=ctx.table_spec.fleet).display_name
    # key = (race, points_col_name)
    # if key not in ctx.df.columns:
    #     return None
    # # return df[key].rank(ascending=False) <= 2
    # mask = (
    #     ctx.df[key].astype(str)  #
    #     .replace(r"\(*([-0-9.]+).*", r"\1", regex=True)  #
    #     .astype(float) == placing)

    key = (race, rank_col_name)
    # logger.debug(f'key  \t= {key}')
    # logger.debug(f'race \t= {race}')
    # logger.debug(f'ctx.df.columns \t= \n{ctx.df.columns}')
    col = ctx.df.get(key)
    if col is None:
        return pd.Series(False, index=ctx.df.index)
    # safely converts to numbers, NA → NaN
    numeric = pd.to_numeric(col, errors="coerce")
    mask = (numeric == placing)  # NaN compared to anything is False
    return mask


def fn_select_discard(ctx: StylerContext, race: str, _criteria=None):
    """Select a column that has discard at its base level.

    :param ctx: context 
    :param race: 
    :returns: 

    """
    discard_col = resolve_semantic_col(SemanticCol.DISCARD_RACE,
                                       fleet=ctx.table_spec.fleet)
    discard_col_name, _, _ = resolve_column_spec(discard_col)
    key = (race, discard_col_name)
    if key not in ctx.df.columns:
        return None
    return ctx.df[key]


def per_race_mask(ctx: StylerContext,
                  row_selector: RowSelector,
                  criteria=None) -> pd.DataFrame:
    """
    Build a per-cell boolean mask based on a per-race row selection rule.
    For each boat in a race, its mask values for that race match its Col.DISCARD.

    Used to select cells to give discard styling.

    :param ctx: shared StylerContext data, including DataFrame with MultiIndex columns (GROUP, FIELD)
    :param row_selector: function (df, race) -> boolean Series indexed like df.index
    :return: Boolean DataFrame mask
    """
    df_mask = pd.DataFrame(False, index=ctx.df.index, columns=ctx.df.columns)

    # --------------------------------------------------------------
    # Get the group names for races:
    # Assume each has a discard col:
    discard_col = resolve_semantic_col(SemanticCol.DISCARD_RACE,
                                       fleet=ctx.table_spec.fleet)
    discard_col_display_name, discard_col_spec, _ = resolve_column_spec(
        discard_col)

    race_groups: list[str] = []
    for label, spec in ctx.label_meta.items():
        if (spec.group, spec.display_name) == (
                discard_col_spec.group,  # type: ignore 
                discard_col_display_name):
            race_groups.append(label[0])

    # logger.debug(f'race_groups \t= \n{race_groups}') # yapf: disable
    # --------------------------------------------------------------

    all_groups = ctx.df.columns.get_level_values(Lvl.GROUP)
    # pattern = re.compile(RACE_AND_SERIES_PATTERN)
    for group in pd.unique(all_groups):

        # if isinstance(group, str) and pattern.fullmatch(group):
        if group in race_groups:
            mask_series_row = row_selector(ctx, group, # type: ignore 
                                           criteria)  # pyright: ignore
        else:
            mask_series_row = pd.Series(False, index=ctx.df.index, dtype=bool)

        if mask_series_row is None:
            continue

        mask_row = mask_series_row.fillna(False).astype(bool).to_numpy()
        mask_race_col = (all_groups == group)
        mask_race_2d = mask_row[:, None] & mask_race_col[None, :]
        df_mask |= pd.DataFrame(mask_race_2d,
                                index=ctx.df.index,
                                columns=ctx.df.columns)

    # with pd.option_context("display.max_rows", 10, "display.max_columns", None, "display.width", 0, "display.max_colwidth", None, "display.precision", 3, "display.expand_frame_repr", False): # yapf: disable
    #     logger.debug(f'df_mask \t= \n{df_mask}') # yapf: disable
    return df_mask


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


# def match_rows(df: pd.DataFrame, spec: ColumnSpec):
#     """
#     Return a boolean mask of rows matching spec.display_name.
#     Works with a single-level row index.

#     :param df: DataFrame with rows to match
#     :param spec: ColumnSpec with a display_name attribute
#     :returns: Boolean mask (pd.Series of bools) for matching rows
#     """
#     row_labels = df.index.astype(str)  # always safe for single-level index
#     # Informative mask:
#     mask = pd.Series(row_labels == str(spec.display_name), index=df.index)
#     # logger.debug(
#     #     f"Rows matching {spec.display_name}: {mask.sum()} of {len(mask)}")
#     # logger.debug(f'mask \t= \n{mask}')
#     return mask


def apply_single_level_row_formatters(ctx: StylerContext) -> None:
    """Apply formatting to columns or rows that specify it.
    Also track columns or rows that should be hidden.
    WARNING: A column can disappear if its lowest level group name matches
    a Race column, e.g. "Rank"
    :param ctx: context variables.
    :returns: N/A
    """
    ctx.formatters = {}
    ctx.hidden_labels = []

    for row in ctx.df.index:
        col_spec = ctx.label_meta.get(row)
        if not col_spec:
            continue
        if col_spec.fmt:
            ctx.formatters[row] = col_spec.fmt # type: ignore
        if getattr(col_spec, "css_class", None):
            ctx.df_td_classes.loc[row, :] = col_spec.css_class
        if not col_spec.is_visible:
            ctx.hidden_labels.extend(row)

    # with pd.option_context("display.max_rows", 10, "display.max_columns", None, "display.width", 0, "display.max_colwidth", None, "display.precision", 3, "display.expand_frame_repr", False): # yapf: disable
    #     logger.debug(f'ctx.df_td_classes \t= \n{ctx.df_td_classes}')
    # logger.debug(f'ctx.hidden_labels \t= \n{ctx.hidden_labels}')
    return


# def apply_single_level_formatters(ctx: StylerContext,
#                                   groups: list[Grp] = [Grp.FLEET]) -> None:
#     """Apply formatting to columns or rows that specify it.
#     Also track columns or rows that should be hidden.
#     WARNING: A column can disappear if its lowest level group name matches
#     a Race column, e.g. "Rank"
#     :param ctx: context variables.
#     :returns: N/A
#     """
#     all_cols: list[Col] = ((ctx.table_spec.series_cols_lhs or []) +  #
#                            (ctx.table_spec.competitor_cols or []) +
#                            (ctx.table_spec.race_cols or []) +
#                            (ctx.table_spec.series_cols_rhs or []))

#     label_specs: list[ColumnSpec] = [COLUMN_SPECS[col] for col in all_cols]
#     # group_cols = ctx.df.columns.get_level_values(Lvl.GROUP.value).astype(str)
#     field_cols = ctx.df.columns.get_level_values(-1).astype(str)
#     # logger.debug(f'group_cols \t= \n{group_cols}') # yapf: disable
#     # logger.debug(f'field_cols \t= \n{field_cols}') # yapf: disable

#     # Only consider label_specs from these groups:
#     # This distinguishes matching label_spec.display_names
#     # masks = {}
#     # masks[Grp.RACE] = (group_cols.str.match(r"R\d.*"))
#     # masks[Grp.SERIES] = (group_cols == Grp.SERIES.value)
#     # masks[Grp.COMPETITOR] = (group_cols == Grp.COMPETITOR.value)

#     ctx.formatters = {}
#     ctx.hidden_labels = []
#     # Find which label_specs match DataFrame cols/rows headers/ctx.labels:
#     for group in groups:
#         # mask_group = masks[group]
#         for label_spec in label_specs:
#             if label_spec.group != group:
#                 continue
#             if ctx.axis == "columns":
#                 mask = (field_cols == label_spec.display_name)
#             else:  # row axis:
#                 logger.warning('FIXME: This needs testing.')
#                 row_labels = ctx.df.index.astype(
#                     str)  # always safe for single-level index
#                 mask = (row_labels == label_spec.display_name)
#             # logger.debug(f'mask \t= \n{mask}') # yapf: disable
#             # logger.debug(f'ctx.df.loc[:, mask] \t= \n{ctx.df.loc[:, mask]}') # yapf: disable
#             if not mask.any():
#                 continue
#             if label_spec.css_class:
#                 if ctx.axis == "columns":
#                     ctx.df_td_classes.loc[:, mask] = (
#                         ctx.df_td_classes.loc[:, mask].astype(str) +
#                         f" {label_spec.css_class}")
#                 else:
#                     ctx.df_td_classes.loc[mask, :] = (
#                         ctx.df_td_classes.loc[mask, :].astype(str) +
#                         f" {label_spec.css_class}")

#             if label_spec.fmt:
#                 # logger.debug(f'df.dtypes \t= \n{ctx.df.dtypes}') # yapf: disable
#                 # logger.debug(f'df.head() \t= \n{ctx.df.head()}') # yapf: disable
#                 # Apply a format to matching columns/rows:
#                 if ctx.axis == "columns":
#                     # logger.debug(f'group                   \t= {group}') # yapf: disable
#                     # logger.debug(f'label_spec.group.value  \t= {label_spec.group.value}') # yapf: disable
#                     # logger.debug(f'label_spec.display_name \t= {label_spec.display_name}') # yapf: disable
#                     # logger.debug(f'label_spec.fmt          \t= {label_spec.fmt}') # yapf: disable
#                     # logger.debug(f'ctx.df.loc[:, mask]     \t= \n{ctx.df.loc[:, mask]}') # yapf: disable
#                     # num_cols = ctx.df.select_dtypes(include="number").columns
#                     for col in ctx.df.columns[mask]:
#                         ctx.formatters[col] = label_spec.fmt  # type: ignore
#                 else:
#                     # This sets a formatter for the whole row matching mask:
#                     for row in ctx.df.index[mask]:
#                         ctx.formatters[row] = label_spec.fmt  # type: ignore

#             # logger.warning('FIXME: Remove PDB!')
#             # import pdb; pdb.set_trace()  #### FIXME PDB #### yapf: disable

#             if not label_spec.is_visible:
#                 if ctx.axis == "columns":
#                     #if label_spec.group.value != Grp.SERIES.value:
#                     # logger.debug(f'group                   \t= {group}') # yapf: disable
#                     # logger.debug(f'label_spec.group.value  \t= {label_spec.group.value}') # yapf: disable
#                     # logger.debug(f'label_spec.display_name \t= {label_spec.display_name}') # yapf: disable
#                     # logger.debug(f'ctx.df.loc[:, mask] \t= \n{ctx.df.loc[:, mask]}') # yapf: disable
#                     ctx.hidden_labels.extend(ctx.df.columns[mask])
#                 else:
#                     ctx.hidden_labels.extend(ctx.df.index[mask])

#     # with pd.option_context("display.max_rows", 10, "display.max_columns", None, "display.width", 0, "display.max_colwidth", None, "display.precision", 3, "display.expand_frame_repr", False): # yapf: disable
#     #     logger.debug(f'ctx.df_td_classes \t= \n{ctx.df_td_classes}')
#     # logger.debug(f'ctx.hidden_labels \t= \n{ctx.hidden_labels}')
#     return

def apply_competitor_metric_formatters(ctx: StylerContext) -> None:
    """Apply formatting to columns that specify it.
    Also track columns or rows that should be hidden.
    :param ctx: context variables.
    :returns: N/A
    """
    ctx.formatters = {}
    ctx.hidden_labels = []

    for col in ctx.df.columns:
        col_spec = ctx.label_meta.get(col)
        if not col_spec:
            continue
        if col_spec.fmt:
            ctx.formatters[col] = col_spec.fmt # type: ignore
        if getattr(col_spec, "css_class", None):
            ctx.df_td_classes[col] = col_spec.css_class
        if not col_spec.is_visible:
            ctx.hidden_labels.extend(col)

def apply_column_formatters(ctx: StylerContext) -> None:
    """Apply formatting to columns that specify it.
    Also track columns or rows that should be hidden.
    :param ctx: context variables.
    :returns: N/A
    """
    ctx.formatters = {}
    ctx.hidden_labels = []

    # logger.debug(f'ctx.df.columns \t= \n{ctx.df.columns}') # yapf: disable
    # logger.debug(f'ctx.label_meta \t= \n{pformat(ctx.label_meta, width=140, sort_dicts=False)}') # yapf: disable
    for col in ctx.df.columns:
        col_spec = ctx.label_meta.get(col)
        if not col_spec:
            continue
        if col_spec.fmt:
            ctx.formatters[col] = col_spec.fmt # type: ignore
        if getattr(col_spec, "css_class", None):
            ctx.df_td_classes[col] = col_spec.css_class
        if not col_spec.is_visible:
            ctx.hidden_labels.append(col)


    # for col in ctx.df.columns:
    #     spec = ctx.column_meta.get(col)
    #     #logger.debug(f'col  \t= \n{col}') # yapf: disable
    #     #logger.debug(f'{spec} \t= \n{spec}') # yapf: disable
    #     fmt = getattr(spec, "fmt", None)
    #     if fmt:
    #         ctx.formatters[col] = fmt
    #     if spec:
    #         col_spec = spec.get("column_spec")
    #         css_class = getattr(col_spec, "css_class", None)
    #         if css_class:
    #             logger.debug(f'css_class \t= {css_class}') # yapf: disable
    #             ctx.df_td_classes[col] = css_class

    # # Find which label_specs match DataFrame cols/rows headers/ctx.labels:
    # for group in groups:
    #     mask_group = masks[group]
    #     for label_spec in label_specs:
    #         if label_spec.group != group:
    #             continue
    #         if ctx.axis == "columns":
    #             mask = mask_group & (field_cols == label_spec.display_name)
    #         else:  # row axis:
    #             logger.warning('FIXME: This needs testing.')
    #             row_labels = ctx.df.index.astype(
    #                 str)  # always safe for single-level index
    #             mask = mask_group & (row_labels == label_spec.display_name)
    #         # logger.debug(f'mask \t= \n{mask}') # yapf: disable
    #         # logger.debug(f'ctx.df.loc[:, mask] \t= \n{ctx.df.loc[:, mask]}') # yapf: disable
    #         if not mask.any():
    #             continue
    #         if label_spec.css_class:
    #             if ctx.axis == "columns":
    #                 ctx.df_td_classes.loc[:, mask] = (
    #                     ctx.df_td_classes.loc[:, mask].astype(str) +
    #                     f" {label_spec.css_class}")
    #             else:
    #                 ctx.df_td_classes.loc[mask, :] = (
    #                     ctx.df_td_classes.loc[mask, :].astype(str) +
    #                     f" {label_spec.css_class}")

    #         if label_spec.fmt:
    #             # Apply a format to matching columns/rows:
    #             if ctx.axis == "columns":
    #                 # logger.debug(f'group                   \t= {group}') # yapf: disable
    #                 # logger.debug(f'label_spec.group.value  \t= {label_spec.group.value}') # yapf: disable
    #                 # logger.debug(f'label_spec.display_name \t= {label_spec.display_name}') # yapf: disable
    #                 # logger.debug(f'label_spec.fmt          \t= {label_spec.fmt}') # yapf: disable
    #                 # logger.debug(f'ctx.df.loc[:, mask]     \t= \n{ctx.df.loc[:, mask]}') # yapf: disable
    #                 for col in ctx.df.columns[mask]:
    #                     ctx.formatters[col] = label_spec.fmt  # type: ignore
    #             else:
    #                 for row in ctx.df.index[mask]:
    #                     ctx.formatters[row] = label_spec.fmt  # type: ignore

    #         if not label_spec.is_visible:
    #             if ctx.axis == "columns":
    #                 #if label_spec.group.value != Grp.SERIES.value:
    #                 # logger.debug(f'group                   \t= {group}') # yapf: disable
    #                 # logger.debug(f'label_spec.group.value  \t= {label_spec.group.value}') # yapf: disable
    #                 # logger.debug(f'label_spec.display_name \t= {label_spec.display_name}') # yapf: disable
    #                 # logger.debug(f'ctx.df.loc[:, mask] \t= \n{ctx.df.loc[:, mask]}') # yapf: disable
    #                 ctx.hidden_labels.extend(ctx.df.columns[mask])
    #             else:
    #                 ctx.hidden_labels.extend(ctx.df.index[mask])

    # with pd.option_context("display.max_rows", 10, "display.max_columns", None, "display.width", 0, "display.max_colwidth", None, "display.precision", 3, "display.expand_frame_repr", False): # yapf: disable
    #     logger.debug(f'ctx.df_td_classes \t= \n{ctx.df_td_classes}')
    # logger.debug(f'ctx.hidden_labels \t= \n{ctx.hidden_labels}')
    return



# def apply_race_result_formatters_OLD(ctx: StylerContext) -> None:
#     """Apply formatting to columns or rows that specify it.
#     Also track columns or rows that should be hidden.
#     WARNING: A column can disappear if its lowest level group name matches
#     a Race column, e.g. "Rank"
#     :param ctx: context variables.
#     :returns: N/A
#     """
#     all_cols: list[Col] = ((ctx.table_spec.series_cols_lhs or []) +  #
#                            (ctx.table_spec.competitor_cols or []) +
#                            (ctx.table_spec.race_cols or []) +
#                            (ctx.table_spec.series_cols_rhs or []))

#     label_specs: list[ColumnSpec] = [COLUMN_SPECS[col] for col in all_cols]
#     group_cols = ctx.df.columns.get_level_values(Lvl.GROUP.value).astype(str)
#     field_cols = ctx.df.columns.get_level_values(-1).astype(str)
#     # logger.debug(f'group_cols \t= \n{group_cols}') # yapf: disable
#     # logger.debug(f'field_cols \t= \n{field_cols}') # yapf: disable

#     # These are canonical group names and keys to masks:
#     groups = [Grp.SERIES, Grp.COMPETITOR, Grp.RACE]
#     masks = {}
#     masks[Grp.RACE] = (group_cols.str.match(r"R\d.*"))
#     masks[Grp.SERIES] = (group_cols == Grp.SERIES.value)
#     masks[Grp.COMPETITOR] = (group_cols == Grp.COMPETITOR.value)

#     ctx.formatters = {}
#     ctx.hidden_labels = []
#     # Find which label_specs match DataFrame cols/rows headers/ctx.labels:
#     for group in groups:
#         mask_group = masks[group]
#         for label_spec in label_specs:
#             if label_spec.group != group:
#                 continue
#             if ctx.axis == "columns":
#                 mask = mask_group & (field_cols == label_spec.display_name)
#             else:  # row axis:
#                 logger.warning('FIXME: This needs testing.')
#                 row_labels = ctx.df.index.astype(
#                     str)  # always safe for single-level index
#                 mask = mask_group & (row_labels == label_spec.display_name)
#             # logger.debug(f'mask \t= \n{mask}') # yapf: disable
#             # logger.debug(f'ctx.df.loc[:, mask] \t= \n{ctx.df.loc[:, mask]}') # yapf: disable
#             if not mask.any():
#                 continue
#             if label_spec.css_class:
#                 if ctx.axis == "columns":
#                     ctx.df_td_classes.loc[:, mask] = (
#                         ctx.df_td_classes.loc[:, mask].astype(str) +
#                         f" {label_spec.css_class}")
#                 else:
#                     ctx.df_td_classes.loc[mask, :] = (
#                         ctx.df_td_classes.loc[mask, :].astype(str) +
#                         f" {label_spec.css_class}")

#             if label_spec.fmt:
#                 # Apply a format to matching columns/rows:
#                 if ctx.axis == "columns":
#                     # logger.debug(f'group                   \t= {group}') # yapf: disable
#                     # logger.debug(f'label_spec.group.value  \t= {label_spec.group.value}') # yapf: disable
#                     # logger.debug(f'label_spec.display_name \t= {label_spec.display_name}') # yapf: disable
#                     # logger.debug(f'label_spec.fmt          \t= {label_spec.fmt}') # yapf: disable
#                     # logger.debug(f'ctx.df.loc[:, mask]     \t= \n{ctx.df.loc[:, mask]}') # yapf: disable
#                     for col in ctx.df.columns[mask]:
#                         ctx.formatters[col] = label_spec.fmt  # type: ignore
#                 else:
#                     for row in ctx.df.index[mask]:
#                         ctx.formatters[row] = label_spec.fmt  # type: ignore

#             if not label_spec.is_visible:
#                 if ctx.axis == "columns":
#                     #if label_spec.group.value != Grp.SERIES.value:
#                     # logger.debug(f'group                   \t= {group}') # yapf: disable
#                     # logger.debug(f'label_spec.group.value  \t= {label_spec.group.value}') # yapf: disable
#                     # logger.debug(f'label_spec.display_name \t= {label_spec.display_name}') # yapf: disable
#                     # logger.debug(f'ctx.df.loc[:, mask] \t= \n{ctx.df.loc[:, mask]}') # yapf: disable
#                     ctx.hidden_labels.extend(ctx.df.columns[mask])
#                 else:
#                     ctx.hidden_labels.extend(ctx.df.index[mask])

#     # with pd.option_context("display.max_rows", 10, "display.max_columns", None, "display.width", 0, "display.max_colwidth", None, "display.precision", 3, "display.expand_frame_repr", False): # yapf: disable
#     #     logger.debug(f'ctx.df_td_classes \t= \n{ctx.df_td_classes}')
#     # logger.debug(f'ctx.hidden_labels \t= \n{ctx.hidden_labels}')
#     return


def apply_discards(ctx: StylerContext) -> None:
    """Apply styling to values in a dicarded race.
    :param ctx: context variables.
    :returns: N/A
    """
    if ctx.axis == "columns":
        # If present these columns get discard styling:
        # discard_label_specs: list[ColumnSpec] = [
        #     # HTML_COLUMN_SPECS[canonical(SemanticCol.RACE_POINTS,
        #     #                             fleet=table_spec.fleet)],
        #     # HTML_COLUMN_SPECS[canonical(SemanticCol.CORRECTED_RACE_POINTS,
        #     #                             fleet=table_spec.fleet)],
        #     COLUMN_SPECS[canonical(SemanticCol.POINTS_RACE_COMPACT,
        #                            fleet=ctx.table_spec.fleet)],
        #     # COLUMN_SPECS[canonical(Col.ELAPSED_TIME)],
        # ]
        cols: list = [
            # DONT INLCUDE THESE!!!!! 2026-05-25 20:15
            # THEY CAUSE TYPE PROBLEMS...
            # canonical(SemanticCol.POINTS_RACE, fleet=ctx.table_spec.fleet),
            # canonical(SemanticCol.POINTS_RACE_ADJUSTED, fleet=ctx.table_spec.fleet),
            # canonical(Col.TIME_ELAPSED),

            canonical(SemanticCol.POINTS_RACE_COMPACT, fleet=ctx.table_spec.fleet),
        ]

        # --------------------------------------------------------------
        # Discard mask for all columns in each race.
        df_mask_cols_discard_candidates_per_race = (
            per_race_mask(ctx, fn_select_discard, # type: ignore 
                          None))

        # --------------------------------------------------------------
        # Unique list of column tuple names from discard styling:
        discard_label_cols = set()
        for col in cols:
            display_name, col_spec, _ = resolve_column_spec(col)
            discard_label_cols.add((col_spec.group, display_name)) # type: ignore

        # Note: We know column tuple names in ctx.label_meta match DataFrame ctx.df.columns
        cols_to_mask = [
            label
            for label, spec in ctx.label_meta.items()
            if (spec.group, spec.display_name) in discard_label_cols
        ]

        # --------------------------------------------------------------
        df_mask_final = (
            df_mask_cols_discard_candidates_per_race &
            ctx.df.columns.isin(cols_to_mask)[None, :]
        )


        ctx.df_td_classes = ctx.df_td_classes.fillna("")
        masked_classes = ctx.df_td_classes.where(df_mask_final)
        ctx.df_td_classes[df_mask_final] = (masked_classes[df_mask_final].astype(str) + " discard")
        if ctx.is_discard_brackets:
            df_masked = ctx.df.where(df_mask_final)
            ctx.df[df_mask_final] = ("(" + df_masked[df_mask_final].astype(str) + ")")
        # --------------------------------------------------------------

        #             ctx.df_td_classes = df_td_classes.where(~df_mask_final,
        #                                                     df_td_classes + " discard")

        #             if ctx.is_discard_brackets:
        #                 # Only on str columns; don't try and add brackets to timedelta for example:
        #                 df_mask_col_str = df_mask_final & df_mask_str_cols
        #                 ctx.df.where(~df_mask_col_str,
        #                              "(" + ctx.df.astype(str) + ")",
        #                              inplace=True)

        # with pd.option_context("display.max_rows", 10, "display.max_columns", None, "display.width", 0, "display.max_colwidth", None, "display.precision", 3, "display.expand_frame_repr", False): # yapf: disable
        #     logger.debug(f'ctx.df_td_classes \t= \n{ctx.df_td_classes}')
        #     logger.debug(f'ctx.df \t= \n{ctx.df}')
    return


def apply_race_positions(ctx: StylerContext) -> None:
    """Apply styling to race positions.
    :param ctx: context variables.
    :returns: N/A

    """
    if ctx.axis == "columns":
        placing_css_classes: list[str] = ["race-1st", "race-2nd", "race-3rd"]
        for i, place in enumerate(placing_css_classes):
            df_mask_per_race = per_race_mask(ctx, select_rank, criteria=i+1) # pyright: ignore
            ctx.df_td_classes = ctx.df_td_classes.where(
                ~df_mask_per_race, ctx.df_td_classes + " " + place)
        # with pd.option_context("display.max_rows", None, "display.max_columns", None, "display.width", 0, "display.max_colwidth", None, "display.precision", 3, "display.expand_frame_repr", False): # yapf: disable
        #     logger.debug(
        #         f'df_td_classes.loc[:, points_mask] \t= \n{df_td_classes.loc[:, points_mask]}'
        #     )
        return
