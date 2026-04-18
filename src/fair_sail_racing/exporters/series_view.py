import logging
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Literal

import pandas as pd
from pandas.io.formats.style import Styler

from ..columns.html import HTML_COLUMN_SPECS
from ..columns.semantic import SemanticCol, canonical
from ..series import Series
from ..utils import FleetType
from .html_tables import Col, HtmlTableSpec, apply_column_kinds
from .styling.context import StylerContext
from .styling.rules import apply_formatters

from ..scoring.scoring_results import SeriesResults, ScoreResults
from ..race_results import RaceResults, RacesData
from ..columns.html import HTML_COLUMN_SPECS, ColumnSpec, html_colspec

# ##############################################################
logger = logging.getLogger(__name__)
handler = logging.StreamHandler(sys.stdout)
formatter_str: str = '%(levelname)-8s:%(pathname)-15s:%(lineno)4d: %(funcName)-12s: %(message)s'
formatter = logging.Formatter(formatter_str)
handler.setFormatter(formatter)
logger.addHandler(handler)
logger.setLevel(logging.DEBUG)  # DEBUG, INFO, WARNING, ERROR

# ##############################################################

# AUTHORITY = {
#     "POINTS": ["POINTS_scored", "POINTS_raw"],
#     "RANK": ["RANK_scored", "RANK_raw"],
#     Col.TIME_ELAPSED_HMS: ["Col.TIME_ELAPSED_HMS" + "_raw"],
# }

# def resolve_columns(df: pd.DataFrame,
#                     authority: dict[str, list[str]]) -> pd.DataFrame:
#     df = df.copy()
#     for target, sources in authority.items():
#         series = None
#         for col in sources:
#             if col not in df:
#                 continue
#             series = df[col] if series is None else series.combine_first(
#                 df[col])
#         if series is not None:
#             df[target] = series
#     return df

# def drop_source_columns(df: pd.DataFrame,
#                         authority: dict[str, list[str]]) -> pd.DataFrame:
#     cols_to_drop = {
#         col
#         for sources in authority.values()
#         for col in sources if col in df.columns
#     }
#     logger.debug(f'cols_to_drop \t= \n{cols_to_drop}')
#     return df.drop(columns=list(cols_to_drop), errors="ignore")


