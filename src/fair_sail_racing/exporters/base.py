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

# ##############################################################
logger = logging.getLogger(__name__)
handler = logging.StreamHandler(sys.stdout)
formatter_str: str = '%(levelname)-8s:%(pathname)-15s:%(lineno)4d: %(funcName)-12s: %(message)s'
formatter = logging.Formatter(formatter_str)
handler.setFormatter(formatter)
logger.addHandler(handler)
logger.setLevel(logging.DEBUG)  # DEBUG, INFO, WARNING, ERROR

# ##############################################################


@dataclass
class Exporter:
    """Base class for all exporters."""
    output_dir: Path = field(default_factory=lambda: Path("exports"))

    def __post_init__(self):
        self.output_dir.mkdir(exist_ok=True)

    def export(
        self,
        series: Series,
        table_key: str,
        is_copy_to_excel: bool = False,
    ):
        raise NotImplementedError("Subclasses must implement export()")

    def _path(self, name: str) -> Path:
        return self.output_dir / name

    def rename_and_build_styler(
        self,
        df: pd.DataFrame,
        table_spec: HtmlTableSpec,
        axis: Literal["columns", "rows"] = "columns",
        table_attributes: str | None = None,
        is_discard_brackets=True,
    ) -> tuple[pd.DataFrame, Styler]:
        """
        Rename the ``df`` frame columns for display and 
        build a Pandas Styler for a display DataFrame.
        We must rename columns here.  You can't rename styled columns.
        :param df: display-ready dataframe with wrong column names
        :param table_spec: 
        :param axis: Whether main labels are "columns", e.g. Race results or "rows" e.g. Race analytics.
        :param table_attributes: CSS applied to the table.
        :param is_discard_brackets: if True add real brackets to discard columns which are objects or sting types (not timedeltas)
        :returns: df_display and styler
        """
        # --------------------------------------------------------------
        ctx = StylerContext.from_raw_df_renamed(df, table_spec, axis=axis)
        apply_formatters(ctx)
        ctx.finalise()
        if table_attributes:
            ctx.styler.set_table_attributes(table_attributes)
        return ctx.df, ctx.styler

    def score(
        self,
        series: Series,
        table_spec: HtmlTableSpec,
    ) -> tuple[pd.DataFrame, pd.DataFrame]:
        """Score the series.

        :param series: 
        :param table_spec: 
        :returns: 

        """
        fleet = table_spec.fleet
        # (scratch_scores, handicap_scores,
        #  df_races_annotated, df_table_series) = series.score_series()
        df_test = series.series_scores_scratch.df_all_progressive_scores

        # dfz = series.series_scores_scratch.final().df_races_scored
        # dfa = pd.DataFrame(dfz.groupby([Col.DIVISION, Col.DIVISION_TYPE]))
        # groups = dfz.groupby([Col.DIVISION_TYPE, Col.DIVISION])
        # df_group = groups.get_group(("Division: Fleet", "All"))
        # with pd.option_context("display.max_rows", 10, "display.max_columns", None, "display.width", 0, "display.max_colwidth", None, "display.precision", 3, "display.expand_frame_repr", False): # yapf: disable
        #     logger.debug(f'dfa \t= \n{df_group}')

        if fleet is FleetType.HANDICAP:
            df_scores = series.series_scores_handicap.final().df_scores
            df_races_scored = series.series_scores_handicap.final(
            ).df_races_scored
        else:
            df_scores = series.series_scores_scratch.final().df_scores
            df_races_scored = series.series_scores_scratch.final(
            ).df_races_scored

        logger.warning('FIXME: Hardwired to "Fleet" division.')
        groups = df_races_scored.groupby([Col.DIVISION_TYPE, Col.DIVISION])
        df_races_scored = pd.DataFrame(
            groups.get_group(("Division: Fleet", "All")))

        df_races_annotated = self.add_compact_points_column(df_races_scored,
                                                            fleet=fleet)

        # with pd.option_context("display.max_rows", None, "display.max_columns", None, "display.width", 0, "display.max_colwidth", None, "display.precision", 3, "display.expand_frame_repr", False): # yapf: disable
        #     logger.debug(
        #         f'Handicap? = {fleet is FleetType.HANDICAP}; df_races_annotated \t= \n{df_races_annotated}'
        #     )
        # logger.warning('FIXME: Remove PDB!')
        # import pdb; pdb.set_trace()  #### FIXME PDB #### yapf: disable

        return df_scores, df_races_annotated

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
        :returns: Multi-index results frame with competitors and races ready for styling.

        """
        assert not df_registered_competitors.empty, "Empty competitors dataframe!"
        race_colspecs = {
            c: HTML_COLUMN_SPECS[c]
            for c in (table_spec.race_cols or []) if c in df_races.columns
        }
        # competitor_colspecs = {
        #     c: HTML_COLUMN_SPECS[c]
        #     for c in table_spec.competitor_cols if c in df_competitors.columns
        # }

        df_registered_competitors = df_registered_competitors.copy(
        )  # don't trash competitors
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
        # dupes = df_reset.duplicated(subset=[Col.ID, Col.RACE_NO], keep=False)
        # logger.debug(f'Duplicates kill a pivot \t= \n{df_reset[dupes]}')
        # logger.debug(f'df_reset.types \t= \n{df_reset.dtypes}') # or df.dtypes["A"]

        df_pivot = df_reset.pivot_table(
            index=Col.ID,
            columns=Col.RACE_NO,
            values=races_cols,
            aggfunc="first",
            dropna=False  # VITAL! preserve all columns
        )  # Now access by tuple (metric [e.g. Points], Col.RACE_NO)

        # WARNING: Some items will be coerced to object by pivot!! This may depend on column content!
        # Fix the typing of all columns after pivot:
        apply_column_kinds(df_pivot, race_colspecs)

        # logger.debug(f'df_pivot.index.names \t= \n{df_pivot.index.names}')
        # logger.debug(f'df_pivot.columns \t= \n{df_pivot.columns}')
        # logger.debug(f'df_pivot.columns.names \t= \n{df_pivot.columns.names}')
        # logger.debug(f'df_pivot.types \t= \n{df_pivot.dtypes}') # or df.dtypes["A"]

        # Note: Metric is the name for any per-race data like Col.ELAPSED_TIME:
        df_pivot = (
            df_pivot  #
            .swaplevel(0, 1, axis=1)  # Change to (Col.RACE_NO, metric)
            .reindex(races_cols, axis=1,
                     level=1)  # Reindex without caring about order
            .sort_index(axis=1, level=0)  # Sort to physically group
            .reindex(races_cols, axis=1,
                     level=1)  # Order the metrics inside each race
            .rename_axis(["Group", "Field"],
                         axis=1)  # Helpful index names for diagnostics
        )
        # logger.debug(f'df_pivot.types \t= \n{df_pivot.dtypes}') # or df.dtypes["A"]
        # logger.debug(f'df_pivot.index.names \t= \n{df_pivot.index.names}')
        # logger.debug(f'df_pivot.columns \t= \n{df_pivot.columns}')
        # logger.debug(f'df_pivot.columns.names \t= \n{df_pivot.columns.names}')
        # --------------------------------------------------------------
        # Change Col.RACE_NO index to R1, R2 etc:
        df_pivot.columns = pd.MultiIndex.from_tuples(
            [(f"R{race}", metric) for race, metric in df_pivot.columns],
            names=df_pivot.columns.names)
        # --------------------------------------------------------------
        df_meta = df_registered_competitors.loc[:, list(competitor_cols)]
        assert not df_meta.empty, "No matching competitor data found."
        # Convert flat competitor columns to MultiIndex for easy join to races:
        df_meta.columns = pd.MultiIndex.from_tuples(
            [(Col.COMPETITOR_GROUP, col) for col in df_meta.columns],
            names=df_pivot.columns.names)
        df_display = df_meta.join(df_pivot, how="left")
        # --------------------------------------------------------------
        # Safety not to get empty columns that confuses styler.
        df_display.columns = df_display.columns.remove_unused_levels()

        # with pd.option_context("display.max_rows", None, "display.max_columns", None, "display.width", 0, "display.max_colwidth", None, "display.precision", 3, "display.expand_frame_repr", False): # yapf: disable
        #     logger.debug(f'df_display       \t= \n{df_display}')
        #     logger.debug(f'df_display.types \t= \n{df_display.dtypes}')
        # --------------------------------------------------------------
        return pd.DataFrame(df_display)


    def build_competitors_series_frame(self,
        df_competitors: pd.DataFrame,
        df_races: pd.DataFrame,
        df_series: pd.DataFrame,
        table_spec: HtmlTableSpec,
    ) -> pd.DataFrame:
        """
        Extra summary column data from races and series and join with  competitor info.
        The  frame doesn't show race-by-race data!
        :param df_races: 
        :param df_competitors: 
        :param df_series: Any kind of series summary data indexed by ID, e.g. performance.
        :returns: Multi-index results frame with competitors and series results.

        """
        competitor_colspecs = {
            c: HTML_COLUMN_SPECS[c]
            for c in (table_spec.competitor_cols or [])
            if c in df_competitors.columns
        }
        race_colspecs = {
            c: HTML_COLUMN_SPECS[c]
            for c in (table_spec.race_cols or []) if c in df_races.columns
        }
        series_colspecs = {
            c: HTML_COLUMN_SPECS[c]
            for c in (table_spec.series_cols or []) if c in df_series.columns
        } if table_spec.series_cols else {}

        df_competitors = df_competitors.copy()  # don't trash competitors
        competitor_cols: list[str] = [c for c, _ in competitor_colspecs.items()]
        race_cols: list[str] = [c for c, _ in race_colspecs.items()]
        series_cols: list[str] = [c for c, _ in series_colspecs.items()]
        logger.warning('FIXME: Check safe if race cols is empty.')
        # --------------------------------------------------------------
        #
        logger.warning('FIXME: Race columns here???? .first()???')
        df_summary = df_races.groupby(level=Col.ID)[race_cols].first()
        df_meta_competitor = df_competitors.loc[:, competitor_cols]
        df_meta_series = df_series.loc[:, series_cols]
        # Add Group level multi-index column headers:
        df_summary.columns = pd.MultiIndex.from_product([[Col.RACE_GROUP],
                                                         df_summary.columns])
        df_meta_series.columns = pd.MultiIndex.from_product([[Col.SERIES_GROUP],
                                                             df_meta_series.columns
                                                             ])
        df_meta_competitor.columns = pd.MultiIndex.from_product(
            [[Col.COMPETITOR_GROUP], df_meta_competitor.columns])
        # --------------------------------------------------------------
        assert df_meta_competitor.index.is_unique, "Non unique index before join."
        assert df_summary.index.is_unique, "Non unique index before join."
        assert df_meta_series.index.is_unique, "Non unique index before join."

        df_display = pd.DataFrame(
            df_meta_competitor.join(df_summary, how="left").join(df_meta_series))
        # Label the indexes for diagnostics:
        df_display.columns.names = ["Group", "Field"]
        # --------------------------------------------------------------
        # with pd.option_context("display.max_rows", None, "display.max_columns", None, "display.width", 0, "display.max_colwidth", None, "display.precision", 3, "display.expand_frame_repr", False): # yapf: disable
        #     logger.debug(f'df_display \t= \n{df_display}')
        #     logger.debug(f'df_display.types \t= \n{df_display.dtypes}')
        return df_display
