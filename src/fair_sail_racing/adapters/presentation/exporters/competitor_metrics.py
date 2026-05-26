import logging
import sys
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path

import pandas as pd
from fair_sail_racing import __distribution_name__
from jinja2 import Environment, FileSystemLoader, Template

from ..specs.html_tables import HTML_TABLES, Col, html_provenance
from ..styling.series_styler import SeriesStyler
from ..views.series_view import SeriesView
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
class HTMLCompetitorMetricsEventExporter(Exporter):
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
    ) -> Path:
        """Render competitor event metrics to HTML and return the output path.
        :param table_key: determines table choice
        :param is_copy_to_excel: True then save Excel diagnostic copy of html table.
        :returns: path to output file
        """
        # --------------------------------------------------------------
        # (find-file "../html_templates/competitor_metrics_event-template.html")
        template: Template = self.env.get_template(
            "competitor_metrics_event-template.html")
        datetime_signature = datetime.now().astimezone()
        html_head_extra = html_provenance(__distribution_name__)
        logger.debug(f'######### Exporter: table_key \t= {table_key}') # yapf: disable
        # --------------------------------------------------------------
        table_spec = HTML_TABLES[table_key]
        filename = self.build_filename(self.filename_stem,
                                       table_spec.filename_core, ".html")
        series_view = SeriesView(self.series, None, None, None, table_spec=table_spec) # type: ignore # yapf: disable

        series_styler: "SeriesStyler" = series_view.competitors_metrics_event(
            table_spec=table_spec)
        styler = series_styler.competitor_metrics_event(
            table_attributes='class="competitor-metrics-event"')
        html_table = styler.to_html(caption="Competitor Metrics")
        # ==============================================================
        if is_copy_to_excel:
            df_display = series_styler.df
            path_temp: Path = self._path(f"{filename}")
            tmp_path = path_temp.with_name(f"z{path_temp.stem}-tmp.xlsx")
            # # df_display = df_display.astype(object).fillna("")
            # df_display = df_display.fillna("")
            # # Tidy ALL times prior to display:
            # df_display = df_display.map(format_time)
            # series_styler.df = df_display
            # styler = series_styler.competitor_metrics_event()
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
