import logging
import sys
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path

import numpy as np
import pandas as pd
from fair_sail_racing import __distribution_name__
from jinja2 import Environment, FileSystemLoader, Template

from ...columns.column_spec import COLUMN_SPECS
from ...series import Series
from ...utils import FleetType, format_time
from .base import Exporter
from .html_tables import HTML_TABLES, Col, HtmlTableSpec, html_provenance
from ..series_view import DivisionInfo, SeriesView, build_series_views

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
class HTMLRaceAnalyticsExporter(Exporter):
    template_dir: Path = field(
        default_factory=lambda: Path(__file__).parent / "html_templates")
    filename: str = "series_analytics.html"
    env: Environment = field(init=False)

    def __post_init__(self):
        super().__post_init__()  # ensure output_dir exists
        self.env = Environment(loader=FileSystemLoader(self.template_dir))

    def export(
        self,
        series: Series,
        table_key: str,
        is_copy_to_excel: bool = False,
    ) -> Path:
        """Render analytic results to HTML and return the output path.
        :param series:
        :param table_key: determines table choice
        :param is_copy_to_excel: True then save Excel diagnostic copy of html table.
        :returns: path to output file
        """
        # --------------------------------------------------------------
        logger.debug(f'######### Exporter: table_key \t= {table_key}') # yapf: disable
        table_spec = HTML_TABLES[table_key]
        fleet = table_spec.fleet
        # xx = series.
        series_views: list[SeriesView] = build_series_views(series, fleet)
        df_display = series_views[0].build_race_stats_frame(
            table_spec=table_spec)

        # (find-file "./html_templates/series_race_analytics-template.html")
        template: Template = self.env.get_template(
            "series_race_analytics-template.html")
        datetime_signature = datetime.now().astimezone()
        fleet: FleetType = HTML_TABLES[table_key].fleet
        html_head_extra = html_provenance(__distribution_name__)
        # --------------------------------------------------------------
        _, styler = self.rename_and_build_styler(
            df_display,
            table_spec,
            axis="rows",
            table_attributes='class="series-race-analytics"')
        html_table = styler.to_html()
        # ==============================================================
        if is_copy_to_excel:
            df_display = df_display.copy()  # don't trash styler.
            path_temp: Path = self._path(f"{self.filename}")
            tmp_path = path_temp.with_name(f"z{path_temp.stem}-tmp.xlsx")
            # df_display = df_display.astype(object).fillna("")
            df_display = df_display.fillna("")
            # Tidy ALL times prior to display:
            df_display = df_display.map(format_time)
            _, s = self.rename_and_build_styler(df_display,
                                                table_spec,
                                                axis="rows")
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
        html: str = template.render(
            event_title=event_row0_display[Col.EVENT_TITLE],
            event_subtitle=event_row0_display[Col.EVENT_SUBTITLE],
            event_venue=event_row0_display[Col.EVENT_VENUE],
            processed_date=datetime_signature.isoformat(),
            created_date=datetime_signature.strftime(
                "Generated on %d %b %Y at %H:%M (%Z)."),
            html_head_extra=html_head_extra,
            table=html_table,
            footnote=table_spec.footnote.render(),
        )
        # --------------------------------------------------------------
        path: Path = self._path(f"{self.filename}")
        path.write_text(html, encoding="utf-8")
        # ==============================================================
        return path

    def build_race_level_display_frame_OLD(
            self, series: Series, table_spec: HtmlTableSpec) -> pd.DataFrame:
        """
        Race-level results common to all competitors.
        No formatting or renaming.
        :param series: 
        :param table_spec: Specification for this table.
        :returns: display DataFrame with display column names.
        """
        # These property assignments trigger cached calculations:
        # scratch_scores = series.series_scores_scratch
        # handicap_scores = series.series_scores_handicap
        df_races = series.df_races_scored
        df_races = df_races.copy()
        #
        df_display = self.build_race_stats_frame_OLD(df_races, table_spec)
        return df_display

    def build_race_stats_frame_OLD(
        self,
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

        race_rows = df_races[~df_races.index.get_level_values(Col.RACE_NO).
                             duplicated()]
        df_display_all = (
            race_rows[all_race_level_cols].droplevel(
                Col.ID)  # pyright: ignore 
            .T  # transpose
            .rename(columns=lambda r: f"R{r}"))

        with pd.option_context("display.max_rows", None, "display.max_columns", None, "display.width", 0, "display.max_colwidth", None, "display.precision", 3, "display.expand_frame_repr", False): # yapf: disable
            logger.debug(f'df_display_all \t= \n{df_display_all}')

        # Only show these rows:
        df_display = df_display_all.loc[race_cols]

        with pd.option_context("display.max_rows", None, "display.max_columns", None, "display.width", 0, "display.max_colwidth", None, "display.precision", 3, "display.expand_frame_repr", False): # yapf: disable
            logger.debug(f'df_display \t= \n{df_display}')
        return df_display
