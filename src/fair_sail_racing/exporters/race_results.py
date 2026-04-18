import logging
import re
import sys
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Literal

import numpy as np
import pandas as pd
from fair_sail_racing import __distribution_name__
from jinja2 import Environment, FileSystemLoader, Template
from pandas.io.formats.style import Styler

from ..columns.html import HTML_COLUMN_SPECS, ColumnSpec, html_colspec
from ..columns.semantic import SemanticCol, canonical
from ..series import Series
from ..utils import FleetType, format_time
from .base import Exporter
from .html_tables import (HTML_TABLES, Col, HtmlTableSpec, apply_column_kinds,
                          html_provenance)
from .styling.context import StylerContext
from .styling.rules import (apply_discards, apply_formatters,
                            apply_race_positions)
from .series_view import SeriesView, build_series_views

# from fair_sail_racing.excel.specs.discards import DISCARDS

# ##############################################################
logger = logging.getLogger(__name__)
handler = logging.StreamHandler(sys.stdout)
formatter_str: str = '%(levelname)-8s:%(filename)-15s:%(lineno)4d: %(funcName)-12s: %(message)s'
formatter = logging.Formatter(formatter_str)
handler.setFormatter(formatter)
logger.addHandler(handler)
logger.setLevel(logging.DEBUG)  # DEBUG, INFO, WARNING, ERROR
# ##############################################################

# Used to detect Race columns for styling:
# RACE_PATTERN = r"^(R|Race )\d+"  # Matches "R1", "R2", "Race 1", etc.


def _format_race_label_TODO(race, race_name_map):
    """Used to rename race columns for display.
    :param race: 
    :param race_name_map: 
    :returns: 

    """
    label = f"R{race}"
    name = race_name_map.get(race)
    return f"{label}<br>{name}" if name else label


def build_race_stats_frame_TODO_MAYBE(
    df_races: pd.DataFrame,
    table_spec: HtmlTableSpec,
) -> pd.DataFrame:
    """
    :param df_races:
    :param race_colspecs: Columns to display
    :returns: Multi-index results frame with competitors and races ready for styling.

    """
    race_cols = [
        c for c in (table_spec.race_cols or []) if c in df_races.columns
    ]

    # Cheat to find all race only data.
    all_race_level_cols = [
        c for c in df_races.columns
        if df_races.groupby(level=Col.RACE_NO)[c].nunique().max() == 1
    ]
    # race_stats = (
    #     df_races
    #     .groupby(level=Col.RACE_NO)[all_race_level_cols]
    #     .first()
    #     .T                      # transpose
    # )
    # race_stats.columns = [f"R{r}" for r in race_stats.columns]

    race_rows = df_races[~df_races.index.get_level_values(Col.RACE_NO)  #
                         .duplicated()]
    df_display_all = (
        race_rows[all_race_level_cols].droplevel(Col.ID)  # pyright: ignore 
        .T  # transpose
        .rename(columns=lambda r: f"R{r}"))

    with pd.option_context("display.max_rows", None, "display.max_columns", None, "display.width", 0, "display.max_colwidth", None, "display.precision", 3, "display.expand_frame_repr", False): # yapf: disable
        logger.debug(f'df_display_all \t= \n{df_display_all}')

    # Only show these rows:
    df_display = df_display_all.loc[race_cols]

    with pd.option_context("display.max_rows", None, "display.max_columns", None, "display.width", 0, "display.max_colwidth", None, "display.precision", 3, "display.expand_frame_repr", False): # yapf: disable
        logger.debug(f'df_display \t= \n{df_display}')
    return df_display


# def build_competitors_series_frame(
#     df_competitors: pd.DataFrame,
#     df_races: pd.DataFrame,
#     df_series: pd.DataFrame,
#     table_spec: HtmlTableSpec,
# ) -> pd.DataFrame:
#     """
#     Extra summary column data from races and series and join with  competitor info.
#     The  frame doesn't show race-by-race data!
#     :param df_races:
#     :param df_competitors:
#     :param df_series: Any kind of series summary data indexed by ID, e.g. performance.
#     :returns: Multi-index results frame with competitors and series results.