@dataclass
class SeriesView:
    """
    Manipulate series results to form tables suitable for styling
    then presentation.
    e.g. Merge race data then pivot to wide format."""
    name: str
    series: Series
    df_races: pd.DataFrame
    df_scores: pd.DataFrame
    division_type: Col | str
    division: Col | str
    fleet: FleetType

    # def __post_init__(self):
    # with pd.option_context("display.max_rows", 10, "display.max_columns", None, "display.width", 0, "display.max_colwidth", None, "display.precision", 3, "display.expand_frame_repr", False): # yapf: disable
    #     logger.debug(f'self.df_races \t= \n{self.df_races}') # yapf: disable
    #     logger.debug(f'self.df_scores \t= \n{self.df_scores}') # yapf: disable

    def reorder_columns(self, df: pd.DataFrame) -> pd.DataFrame:
        """Reorder grouped columns where
        3-level multi-index levels=(GROUP, RACE_NO, FIELD) columns.
        :param df: 3-level multi-index
        :returns: 

        """

        COLUMN_GROUP_ORDER = [
            "Competitor",
            Col.RACE_NO,
            # ColGroup.SUMMARY,
        ]
        cols = df.columns
        # get actual groups present
        groups_present = cols.get_level_values(0).unique()
        # enforce order, keep unknowns at end
        ordered_groups = [
            g for g in COLUMN_GROUP_ORDER if g in groups_present
        ] + [
            g for g in groups_present if g not in COLUMN_GROUP_ORDER
        ]
        return df.reindex(ordered_groups, axis=1, level=0)


    def collapse_and_rename_race_columns(self, df)-> pd.DataFrame:
        """Collapse 3-level multi-index levels=(GROUP, RACE_NO, FIELD) columns
        to 2-level (RACE_NO, FIELD) where RACE_NO is now R1, R2 etc.
        :param df: 3-level multi-index
        :returns: 2-level multi-index where RACE_NO is now R1, R2 etc.
        """
        new_cols = []

        for group, race_no, field in df.columns:
            if group == Col.RACE_NO:
                new_cols.append((f"R{race_no}", field))
            else:
                new_cols.append((group, field))
        df.columns = pd.MultiIndex.from_tuples(new_cols,
                                               names=[Col.GROUP, Col.FIELD]) # level names
        df = df.sort_index(axis=1, level=[0, 1])
        return df

    def build_competitors_races_frame(
        self,
        df_registered_competitors: pd.DataFrame,
        df_races: pd.DataFrame,
        table_spec: HtmlTableSpec,
    ) -> pd.DataFrame:
        """
        Combines race-by-race and competitor info for display.
        Adjust competitors to be multi-index and join with
        pivoted race data so races appear side-by-side
        Usage:
            for race_num in df_pivot.columns.levels[0]:
               col_tuples = [col for col in df_pivot.columns if col[0] == race_num]
        NOTE: PIVOT REQUIRES UNIQUE NAMES!!
        :param df_races:
        :param df_competitors:
        :param race_colspecs: Columns to display
        :param competitor_colspecs: Columns to display
        :returns: Multi-index results ID x (GROUP, FIELD) with competitors and races ready for styling.

        """
        # with pd.option_context("display.max_rows", 10, "display.max_columns", None, "display.width", 0, "display.max_colwidth", None, "display.precision", 3, "display.expand_frame_repr", False): # yapf: disable
        #     logger.debug(f'df_races \t= \n{df_races}') # yapf: disable
        assert not df_registered_competitors.empty, "Empty competitors dataframe!"
        race_colspecs = {
            c: HTML_COLUMN_SPECS[c]
            for c in (table_spec.race_cols or []) if c in df_races.columns
        }
        # Don't trash competitors
        df_registered_competitors = df_registered_competitors.copy()
        competitor_cols: list[str] = [
            c for c in (table_spec.competitor_cols or [])
            if c in df_registered_competitors.columns
        ]
        races_cols: list[str] = [
            c for c in (table_spec.race_cols or []) if c in df_races.columns
        ]
        # Safety.  An empty value creates an empty column label after pivot.
        races_cols = [c for c in races_cols if c and c.strip()]
        # --------------------------------------------------------------
        df_reset = df_races.reset_index()
        df_race_wide = df_reset.pivot_table(
            index=Col.ID,
            columns=Col.RACE_NO,
            values=races_cols,
            aggfunc="first",
            dropna=False  # VITAL! preserve all columns
        )  # Now access by tuple (RACE_NO, Field)

        # with pd.option_context("display.max_rows", 10, "display.max_columns", None, "display.width", 0, "display.max_colwidth", None, "display.precision", 3, "display.expand_frame_repr", False): # yapf: disable
        #     logger.debug(f'df_race_wide \t= \n{df_race_wide}') # yapf: disable


        # WARNING: Some items will be coerced to object by pivot!! This may depend on column content!
        # Fix the typing of all columns after pivot:
        apply_column_kinds(df_race_wide, race_colspecs)

        # --------------------------------------------------------------
        # Give matching multi-index column names to races and competitors:
        df_race_wide.columns = pd.MultiIndex.from_tuples(
            [(Col.RACE_NO, race_no, field) for field, race_no in df_race_wide.columns],
            names=[Col.GROUP, "RACE_NO", Col.FIELD]
        )
        df_meta = df_registered_competitors.loc[:, list(competitor_cols)]
        df_meta.columns = pd.MultiIndex.from_tuples(
            [(Col.COMPETITOR_GROUP, None, col) for col in df_meta.columns],
            names=[Col.GROUP, "RACE_NO", Col.FIELD] # level names
        )
        # Join them
        df_display = df_race_wide.join(df_meta, how="left")
        # Clean up:
        df_display = self.reorder_columns(df_display)
        df_display = self.collapse_and_rename_race_columns(df_display)
        # --------------------------------------------------------------
        # Safety not to get empty columns that confuses styler.
        df_display.columns = df_display.columns.remove_unused_levels()

        # with pd.option_context("display.max_rows", None, "display.max_columns", None, "display.width", 0, "display.max_colwidth", None, "display.precision", 3, "display.expand_frame_repr", False): # yapf: disable
        #     logger.debug(f'df_display       \t= \n{df_display}')
        #     logger.debug(f'df_display.types \t= \n{df_display.dtypes}')
        # --------------------------------------------------------------
        return pd.DataFrame(df_display)


    def add_compact_points_column(self, df_races_annotated: pd.DataFrame,
                                  fleet: FleetType) -> pd.DataFrame:
        """Add COMPACT_RACE_POINTS HTML scoring column to ``df_races_annotated`` for display
        :param df_races_annotated: 
        :param fleet: 
        :returns: 

        """
        scoring_code_col = Col.SCORING_CODE
        compact_points_col = canonical(SemanticCol.POINTS_RACE_COMPACT,
                                       fleet=fleet)
        points_adjusted_col = canonical(SemanticCol.POINTS_RACE_ADJUSTED,
                                        fleet=fleet)
        mask_code = pd.Series(pd.notna(df_races_annotated[scoring_code_col]))
        # Initialise:
        df_races_annotated[compact_points_col] = df_races_annotated[
            points_adjusted_col].astype(str)
        # Append scoring code:
        df_races_annotated.loc[
            mask_code, compact_points_col] += "<br>" + df_races_annotated.loc[
                mask_code, scoring_code_col]

        # logger.warning('FIXME: Fix this code elsewhere too! 2026-03-19 05:39')
        # logger.debug(
        #     f'df_races_annotated[Col.SCORING_CODE] \t= \n{df_races_annotated[Col.SCORING_CODE]}'
        # )
        # logger.debug(
        #     f'df_races_annotated.loc[mask_code, compact_points_col] \t= \n{df_races_annotated.loc[mask_code, compact_points_col]}'
        # )
        # logger.debug(f'mask \t= \n{mask}')
        return df_races_annotated


    def build_canonical_display_frame(self,
                                      table_spec: HtmlTableSpec) -> pd.DataFrame:
        """
        Series results for boats (not groups)
        Assemble full regatta-style DataFrame formatted table with metadata, race data,
        and summary columns.
        NOTE: Columns keep canoncial names where possible.
          No formatting.
        :param series: 
        :param table_spec: Use this to get for Group, Name for rank.
        :returns: display DataFrame with mostly canonical column names.
        """
        df_races = self.df_races
        df_scores = self.df_scores
        # with pd.option_context("display.max_rows", 10, "display.max_columns", None, "display.width", 0, "display.max_colwidth", None, "display.precision", 3, "display.expand_frame_repr", False): # yapf: disable
        #     logger.debug(f'df_races \t= \n{df_races}') # yapf: disable
        #     logger.debug(f'df_scores \t= \n{df_scores}') # yapf: disable

        # Set index for alignment:
        assert df_scores[Col.ID].is_unique, f'Values in "Col.ID" aren\'t unique!'
        df_scores = df_scores.set_index(Col.ID, drop=False).sort_index()

        # Create extra compact column:
        df_races = self.add_compact_points_column(df_races,
                                                            fleet=self.fleet)
        # ==============================================================
        # RESHAPE
        # --------------------------------------------------------------
        # NOTE: Column order matches table_spec.XXXX_columns order!
        # Identify per-race data columns (exclude index levels)
        # --------------------------------------------------------------
        df_competitors = self.series.df_competitors.copy()
        df_races = df_races.copy()
        # Only display registered competitors:
        df_registered = df_competitors.loc[df_competitors[
            Col.REGISTERED]].copy()
        # --------------------------------------------------------------
        df_display = self.build_competitors_races_frame(
            df_registered, df_races, table_spec)

        # ==============================================================
        # with pd.option_context("display.max_rows", None, "display.max_columns", None, "display.width", 0, "display.max_colwidth", None, "display.precision", 3, "display.expand_frame_repr", False): # yapf: disable
        #     logger.debug(f'df_display \t= \n{df_display}') # yapf: disable
        #     logger.debug(f'df_scores \t= \n{df_scores}') # yapf: disable


        # Add series summary columns from df_scores
        # assert df_display.index.equals(df_scores.index), "Index mismatch between df_display and df_scores!"
        assert df_display.index.is_unique
        assert df_scores.index.is_unique
        # with pd.option_context("display.max_rows", 10, "display.max_columns", None, "display.width", 0, "display.max_colwidth", None, "display.precision", 3, "display.expand_frame_repr", False): # yapf: disable
        #     logger.debug(f'df_display \t= \n{df_display}') # yapf: disable
        #     logger.debug(f'df_scores \t= \n{df_scores}') # yapf: disable
        assert set(df_display.index) == set(df_scores.index), "Index mismatch between df_display and df_scores!"

        rank_scores_col = canonical(SemanticCol.RANK_SERIES, fleet=self.fleet)
        rank_colspec = html_colspec(SemanticCol.RANK_SERIES, fleet=self.fleet)
        rank_col = (rank_colspec.group, rank_colspec.display_name)

        # Create a Rank column on far left:
        if rank_scores_col in df_scores.columns:
            df_display.insert(
                0,              # LHS
                rank_col,
                df_scores.loc[df_display.index, rank_scores_col],  # type: ignore
            )

        points_net_scores_col = canonical(SemanticCol.POINTS_SERIES_NET, fleet=self.fleet)
        points_colspec = html_colspec(SemanticCol.POINTS_SERIES_NET, fleet=self.fleet)
        points_col = (points_colspec.group, points_colspec.display_name)

        df_display.insert(
            len(df_display.columns),  # RHS.
            points_col,
            df_scores.loc[df_display.index, points_net_scores_col]
        )

        # Sort by rank if available
        if rank_col in df_display.columns:
            df_display = df_display.sort_values(rank_col)

        # --------------------------------------------------------------
        # if table_spec.fleet == FleetType.HANDICAP:
        #     with pd.option_context("display.max_rows", 10, "display.max_columns", None, "display.width", 0, "display.max_colwidth", None, "display.precision", 3, "display.expand_frame_repr", False): # yapf: disable
        #         logger.debug(f'df_display  \t= \n{df_display }')
        #         logger.debug(f'df_display .types \t= \n{df_display .dtypes}')
        return df_display



