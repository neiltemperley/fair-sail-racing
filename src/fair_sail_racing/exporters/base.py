from typing import Literal
import logging
import sys
from dataclasses import dataclass, field
from pathlib import Path

import pandas as pd
from pandas.io.formats.style import Styler

from ..columns.semantic import SemanticCol, canonical
from ..series import Series
from ..utils import FleetType
from .html_tables import Col, HtmlResultTableSpec
from .styling.context import StylerContext
from .styling.rules import apply_formatters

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
        table_spec: HtmlResultTableSpec,
        axis: Literal["columns", "rows"],
        table_attributes: str | None = None,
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
        ctx, df_display = StylerContext.from_raw_df(df, table_spec, axis=axis)
        apply_formatters(ctx)
        ctx.finalise()
        if table_attributes:
            ctx.styler.set_table_attributes(table_attributes)
        return df_display, ctx.styler

    def score(
        self,
        series: Series,
        table_spec: HtmlResultTableSpec,
    ) -> tuple[pd.DataFrame, pd.DataFrame]:
        """Score the series.

        :param series: 
        :param table_spec: 
        :returns: 

        """
        fleet = table_spec.fleet
        # (scratch_scores, handicap_scores,
        #  df_races_annotated, df_table_series) = series.score_series()
        if fleet is FleetType.HANDICAP:
            df_scores = series.series_scores_handicap.df_scores
        else:
            df_scores = series.series_scores_scratch.df_scores
        df_races_annotated = self.add_compact_points_column(
            series.df_races_scored, fleet=fleet)
        # with pd.option_context("display.max_rows", None, "display.max_columns", None, "display.width", 0, "display.max_colwidth", None, "display.precision", 3, "display.expand_frame_repr", False): # yapf: disable
        #     logger.debug(f'Handicap? = {fleet is FleetType.HANDICAP}; df_races_annotated \t= \n{df_races_annotated}')

        return df_scores, df_races_annotated

    def add_compact_points_column(self, df_races_annotated: pd.DataFrame,
                                  fleet: FleetType) -> pd.DataFrame:
        """Add COMPACT_RACE_POINTS HTML scoring column to ``df_races_annotated`` for display
        :param df_races_annotated: 
        :param fleet: 
        :returns: 

        """
        scoring_code_col = Col.SCORING_CODE
        compact_points_col = canonical(SemanticCol.COMPACT_RACE_POINTS,
                                       fleet=fleet)
        corrected_points_col = canonical(SemanticCol.CORRECTED_RACE_POINTS,
                                         fleet=fleet)
        mask_code = pd.Series(pd.notna(df_races_annotated[scoring_code_col]))
        # Initialise:
        df_races_annotated[compact_points_col] = df_races_annotated[
            corrected_points_col].astype(str)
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
