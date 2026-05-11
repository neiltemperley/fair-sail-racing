import logging
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Literal

import pandas as pd
from pandas.io.formats.style import Styler

from ...columns.column_spec import COLUMN_SPECS, Col
from ...series import Series
from .html_tables import HtmlTableSpec
from .styling.context import StylerContext
from .styling.rules import apply_race_result_formatters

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
    series: Series
    filename_stem: str = ""
    output_dir: Path = field(default_factory=lambda: Path("exports"))

    def __post_init__(self):
        # Create if it doesn't exist:
        self.output_dir.mkdir(exist_ok=True)

    def export(
            self,
            table_key: str,  # pyright: ignore 
            is_copy_to_excel: bool = False,  # pyright: ignore 
    ):
        raise NotImplementedError("Subclasses must implement export()")

    def _path(self, name: str) -> Path:
        return self.output_dir / name

    def build_filename(self, stem: str, core: str, ext: str) -> str:
        """Build a filename from components.
        :param stem: prefix
        :param core: 
        :param ext: ".html"
        :returns: 

        """
        filename: str = ""
        if stem:
            filename += stem + "-"
        filename += core + ext
        return filename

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
        # apply_race_result_formatters(ctx)
        ctx.finalise()
        if table_attributes:
            ctx.styler.set_table_attributes(table_attributes)
        return ctx.df, ctx.styler

    def build_competitors_series_frame(
        self,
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
            c: COLUMN_SPECS[c]
            for c in (table_spec.competitor_cols or [])
            if c in df_competitors.columns
        }
        race_colspecs = {
            c: COLUMN_SPECS[c]
            for c in (table_spec.race_cols or []) if c in df_races.columns
        }
        series_colspecs = {
            c: COLUMN_SPECS[c]
            for c in (table_spec.series_cols or []) if c in df_series.columns
        } if table_spec.series_cols else {}

        df_competitors = df_competitors.copy()  # don't trash competitors
        competitor_cols: list[str] = [
            c for c, _ in competitor_colspecs.items()
        ]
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
        df_summary.columns = pd.MultiIndex.from_product([[Col.GROUP_RACE],
                                                         df_summary.columns])
        df_meta_series.columns = pd.MultiIndex.from_product(
            [[Col.GROUP_SERIES], df_meta_series.columns])
        df_meta_competitor.columns = pd.MultiIndex.from_product(
            [[Col.GROUP_COMPETITOR], df_meta_competitor.columns])
        # --------------------------------------------------------------
        assert df_meta_competitor.index.is_unique, "Non unique index before join."
        assert df_summary.index.is_unique, "Non unique index before join."
        assert df_meta_series.index.is_unique, "Non unique index before join."

        df_display = pd.DataFrame(
            df_meta_competitor.join(df_summary,
                                    how="left").join(df_meta_series))
        # Label the indexes for diagnostics:
        df_display.columns.names = ["Group", "Field"]
        # --------------------------------------------------------------
        # with pd.option_context("display.max_rows", None, "display.max_columns", None, "display.width", 0, "display.max_colwidth", None, "display.precision", 3, "display.expand_frame_repr", False): # yapf: disable
        #     logger.debug(f'df_display \t= \n{df_display}')
        #     logger.debug(f'df_display.types \t= \n{df_display.dtypes}')
        return df_display
