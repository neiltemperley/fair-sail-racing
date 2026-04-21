import logging
import sys
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Literal

import pandas as pd
from fair_sail_racing import __distribution_name__
from jinja2 import Environment, FileSystemLoader, Template
from pandas.io.formats.style import Styler

from ..series import Series
from ..utils import FleetType, format_time
from .base import Exporter
from .html_tables import HTML_TABLES, Col, HtmlTableSpec, html_provenance
from .series_view import DivisionInfo, SeriesView, build_series_views
from .styling.context import StylerContext
from .styling.rules import (apply_discards, apply_formatters,
                            apply_race_positions)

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


# def get_race_nos(df: pd.DataFrame, pattern: str = r"^R\d+$") -> list[str]:
#     """
#     Extract Col.RACE_NO values from the first level of a pivoted MultiIndex DataFrame.

#     :param df: Pivoted DataFrame with MultiIndex columns (Col.RACE_NO, Metric)
#     :param pattern: Regex pattern to match race column names
#     :return: Sorted list of race numbers
#     """
#     first_level = df.columns.get_level_values(0)
#     race_nos = [
#         str(r) for r in pd.unique(first_level) if re.match(pattern, str(r))
#     ]
#     return sorted(race_nos)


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
        division_info: DivisionInfo,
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
        table_spec = HTML_TABLES[table_key]
        # df_display = self.build_canonical_display_frame(series, table_spec)
        # with pd.option_context("display.max_rows", 10, "display.max_columns", None, "display.width", 0, "display.max_colwidth", None, "display.precision", 3, "display.expand_frame_repr", False): # yapf: disable
        #     logger.debug(f'df_display \t= \n{df_display}')
        # logger.warning('FIXME: Remove PDB!')
        # import pdb; pdb.set_trace()  #### FIXME PDB #### yapf: disable

        _, styler = self.build_styler(
            df_display,
            table_spec,
            is_discard_brackets=True,
            table_attributes='class="series-race-results"')

        html_table = styler.to_html(caption=division_info.caption) # table caption goes here.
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
            path_temp: Path = self._path(f"{division_info.filename_key}-{self.filename}")
            tmp_path = path_temp.with_name(f"z{path_temp.stem}-tmp.xlsx")
            # Must convert to object before making blanks:
            df_display = df_display.astype(object).fillna("")
            # Tidy ALL times prior to display:
            df_display = df_display.map(format_time)
            _, s = self.build_styler(df_display, table_spec)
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
            fleet="Scratch" if fleet is FleetType.SCRATCH else "Handicap",
            table=html_table,
            footnote=table_spec.footnote.render(),
            # + "* Discarded results are shown in brackets.\n"
            # + ("* HER means Handicap Establishment Race. Race(s) used to calculate a valid handicap; awarded maximum points and typically discarded.\n" if fleet is FleetType.HANDICAP else "")
            # # + "* NC means Not Counted and is treated like DNC.  Raced but not included in this series calculation."
        )
        # --------------------------------------------------------------
        path: Path = self._path(f"{division_info.filename_key}-{self.filename}")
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
        logger.debug(f'######### Exporter: table_key \t= {table_key}') # yapf: disable
        table_spec = HTML_TABLES[table_key]
        fleet=table_spec.fleet
        series_views: list[SeriesView] = build_series_views(series, fleet)
        for series_view in series_views:
            df_display = series_view.build_canonical_display_frame(
                                                          table_spec=table_spec)
            path = self.export_division(series, series_view.division_info,
                                        df_display, table_key, is_copy_to_excel)
        return


    def build_styler(
        self,  # pyright: ignore 
        df: pd.DataFrame,
        table_spec: HtmlTableSpec,
        axis: Literal["columns", "rows"] = "columns", # unused
        table_attributes: str | None = None,
        is_discard_brackets=True,
    ) -> tuple[pd.DataFrame, Styler]:
        """
        Build a Pandas Styler for a display DataFrame.
        All renaming must be done prior to this method.
        You can't rename styled columns!
        :param df: 
        :param table_spec: 
        :param axis: Whether main labels are "columns", e.g. Race results or "rows" e.g. Race analytics.
        :param is_discard_brackets: if True add real brackets to discard columns which are objects or sting types (not timedeltas)
        :returns: df_display and styler
        """
        # --------------------------------------------------------------
        # Get styler with renamed columns:
        ctx = StylerContext.from_raw_df(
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