#     """
#     competitor_colspecs = {
#         c: HTML_COLUMN_SPECS[c]
#         for c in (table_spec.competitor_cols or [])
#         if c in df_competitors.columns
#     }
#     race_colspecs = {
#         c: HTML_COLUMN_SPECS[c]
#         for c in (table_spec.race_cols or []) if c in df_races.columns
#     }
#     series_colspecs = {
#         c: HTML_COLUMN_SPECS[c]
#         for c in (table_spec.series_cols or []) if c in df_series.columns
#     } if table_spec.series_cols else {}

#     df_competitors = df_competitors.copy()  # don't trash competitors
#     competitor_cols: list[str] = [c for c, _ in competitor_colspecs.items()]
#     race_cols: list[str] = [c for c, _ in race_colspecs.items()]
#     series_cols: list[str] = [c for c, _ in series_colspecs.items()]
#     logger.warning('FIXME: Check safe if race cols is empty.')
#     # --------------------------------------------------------------
#     #
#     logger.warning('FIXME: Race columns here???? .first()???')
#     df_summary = df_races.groupby(level=Col.ID)[race_cols].first()
#     df_meta_competitor = df_competitors.loc[:, competitor_cols]
#     df_meta_series = df_series.loc[:, series_cols]
#     # Add Group level multi-index column headers:
#     df_summary.columns = pd.MultiIndex.from_product([[Col.RACE_GROUP],
#                                                      df_summary.columns])
#     df_meta_series.columns = pd.MultiIndex.from_product([[Col.SERIES_GROUP],
#                                                          df_meta_series.columns
#                                                          ])
#     df_meta_competitor.columns = pd.MultiIndex.from_product(
#         [[Col.COMPETITOR_GROUP], df_meta_competitor.columns])
#     # --------------------------------------------------------------
#     assert df_meta_competitor.index.is_unique, "Non unique index before join."
#     assert df_summary.index.is_unique, "Non unique index before join."
#     assert df_meta_series.index.is_unique, "Non unique index before join."

#     df_display = pd.DataFrame(
#         df_meta_competitor.join(df_summary, how="left").join(df_meta_series))
#     # Label the indexes for diagnostics:
#     df_display.columns.names = ["Group", "Field"]
#     # --------------------------------------------------------------
#     # with pd.option_context("display.max_rows", None, "display.max_columns", None, "display.width", 0, "display.max_colwidth", None, "display.precision", 3, "display.expand_frame_repr", False): # yapf: disable
#     #     logger.debug(f'df_display \t= \n{df_display}')
#     #     logger.debug(f'df_display.types \t= \n{df_display.dtypes}')
#     return df_display


def get_race_nos(df: pd.DataFrame, pattern: str = r"^R\d+$") -> list[str]:
    """
    Extract Col.RACE_NO values from the first level of a pivoted MultiIndex DataFrame.

    :param df: Pivoted DataFrame with MultiIndex columns (Col.RACE_NO, Metric)
    :param pattern: Regex pattern to match race column names
    :return: Sorted list of race numbers
    """
    first_level = df.columns.get_level_values(0)
    race_nos = [
        str(r) for r in pd.unique(first_level) if re.match(pattern, str(r))
    ]
    return sorted(race_nos)


