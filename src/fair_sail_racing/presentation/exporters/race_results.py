import logging
import sys
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path

import pandas as pd
from fair_sail_racing import __distribution_name__
from fair_sail_racing.presentation.series_styler import SeriesStyler
from jinja2 import Environment, FileSystemLoader, Template

from ...columns.canonical import Col
from ...series import Series
from ...utils import FleetType, format_time
from ..series_view import SeriesView, build_series_views
from .base import Exporter
from .html_tables import HTML_TABLES, html_provenance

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
        series_styler: SeriesStyler,
        is_copy_to_excel: bool = False,
    ) -> Path:
        """Render series results to HTML and return the output path.
        :param series:
        :param table_key: determines table columns
        :param is_copy_to_excel: True then save diagnostic copy of html table.
        :returns: path to output file
        """
        series = series_styler.series_view.series
        division_info = series_styler.series_view.division_info
        table_spec = series_styler.series_view.table_spec
        fleet = series_styler.series_view.table_spec.fleet
        # --------------------------------------------------------------
        # (find-file "./html_templates/series_race_results-template.html")
        template: Template = self.env.get_template(
            "series_race_results-template.html")
        datetime_signature = datetime.now().astimezone()
        # fleet: FleetType = HTML_TABLES[table_key].fleet
        html_head_extra = html_provenance(__distribution_name__)
        # --------------------------------------------------------------
        styler = series_styler.race_results(
            is_discard_brackets=True,
            table_attributes='class="series-race-results"')

        html_table = styler.to_html(
            caption=division_info.caption)  # table caption goes here.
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
            df_display = series_styler.df.copy()  # don't trash styler.
            path_temp: Path = self._path(
                f"{division_info.filename_key}-{self.filename}")
            tmp_path = path_temp.with_name(f"z{path_temp.stem}-tmp.xlsx")
            # Must convert to object before making blanks:
            df_display = df_display.astype(object).fillna("")
            # Tidy ALL times prior to display:
            df_display = df_display.map(format_time)
            s = series_styler.race_results()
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
        scoring_codes: list = sorted(series.race_results.scratch.df_analysis[
            Col.SCORING_CODE].dropna().unique())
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
            fleet="Scratch" if fleet is FleetType.SCRATCH else "Handicap",
            table=html_table,
            footnote=table_spec.footnote.render(),
            # + "* Discarded results are shown in brackets.\n"
            # + ("* HER means Handicap Establishment Race. Race(s) used to calculate a valid handicap; awarded maximum points and typically discarded.\n" if fleet is FleetType.HANDICAP else "")
            # # + "* NC means Not Counted and is treated like DNC.  Raced but not included in this series calculation."
        )
        # --------------------------------------------------------------
        path: Path = self._path(
            f"{division_info.filename_key}-{self.filename}")
        path.write_text(html, encoding="utf-8")
        # ==============================================================
        return path

    def export(
        self,
        series: Series,
        table_key: str,
        is_copy_to_excel: bool = False,
    ) -> None:
        """Render series results to HTML and return the output path.
        :param series:
        :param table_key: determines table choice
        :param is_copy_to_excel: True then save diagnostic copy of html table.
        :returns: path to output file
        """
        # (find-file "./html_templates/series_race_results-template.html")
        # --------------------------------------------------------------
        logger.debug(f'######### Exporter: table_key \t= {table_key}') # yapf: disable
        table_spec = HTML_TABLES[table_key]
        series_views: list[SeriesView] = build_series_views(series, table_spec)
        for series_view in series_views:
            series_styler = series_view.race_results()
            path = self.export_division(series_styler, is_copy_to_excel)
        return

    # def build_styler_OLD(
    #     self,  # pyright: ignore
    #     df: pd.DataFrame,
    #     table_spec: HtmlTableSpec,
    #     axis: Literal["columns", "rows"] = "columns", # unused
    #     table_attributes: str | None = None,
    #     is_discard_brackets=True,
    # ) -> tuple[pd.DataFrame, Styler]:
    #     """
    #     Build a Pandas Styler for a display DataFrame.
    #     All renaming must be done prior to this method.
    #     You can't rename styled columns!
    #     :param df:
    #     :param table_spec:
    #     :param axis: Whether main labels are "columns", e.g. Race results or "rows" e.g. Race analytics.
    #     :param is_discard_brackets: if True add real brackets to discard columns which are objects or sting types (not timedeltas)
    #     :returns: df_display and styler
    #     """
    #     # --------------------------------------------------------------
    #     # Get styler with renamed columns:
    #     ctx = StylerContext.from_raw_df(
    #         df,
    #         table_spec,
    #         axis="columns",
    #         is_discard_brackets=is_discard_brackets)
    #     apply_formatters(ctx)
    #     apply_discards(ctx)
    #     apply_race_positions(ctx)
    #     ctx.finalise()
    #     if table_attributes:
    #         ctx.styler.set_table_attributes(table_attributes)
    #     return ctx.df, ctx.styler
