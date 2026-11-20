# Copyright (c) 2025-2026 Neil Temperley
# SPDX-License-Identifier: MIT
# See the LICENSE file in the project root for full license text.
# https://github.com/neiltemperley/fair-sail-racing

import logging
import sys
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path

import pandas as pd
from fair_sail_racing import __distribution_name__
from fair_sail_racing.annotations import NoteType
from fair_sail_racing.schema import Col
from fair_sail_racing.utils import FleetType
from jinja2 import Environment, FileSystemLoader, Template

from ..specs.html_tables import HTML_TABLES, html_provenance
from ..styling.series_styler import SeriesStyler
from ..views.series_view import SeriesTeamView
from .base import Exporter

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
class HTMLTeamRaceResultsExporter(Exporter):
    template_dir: Path = field(default_factory=lambda: Path(__file__).parent.
                               parent / "html_templates")
    env: Environment = field(init=False)

    def __post_init__(self):
        super().__post_init__()  # ensure output_dir exists
        self.env = Environment(loader=FileSystemLoader(self.template_dir))

    def export(
        self,
        table_key: str,
        is_copy_to_excel: bool = False,
    ) -> Path | None:
        """Render series results to HTML and return the output path.
        :param table_key: determines table columns
        :param is_copy_to_excel: True then save diagnostic copy of html table.
        :returns: path to output file
        """
        # logger.debug(f'######### Exporter: table_key \t= {table_key}') # yapf: disable
        if self.series.competitor_data.df_teams.empty:
            logger.debug(f'{table_key}: NO TEAMS to display!!!!') # yapf: disable
            return None

        # (find-file "../html_templates/series_race_results-template.html")
        template: Template = self.env.get_template(
            "series_race_results-template.html")
        datetime_signature = datetime.now().astimezone()
        html_head_extra = html_provenance(__distribution_name__)
        # --------------------------------------------------------------
        table_spec = HTML_TABLES[table_key]
        fleet = table_spec.fleet
        if fleet is FleetType.HANDICAP:
            table_spec.table_notes.extend(self.series.race_results.handicap.team_notes)
        else:
            table_spec.table_notes.extend(self.series.race_results.scratch.team_notes)
            table_spec.table_notes.add("Discarded results are shown in brackets.",
                                       note_type=NoteType.INFO_LEVEL1)
        filename = self.build_filename(self.filename_stem,
                                       table_spec.filename_core, ".html")

        series_results = (self.series.team_series_results.handicap
                          if table_spec.fleet is FleetType.HANDICAP else
                          self.series.team_series_results.scratch)
        # --------------------------------------------------------------
        series_view = SeriesTeamView(
            series=self.series,
            df_races_scored=series_results.final.df_races_scored,
            df_series_scores=series_results.final.df_series_scores,
            table_spec=table_spec,
        )
        series_styler: SeriesStyler = series_view.race_results()
        styler = series_styler.race_results(
            table_attributes='class="series-race-results"')
        html_table = styler.to_html(caption=table_spec.caption)

        # ==============================================================
        if is_copy_to_excel:
            df_display = series_styler.df.copy()  # don't trash styler.
            path_temp: Path = self._path(f"{filename}")
            tmp_path = path_temp.with_name(f"z{path_temp.stem}-tmp.xlsx")
            # # df_display = df_display.astype(object).fillna("")
            # df_display = df_display.fillna("")
            # # Tidy ALL times prior to display:
            # df_display = df_display.map(format_time)
            # series_styler.df = df_display
            # styler = series_styler.fleet_metrics_by_race(
            #     table_attributes='class="fleet-metrics-by-race"')
            df_display.to_excel(tmp_path, engine="openpyxl")
            logger.debug(f'"{tmp_path}" created!')
            # ==============================================================
            # Change any empty event values to None which will render as empty.
        event_row0 = self.series.event.df_raw.iloc[0]
        event_row0_display = {
            col: (None if pd.isna(event_row0[col]) else event_row0[col])
            for col in self.series.event.df_raw.columns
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
            footnote=table_spec.table_notes.render(),
            filename="&nbsp; Filename: " + filename,
        )
        # --------------------------------------------------------------
        path: Path = self._path(f"{filename}")
        path.write_text(html, encoding="utf-8")
        logger.info(f'✅ Table written to "{path}".')
        # ==============================================================
        return path