@dataclass
class HTMLRaceResultsExporter(Exporter):
    template_dir: Path = field(
        default_factory=lambda: Path(__file__).parent / "html_templates")
    filename: str = "results.html"
    env: Environment = field(init=False)

    def __post_init__(self):
        super().__post_init__()  # ensure output_dir exists
        self.env = Environment(loader=FileSystemLoader(self.template_dir))

    def export_division(
        self,
        series: Series,
        series_view_name: str,
        df_display: pd.DataFrame,
        table_key: str = "scratch_points",
        is_copy_to_excel: bool = False,
    ) -> Path:
        """Render series results to HTML and return the output path.
        :param series:
        :param table_key: determines table columns
        :param is_copy_to_excel: True then save diagnostic copy of html table.
        :returns: path to output file
        """
        # (find-file "./html_templates/series_race_results-template.html")
        template: Template = self.env.get_template(
            "series_race_results-template.html")
        datetime_signature = datetime.now().astimezone()
        fleet: FleetType = HTML_TABLES[table_key].fleet
        html_head_extra = html_provenance(__distribution_name__)
        # --------------------------------------------------------------
        logger.debug(f'filename \t= {series_view_name}_{self.filename}')
        # --------------------------------------------------------------
        table_spec = HTML_TABLES[table_key]
        # df_display = self.build_canonical_display_frame(series, table_spec)
        # with pd.option_context("display.max_rows", 10, "display.max_columns", None, "display.width", 0, "display.max_colwidth", None, "display.precision", 3, "display.expand_frame_repr", False): # yapf: disable
        #     logger.debug(f'df_display \t= \n{df_display}')
        # logger.warning('FIXME: Remove PDB!')
        # import pdb; pdb.set_trace()  #### FIXME PDB #### yapf: disable

        _, styler = self.rename_and_build_styler(
            df_display,
            table_spec,
            is_discard_brackets=True,
            table_attributes='class="series-race-results"')
        html_table = styler.to_html()
        # ==============================================================
        # FIXME: This belongs in "series_race_results-template.html"
        # Thicker column line between Race headings. BUT THIS TRASHES DISCARD STYLES!!
        # styler.set_table_styles([
        #     {
        #         "selector": "thead tr:first-child th:not(:last-child)",
        #         "props": [("border-right", "2px solid black")]
        #     }
        # ])
        # CSS class specific to this template and HTMLRaceResultsExporter:

        # ==============================================================
        if is_copy_to_excel:
            df_display = df_display.copy()  # don't trash styler.
            path_temp: Path = self._path(f"{series_view_name}_{self.filename}")
            tmp_path = path_temp.with_name(f"z{path_temp.stem}-tmp.xlsx")
            # Must convert to object before making blanks:
            df_display = df_display.astype(object).fillna("")
            # Tidy ALL times prior to display:
            df_display = df_display.map(format_time)
            _, s = self.rename_and_build_styler(df_display, table_spec)
            s.to_excel(tmp_path, engine="openpyxl")
            logger.debug(f'"{tmp_path}" created!')
        # ==============================================================
        # Change any empty event values to None which will render as empty.
        event_row0 = series.event.df_raw.iloc[0]
        event_row0_display = {
            col: (None if pd.isna(event_row0[col]) else event_row0[col])
            for col in series.event.df_raw.columns
        }
        # --------------------------------------------------------------
        scoring_codes: list = sorted(
            series.races.scratch.df_core[Col.SCORING_CODE].dropna().unique())
        table_spec.footnote.add("Discarded results are shown in brackets.")
        table_spec.footnote.add_score_code_help(scoring_codes, line_limit=0)

        html: str = template.render(
            event_title=event_row0_display[Col.EVENT_TITLE],
            event_subtitle=event_row0_display[Col.EVENT_SUBTITLE],
            event_venue=event_row0_display[Col.EVENT_VENUE],
            processed_date=datetime_signature.isoformat(),
            created_date=datetime_signature.strftime(
                "Generated on %d %b %Y at %H:%M (%Z)."),
            html_head_extra=html_head_extra,
            fleet="Scratch" if fleet == FleetType.SCRATCH else "Handicap",
            table=html_table,
            footnote=table_spec.footnote.render(),
            # + "* Discarded results are shown in brackets.\n"
            # + ("* HER means Handicap Establishment Race. Race(s) used to calculate a valid handicap; awarded maximum points and typically discarded.\n" if fleet is FleetType.HANDICAP else "")
            # # + "* NC means Not Counted and is treated like DNC.  Raced but not included in this series calculation."
        )
        # --------------------------------------------------------------
        path: Path = self._path(f"{series_view_name}_{self.filename}")
        path.write_text(html, encoding="utf-8")
        # ==============================================================
        return path

    def export(
        self,
        series: Series,
        table_key: str = "scratch_points",
        is_copy_to_excel: bool = False,
    ) -> None:
        """Render series results to HTML and return the output path.
        :param series:
        :param table_key: determines table columns
        :param is_copy_to_excel: True then save diagnostic copy of html table.
        :returns: path to output file
        """
        # (find-file "./html_templates/series_race_results-template.html")
        # --------------------------------------------------------------
        table_spec = HTML_TABLES[table_key]
        fleet=table_spec.fleet
        series_views: list[SeriesView] = build_series_views(series, fleet)
        for series_view in series_views:
            df_display = series_view.build_canonical_display_frame(
                                                          table_spec=table_spec)
            path = self.export_division(series, series_view.name,
                                        df_display, table_key, is_copy_to_excel)
        return

    def build_canonical_display_frame_OLD(self, series: Series,
                            table_spec: HtmlTableSpec) -> pd.DataFrame:
        """
        Series results for boats (not groups)
        Assemble full regatta-style DataFrame formatted table with metadata, race data,
        and summary columns.
        NOTE: Columns keep canoncial names.
          No renaming of columns here!
          No formatting.
        :param series: 
        :param table_spec: Specification for this table.
        :returns: display DataFrame with canonical column names.
        """
        fleet = table_spec.fleet

        df_scores, df_races = self.score_DEPRECATED(series, fleet)
        # from ..utils import FleetType
        # if table_spec.fleet == FleetType.HANDICAP:
        #     with pd.option_context("display.max_rows", None, "display.max_columns", None, "display.width", 0, "display.max_colwidth", None, "display.precision", 3, "display.expand_frame_repr", False): # yapf: disable
        #         logger.debug(f'df_races  \t= \n{df_races}')
        #         logger.debug(f'df_scores \t= \n{df_scores}')
        # ==============================================================
        # RESHAPE
        # --------------------------------------------------------------
        # NOTE: Column order matches table_spec.XXXX_columns order!
        # Identify per-race data columns (exclude index levels)
        # --------------------------------------------------------------
        df_competitors = series.df_competitors.copy()
        df_races = df_races.copy()
        # Only display registered competitors:
        df_registered = df_competitors.loc[df_competitors[
            Col.REGISTERED]].copy()
        # --------------------------------------------------------------
        df_display = self.build_competitors_races_frame(
            df_registered, df_races, table_spec)

        # ==============================================================
        # Add series summary columns from df_scores
        rank_scores_col = canonical(SemanticCol.RANK_SERIES, fleet=fleet)
        rank_colspec = html_colspec(SemanticCol.RANK_SERIES, fleet=fleet)
        rank_col = (rank_colspec.group, rank_colspec.display_name)

        # Create a Rank column on far left:
        if rank_scores_col in df_scores.columns:
            df_display.insert(
                0,              # LHS
                rank_col,
                df_scores[rank_scores_col],  # type: ignore
            )

        points_net_scores_col = canonical(SemanticCol.POINTS_SERIES_NET, fleet=fleet)
        points_colspec = html_colspec(SemanticCol.POINTS_SERIES_NET, fleet=fleet)
        points_col = (points_colspec.group, points_colspec.display_name)
        if points_net_scores_col in df_scores.columns:
            df_display.insert(
                len(df_display.columns),  # RHS.
                points_col,
                df_scores[points_net_scores_col],  # type: ignore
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

    def rename_and_build_styler(
        self,  # pyright: ignore 
        df: pd.DataFrame,
        table_spec: HtmlTableSpec,
        axis: Literal["columns", "rows"] = "columns", # unused
        table_attributes: str | None = None,
        is_discard_brackets=True,
    ) -> tuple[pd.DataFrame, Styler]:
        """
        Rename the ``df``Frame columns for display and 
        build a Pandas Styler for a display DataFrame.
        We must rename columns here.  You can't rename styled columns.
        :param df: 
        :param table_spec: 
        :param axis: Whether main labels are "columns", e.g. Race results or "rows" e.g. Race analytics.
        :param is_discard_brackets: if True add real brackets to discard columns which are objects or sting types (not timedeltas)
        :returns: df_display and styler
        """
        # --------------------------------------------------------------
        # Get styler with renamed columns:
        ctx = StylerContext.from_raw_df_renamed(
            df,
            table_spec,
            axis="columns",
            is_discard_brackets=is_discard_brackets)
        apply_formatters(ctx)
        apply_discards(ctx)
        apply_race_positions(ctx)
        ctx.finalise()
        if table_attributes:
            ctx.styler.set_table_attributes(table_attributes)
        return ctx.df, ctx.styler
