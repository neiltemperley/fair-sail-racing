import logging
import sys
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path

import pandas as pd
from fair_sail_racing import __distribution_name__
from fair_sail_racing.schema import Col
from jinja2 import Environment, FileSystemLoader, Template

from ..specs.html_tables import HTML_TABLES, html_provenance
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
class SignOnOffSheetExporter(Exporter):
    template_dir: Path = field(default_factory=lambda: Path(__file__).parent.
                               parent / "html_templates")
    filename: str = "sign_on_off_sheet.html"
    env: Environment = field(init=False)

    def __post_init__(self):
        super().__post_init__()  # ensure output_dir exists
        self.env = Environment(loader=FileSystemLoader(self.template_dir))

    def export(
        self,
        table_key: str,
        is_copy_to_excel: bool = False,
    ) -> Path:
        """Render series results to HTML and return the output path.
        :param table_key: determines table choice
        :param is_copy_to_excel: True then save diagnostic copy of html table.
        :returns: path to output file
        """
        # (find-file "../html_templates/sign_on_off_sheet-template.html")
        template: Template = self.env.get_template(
            "sign_on_off_sheet-template.html")
        datetime_signature = datetime.now().astimezone()
        html_head_extra = html_provenance(__distribution_name__)
        logger.debug(f'######### Exporter: table_key \t= {table_key}') # yapf: disable
        # --------------------------------------------------------------
        table_spec = HTML_TABLES[table_key]
        filename = self.build_filename(self.filename_stem,
                                       table_spec.filename_core, ".html")
        series_view = SeriesView(self.series,
                                         None, None, table_spec=table_spec)  # type: ignore yapf: disable
        series_styler: SeriesStyler = series_view.sign_on_off_event(
            self.series, table_spec=table_spec)
        styler = series_styler.sign_on_off_event(
            table_attributes='class="sign-on-off-sheet"')
        html_table = styler.to_html(caption=table_spec.caption)

        # ==============================================================
        if is_copy_to_excel:
            df_display = series_styler.df
            path_temp: Path = self._path(f"{filename}")
            tmp_path = path_temp.with_name(f"z{path_temp.stem}-tmp.xlsx")
            # df_display = df_display.fillna("")
            # # Tidy ALL times prior to display:
            # df_display = df_display.map(format_time)
            # series_styler.df = df_display
            # styler = series_styler.sign_on_off_event(
            #     table_attributes='class="sign-on-off-sheet"')
            # styler.to_excel(tmp_path, engine="openpyxl")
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
            event_subtitle="Sign On/Off Sheet",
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

    # def build_view(
    #     self,
    #     series: Series,
    # ) -> SeriesStyler:
    #     df_competitors = series.df_competitors.copy()
    #     df_registered = df_competitors.loc[df_competitors[Col.REGISTERED]]
    #     # competitor_colspecs = {
    #     #     c: HTML_COLUMN_SPECS[c]
    #     #     for c in table_spec.competitor_cols if c in df_registered.columns}
    #     # registered_cols: list[str] = [c for c, _ in competitor_colspecs.items()]
    #     reg_competitor_cols = (Col.SAIL_NO, Col.BOAT_NAME, Col.HELM, Col.CREW,
    #                            Col.CLUB)
    #     signing_cols = (Col.SIGN_ON, Col.SIGN_OFF)
    #     # Safely select columns from Multi-index dataframe:
    #     df_display = df_registered.loc[:, list(reg_competitor_cols)]
    #     df_display = df_display.reset_index().drop(columns=[Col.ID])
    #     df_display["Sign On"] = ""
    #     df_display["Sign Off"] = ""

    #     # Create multi-index with nice group headers:
    #     multiindex_tuples = []
    #     for col in df_display.columns:
    #         if col in reg_competitor_cols:
    #             multiindex_tuples.append((COLUMN_SPECS[col].group, col))
    #         elif col in signing_cols:
    #             multiindex_tuples.append((COLUMN_SPECS[col].group, col))
    #         else:
    #             multiindex_tuples.append(
    #                 ("", col))  # optional, for uncategorized columns
    #     df_display.columns = pd.MultiIndex.from_tuples(
    #         multiindex_tuples, names=[Lvl.GROUP,
    #                                   Lvl.FIELD])  # DON'T ALTER THESE!

    #     # with pd.option_context("display.max_rows", 10, "display.max_columns", None, "display.width", 0, "display.max_colwidth", None, "display.precision", 3, "display.expand_frame_repr", False): # yapf: disable
    #     #     logger.debug(f'df_display  \t= \n{df_display}')
    #     # return df_display
    #     return SeriesStyler(df_display, self, label_meta=col_meta) # type: ignore
