"""Rules that apply CSS styles to a DataFrame Styler."""
from __future__ import annotations

import logging
import sys
from typing import Callable, Hashable, Optional

import numpy as np
import pandas as pd
from fair_sail_racing.schema import (ColumnSpec, Lvl, SemanticCol, canonical,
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


def select_rank_OLD(ctx: StylerContext, race_col_group: str,
                    placing) -> pd.Series:
    """
    Mask rank data matching placing.
    :param ctx: 
    :param race: race group display name, e.g. 'R1<br>1/2'
    :returns: 

    """

    rank_col = resolve_semantic_col(SemanticCol.RANK_RACE,
                                    fleet=ctx.table_spec.fleet)
    rank_col_name, _, _ = resolve_column_spec(rank_col)

    key = (race_col_group, rank_col_name)
    # logger.debug(f'key  \t= {key}')
    # logger.debug(f'race \t= {race}')
    # logger.debug(f'ctx.df.columns \t= \n{ctx.df.columns}')
    s_col = ctx.df.get(key)
    if s_col is None:
        return pd.Series(False, index=ctx.df.index)
    # safely converts to numbers, NA → NaN
    numeric = pd.to_numeric(s_col, errors="coerce")
    mask = (numeric == placing)  # NaN compared to anything is False
    return mask


def select_rank(ctx: StylerContext, key: tuple[str, str],
                placing) -> pd.Series:
    """
    Mask rank data matching placing.
    :param ctx: 
    :param race: race group display name, e.g. 'R1<br>1/2'
    :returns: 

    """

    # rank_col = resolve_semantic_col(SemanticCol.RANK_RACE,
    #                                 fleet=ctx.table_spec.fleet)
    # rank_col_name, _, _ = resolve_column_spec(rank_col)

    # key = (race_col_group, rank_col_name)
    # logger.debug(f'key  \t= {key}')
    # logger.debug(f'race \t= {race}')
    # logger.debug(f'ctx.df.columns \t= \n{ctx.df.columns}')
    s_col = ctx.df.get(key)
    if s_col is None:
        return pd.Series(False, index=ctx.df.index)
    # safely converts to numbers, NA → NaN
    numeric = pd.to_numeric(s_col, errors="coerce")
    mask = (numeric == placing)  # NaN compared to anything is False
    return mask


def fn_select_discard(ctx: StylerContext, race_col_group: str, _criteria=None):
    """Select a discard column at its base level."""
    # Check if these exist, SemanticCol.DISCARD_RACE takes precedence:
    # logger.warning('FIXME: Remove breakpoint()!')
    # breakpoint()  #### FIXME BREAKPOINT #### yapf: disable

    # s_col: pd.Series | None = None
    # for semantic_col in (
    #         SemanticCol.DISCARD_RACE,
    #         SemanticCol.DISCARD_RACE_TEAM,
    # ):
    #     discard_col = resolve_semantic_col(
    #         semantic_col,
    #         fleet=ctx.table_spec.fleet,
    #     )
    #     discard_col_name, _, _ = resolve_column_spec(discard_col)
    #     key = (race_col_group, discard_col_name)
    #     # logger.debug(f'key \t= {key}') # yapf: disable
    #     # from pprint import pformat
    #     # logger.debug(f'ctx.df.columns \t= \n{pformat(ctx.df.columns, width=140, sort_dicts=False)}') # yapf: disable
    #     # if key in ctx.df.columns:
    #     #     logger.debug('ctx.df \t= \n%s', ctx.df.to_string(max_rows=14, float_format=lambda x: f"{x:.3f}")) # yapf: disable
    #     #     logger.debug(f'ctx.df[key] \t= \n{ctx.df[key]}') # yapf: disable
    #     #     return ctx.df[key]
    #     s_col = ctx.df.get(key)
    #     if s_col is None:
    #         return pd.Series(False, index=ctx.df.index)
    key = (race_col_group, discard_col_name)
    # Read discard Boolean for each competitor:
    mask_discard_row = ctx.df.get(key) # == True
    # if mask_discard_row is None:
    #     continue
    return mask_discard_row


def fn_select_discard_OLD(ctx: StylerContext, race: str, _criteria=None):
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

def get_race_group_names(ctx: StylerContext):
    # Find the discard_col_name that can be used to identify race column groups.
    #  e.g. ('R1<br>CC1', discard_col_name)
    semantic_cols = [SemanticCol.DISCARD_RACE,
                     SemanticCol.DISCARD_RACE_TEAM]
    discard_col_name: str | None = None
    for semantic_col in semantic_cols:
        # All names:
        all_col_fields = ctx.df.columns.get_level_values(Lvl.FIELD)
        discard_col = resolve_semantic_col(
            semantic_col,
            fleet=ctx.table_spec.fleet,
        )
        discard_col_name, _, _ = resolve_column_spec(discard_col)
        if discard_col_name in all_col_fields:
            break
    else:                   # executes if no break
        raise ValueError(f'Discard column names not found {semantic_cols!r}.\n Add one to the table specification!')

    mask_discard_cols = ctx.df.columns.get_level_values(Lvl.FIELD) == discard_col_name
    race_group_names = ctx.df.columns[mask_discard_cols].get_level_values(Lvl.GROUP).unique().tolist()
    return race_group_names, discard_col_name

def discard_race_cell_mask(ctx: StylerContext) -> pd.DataFrame:
    """
    Mask all cells of columns that match race groupings.
    That is, Lvl.GROUP = Competitor or Series are ignored.

    We can AND this with a mask that targets specific columns within each race, e.g. COMPACT_POINTS
    to get a complete cell level T/F mask for styling.

    Used to select cells to give discard styling.

    :param ctx: shared StylerContext data, including DataFrame with MultiIndex columns (GROUP, FIELD)
    :param row_selector: function (df, race) -> boolean Series indexed like df.index
    :return: Boolean DataFrame mask
    """

    # Get race group names from ctx.df:
    race_col_group_names, discard_col_name = get_race_group_names(ctx)

    # Initialise:
    df_cell_mask = pd.DataFrame(False,
                                index=ctx.df.index, columns=ctx.df.columns,)

    # For each race, extend the discard Boolean to a 2D cell mask:
    for race_col_group in race_col_group_names:
        mask_race_col = (ctx.df.columns.get_level_values(Lvl.GROUP) == race_col_group)

        key = (race_col_group, discard_col_name)
        # Read discard Boolean for each competitor:
        mask_discard_row = ctx.df.get(key) # == True
        if mask_discard_row is None:
            continue
        mask_competitor_row = (
            mask_discard_row.fillna(False).astype(bool).to_numpy())

        # Combine the row and col mask to make a 2D cell mask for this race:
        mask_race_cells = (mask_competitor_row[:, None] & mask_race_col[None, :])

        # Accumulate masks for each race using OR:
        df_cell_mask |= pd.DataFrame(
            mask_race_cells,
            index=ctx.df.index,
            columns=ctx.df.columns,
        )
        # logger.debug(f'race_col_group \t= {race_col_group}') # yapf: disable

    # logger.debug('df_cell_mask \t= \n%s', df_cell_mask.to_string(max_rows=14, float_format=lambda x: f"{x:.3f}")) # yapf: disable
    return df_cell_mask


def rank_race_cell_mask(ctx: StylerContext,
                        placing: int = 0) -> pd.DataFrame:
    """
    Mask all cells of columns that match race groupings.
    That is, Lvl.GROUP = Competitor or Series are ignored.

    We can AND this with a mask that targets specific columns within each race, e.g. COMPACT_POINTS
    to get a complete cell level T/F mask for styling.

    Used to select cells to give discard styling.

    :param ctx: shared StylerContext data, including DataFrame with MultiIndex columns (GROUP, FIELD)
    :param row_selector: function (df, race) -> boolean Series indexed like df.index
    :return: Boolean DataFrame mask
    """

    rank_col = resolve_semantic_col(SemanticCol.RANK_RACE,
                                    fleet=ctx.table_spec.fleet)
    rank_col_name, _, _ = resolve_column_spec(rank_col)

    # Get race group names from ctx.df:
    race_col_group_names, _ = get_race_group_names(ctx)

    # Initialise:
    df_cell_mask = pd.DataFrame(False,
                                index=ctx.df.index, columns=ctx.df.columns,)

    # For each race, extend the discard Boolean to a 2D cell mask:
    for race_col_group in race_col_group_names:
        mask_race_col = (ctx.df.columns.get_level_values(Lvl.GROUP) == race_col_group)

        key = (race_col_group, rank_col_name)
        # Read discard Boolean for each competitor:
        mask_rank_row = ctx.df.get(key) # == True
        if mask_rank_row is None:
            continue
        numeric = pd.to_numeric(mask_rank_row, errors="coerce")
        mask_rank_row = (numeric == placing)  # NaN compared to anything is False

        mask_competitor_row = (
            mask_rank_row.fillna(False).astype(bool).to_numpy()) # type: ignore

        # Combine the row and col mask to make a 2D cell mask for this race:
        mask_race_cells = (mask_competitor_row[:, None] & mask_race_col[None, :])

        # Accumulate masks for each race using OR:
        df_cell_mask |= pd.DataFrame(
            mask_race_cells,
            index=ctx.df.index,
            columns=ctx.df.columns,
        )
        # logger.debug(f'race_col_group \t= {race_col_group}') # yapf: disable

    # logger.debug('df_cell_mask \t= \n%s', df_cell_mask.to_string(max_rows=14, float_format=lambda x: f"{x:.3f}")) # yapf: disable
    return df_cell_mask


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
        column_spec = ctx.label_meta.get(row)
        if not column_spec:
            continue
        if column_spec.fmt:
            ctx.formatters[row] = column_spec.fmt # type: ignore
        if getattr(column_spec, "css_class", None):
            ctx.df_td_classes.loc[row, :] = column_spec.css_class
        if not column_spec.is_visible:
            ctx.hidden_labels.extend(row)

    # with pd.option_context("display.max_rows", 10, "display.max_columns", None, "display.width", 0, "display.max_colwidth", None, "display.precision", 3, "display.expand_frame_repr", False): # yapf: disable
    #     logger.debug(f'ctx.df_td_classes \t= \n{ctx.df_td_classes}')
    # logger.debug(f'ctx.hidden_labels \t= \n{ctx.hidden_labels}')
    return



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

    # with pd.option_context("display.max_rows", 10, "display.max_columns", None, "display.width", 0, "display.max_colwidth", None, "display.precision", 3, "display.expand_frame_repr", False): # yapf: disable
    #     logger.debug(f'ctx.df_td_classes \t= \n{ctx.df_td_classes}')
    # logger.debug(f'ctx.hidden_labels \t= \n{ctx.hidden_labels}')
    return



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

        # If present these columns get discard styling:
        cols: list = [
            # DONT INLCUDE THESE!!!!! 2026-05-25 20:15
            # THEY CAUSE TYPE PROBLEMS...
            # canonical(SemanticCol.POINTS_RACE, fleet=ctx.table_spec.fleet),
            # canonical(SemanticCol.POINTS_RACE_ADJUSTED, fleet=ctx.table_spec.fleet),
            # canonical(Col.TIME_ELAPSED),

            canonical(SemanticCol.POINTS_RACE_TEAM, fleet=ctx.table_spec.fleet), # FIXME: 2026-10-13 18:24
            canonical(SemanticCol.POINTS_RACE_COMPACT, fleet=ctx.table_spec.fleet),
        ]

        # --------------------------------------------------------------
        # Discard mask for all columns in each race.
        df_mask_cols_discard_candidates_per_race = discard_race_cell_mask(ctx)
        # logger.debug('df_mask_cols_discard_candidates_per_race \t= \n%s', df_mask_cols_discard_candidates_per_race.to_string(max_rows=20, float_format=lambda x: f"{x:.3f}")) # yapf: disable
        # --------------------------------------------------------------
        # Unique list of column tuple names from discard styling:
        discard_label_cols = set()
        for col in cols:
            display_name, col_spec, _ = resolve_column_spec(col)
            discard_label_cols.add((col_spec.group, display_name)) # type: ignore

        # Note: We know column tuple label names in ctx.label_meta match DataFrame ctx.df.columns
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
        # logger.debug('df_mask_final \t= \n%s', df_mask_final.to_string(max_rows=14, float_format=lambda x: f"{x:.3f}")) # yapf: disable

        ctx.df_td_classes = ctx.df_td_classes.fillna("")
        masked_classes = ctx.df_td_classes.where(df_mask_final)
        ctx.df_td_classes[df_mask_final] = (masked_classes[df_mask_final].astype(str) + " discard")
        if ctx.is_discard_brackets:
            df_masked = ctx.df.where(df_mask_final)
            # Convert to object to permit .astype(str) conversion below.
            for col in ctx.df.columns[df_mask_final.any(axis=0)]:
                ctx.df[col] = ctx.df[col].astype(object)
            ctx.df[df_mask_final] = (
                "(" + df_masked[df_mask_final].astype(str) + ")"
            )
    # --------------------------------------------------------------
    # logger.debug('ctx.df_td_classes \t= \n%s', ctx.df_td_classes.to_string(max_rows=14, float_format=lambda x: f"{x:.3f}")) # yapf: disable
    # logger.debug('ctx.df            \t= \n%s', ctx.df.to_string(max_rows=14, float_format=lambda x: f"{x:.3f}")) # yapf: disable
    # logger.debug(f'ctx.df.types \t= \n{ctx.df.dtypes}') # or df.dtypes["A"]
    return


def apply_race_positions(ctx: StylerContext) -> None:
    """Apply styling to race positions: 1st, 2nd, 3rd etc.
    :param ctx: context variables.
    :returns: N/A

    """
    if ctx.axis == "columns":
        placing_css_classes: list[str] = ["race-1st", "race-2nd", "race-3rd"]
        for i, place in enumerate(placing_css_classes):
            df_mask_per_race = rank_race_cell_mask(ctx, placing=i+1) # pyright: ignore
            ctx.df_td_classes = ctx.df_td_classes.where(
                ~df_mask_per_race, ctx.df_td_classes + " " + place)
    # logger.debug('ctx.df_td_classes \t= \n%s', ctx.df_td_classes.to_string(max_rows=14, float_format=lambda x: f"{x:.3f}")) # yapf: disable
    # logger.debug('ctx.df            \t= \n%s', ctx.df.to_string(max_rows=14, float_format=lambda x: f"{x:.3f}")) # yapf: disable
    # logger.debug(f'ctx.df.types \t= \n{ctx.df.dtypes}') # or df.dtypes["A"]
    return
