import logging
import sys
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path

import numpy as np
import pandas as pd
from fair_sail_racing import __distribution_name__
from jinja2 import Environment, FileSystemLoader, Template

from ..columns.html import HTML_COLUMN_SPECS
from ..series import Series
from ..utils import format_time
from .base import Exporter
from .html_tables import HTML_TABLES, Col, html_provenance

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
    template_dir: Path = field(
        default_factory=lambda: Path(__file__).parent / "html_templates")
    filename: str = "sign_on_off_sheet.html"
    env: Environment = field(init=False)

    def __post_init__(self):
        super().__post_init__()  # ensure output_dir exists
        self.env = Environment(loader=FileSystemLoader(self.template_dir))

    def export(
        self,
        series: Series,
        table_key: str = "sign_on_off_sheet",
        is_copy_to_excel: bool = False,
    ) -> Path:
        """Render series results to HTML and return the output path.
        :param series:
        :param is_copy_to_excel: True then save diagnostic copy of html table.
        :returns: path to output file
        """
        # (find-file "./html_templates/sign_on_off_sheet-template.html")
        template: Template = self.env.get_template(
            "sign_on_off_sheet-template.html")
        datetime_signature = datetime.now().astimezone()
        html_head_extra = html_provenance(__distribution_name__)
        # --------------------------------------------------------------
        table_spec = HTML_TABLES[table_key]
        df_display = self.build_display_frame(series)
        _, styler = self.rename_and_build_styler(
            df_display,
            table_spec,
            axis="columns",
            table_attributes='class="sign-on-off-sheet"')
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
                                                axis="columns")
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
            # series=series,
            event_title=event_row0_display[Col.EVENT_TITLE],
            event_subtitle="Sign On/Off Sheet",
            event_venue=event_row0_display[Col.EVENT_VENUE],
            processed_date=datetime_signature.isoformat(),
            created_date=datetime_signature.strftime(
                "Generated on %d %b %Y at %H:%M (%Z)."),
            html_head_extra=html_head_extra,
            table=html_table,
            footnote="",  # (table_spec.footnote if table_spec.footnote else "")
            # + "* Discarded results are shown in brackets.\n"
            # + ("* HER means Handicap Establishment Race. Race(s) used to calculate a valid handicap; awarded maximum points and typically discarded.\n" if fleet is FleetType.HANDICAP else "")
            # + "* NC means Not Counted and is treated like DNC.  Raced but not included in this series calculation."
        )
        # --------------------------------------------------------------
        path: Path = self._path(f"{self.filename}")
        path.write_text(html, encoding="utf-8")
        # ==============================================================
        return path

    def build_display_frame(
        self,
        series: Series,
    ) -> pd.DataFrame:
        df_competitors = series.df_competitors.copy()
        df_registered = df_competitors.loc[df_competitors[Col.REGISTERED]]
        # competitor_colspecs = {
        #     c: HTML_COLUMN_SPECS[c]
        #     for c in table_spec.competitor_cols if c in df_registered.columns}
        # registered_cols: list[str] = [c for c, _ in competitor_colspecs.items()]
        reg_competitor_cols = (Col.SAIL_NO, Col.BOAT_NAME, Col.HELM, Col.CREW,
                               Col.CLUB)
        competitor_group = HTML_COLUMN_SPECS[Col.BOAT_NAME].group
        signing_cols = (Col.SIGN_ON, Col.SIGN_OFF)
        signing_group = HTML_COLUMN_SPECS[Col.SIGN_ON].group
        # Safely select columns from Multi-index dataframe:
        df_display = df_registered.loc[:, list(reg_competitor_cols)]
        df_display = df_display.reset_index().drop(columns=[Col.ID])
        df_display["Sign On"] = ""
        df_display["Sign Off"] = ""

        # Create multi-index with nice group headers:
        multiindex_tuples = []
        for col in df_display.columns:
            if col in reg_competitor_cols:
                multiindex_tuples.append((competitor_group, col))
            elif col in signing_cols:
                multiindex_tuples.append((signing_group, col))
            else:
                multiindex_tuples.append(
                    ("", col))  # optional, for uncategorized columns
        df_display.columns = pd.MultiIndex.from_tuples(
            multiindex_tuples, names=["Group", "Field"])  # DON'T ALTER THESE!

        # with pd.option_context("display.max_rows", 10, "display.max_columns", None, "display.width", 0, "display.max_colwidth", None, "display.precision", 3, "display.expand_frame_repr", False): # yapf: disable
        #     logger.debug(f'df_display  \t= \n{df_display}')
        return df_display