def build_series_views(series: Series, fleet: FleetType) -> list[SeriesView]:
    series_results = (
        series.results.handicap
        if fleet is FleetType.HANDICAP
        else series.results.scratch
    )

    df_races = series_results.final.df_races_scored
    df_scores = series_results.final.df_scores

    groups_races = df_races.groupby([Col.DIVISION_TYPE, Col.DIVISION])
    groups_scores = df_scores.groupby([Col.DIVISION_TYPE, Col.DIVISION])

    # with pd.option_context("display.max_rows", 10, "display.max_columns", None, "display.width", 0, "display.max_colwidth", None, "display.precision", 3, "display.expand_frame_repr", False): # yapf: disable
    #     logger.debug(f'pd.DataFrame(groups_races) \t= \n{pd.DataFrame(groups_races)}') # yapf: disable
    #     logger.debug(f'pd.DataFrame(groups_scores) \t= \n{pd.DataFrame(groups_scores)}') # yapf: disable

    views = []

    # Note: key = (division_type, division)
    for key, df_r in groups_races:
        df_s = groups_scores.get_group(key) if key in groups_scores.groups else None

        views.append(
            SeriesView(
                name=f"{key[0]}_{key[1]}",
                series=series,
                df_races=df_r,
                df_scores=df_s, #  type: ignore 
                division_type=key[0],
                division=key[1],
                fleet=fleet,
            )
        )

    return views
