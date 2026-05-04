import logging
import sys
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path

import pandas as pd
from fair_sail_racing import __distribution_name__
from jinja2 import Environment, FileSystemLoader, Template

from ...columns.canonical import Col
from ...series import Series
from ...utils import format_time
from ..series_styler import SeriesStyler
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
class HTMLFleetMetricsEventExporter(Exporter):
    template_dir: Path = field(
        default_factory=lambda: Path(__file__).parent / "html_templates")
    filename: str = "fleet-metrics-event.html"
    env: Environment = field(init=False)

    def __post_init__(self):
        super().__post_init__()  # ensure output_dir exists
        self.env = Environment(loader=FileSystemLoader(self.template_dir))

    def export(
        self,
        series: Series,
        table_key,
        is_copy_to_excel: bool = False,
    ) -> Path:
        """Render series results to HTML and return the output path.
        :param series:
        :param is_copy_to_excel: True then save diagnostic copy of html table.
        :returns: path to output file
        """
        # (find-file "./html_templates/series_fleet_metrics-template.html")
        template: Template = self.env.get_template(
            "series_fleet_metrics-template.html")
        datetime_signature = datetime.now().astimezone()
        html_head_extra = html_provenance(__distribution_name__)
        # --------------------------------------------------------------
        table_spec = HTML_TABLES[table_key]
        logger.debug(f'table_spec \t= \n{table_spec}') # yapf: disable
        series_views: list[SeriesView] = build_series_views(series, table_spec)
        logger.warning('FIXME: Tmp Kludge...')
        series_view = series_views[0]
        series_stylers: SeriesStyler = series_view.fleet_metrics_event(
            table_spec=table_spec)
        styler = series_stylers.fleet_metrics_event(
            table_attributes='class="fleet-metrics-event"')
        html_table = styler.to_html(caption="Fleet Metrics")
        # ==============================================================
        if is_copy_to_excel:
            df_display = series_stylers.df
            path_temp: Path = self._path(f"{self.filename}")
            tmp_path = path_temp.with_name(f"z{path_temp.stem}-tmp.xlsx")
            # df_display = df_display.astype(object).fillna("")
            df_display = df_display.fillna("")
            # Tidy ALL times prior to display:
            df_display = df_display.map(format_time)
            series_stylers.df = df_display
            styler = series_stylers.fleet_metrics_by_race(
                table_attributes='class="fleet-metrics-event"')
            styler.to_excel(tmp_path, engine="openpyxl")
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

    # def build_series_display_frame(self, series: Series,
    #                                table_spec: HtmlTableSpec) -> pd.DataFrame:
    #     """
    #     Series results for boats (not groups)
    #     Assemble full regatta-style DataFrame formatted table with metadata, race data,
    #     and summary columns.
    #     NOTE: Changes from canonical to display names for all columns!!!
    #     No formatting.
    #     :param series:
    #     :param table_spec: Specification for this table.
    #     :returns: display DataFrame with display column names.
    #     """
    #     # These property assignments trigger calculations:
    #     scratch_scores = series.results.scratch
    #     handicap_scores = series.results.handicap
    #     df_races = series.df_races_scored
    #     #
    #     df_competitors = series.df_competitors.copy()
    #     df_races = df_races.copy()
    #     df_registered = df_competitors.loc[df_competitors[
    #         Col.REGISTERED]].copy()
    #     # --------------------------------------------------------------
    #     # with pd.option_context("display.max_rows", None, "display.max_columns", None, "display.width", 0, "display.max_colwidth", None, "display.precision", 3, "display.expand_frame_repr", False): # yapf: disable
    #     #     logger.debug(f'df_races \t= \n{df_races}')
    #     series_cols = [Col.HANDICAP_POST_SERIES]
    #     series_cols: list[str] = [
    #         c for c in series_cols if c in series.df_table_series.columns
    #     ]

    #     df_display = self.build_competitors_series_frame(
    #         df_registered, df_races, series.df_table_performance, table_spec)

    #     # df_summary = df_races.groupby(level=Col.ID)[races_cols].first()
    #     # with pd.option_context("display.max_rows", 10, "display.max_columns", None, "display.width", 0, "display.max_colwidth", None, "display.precision", 3, "display.expand_frame_repr", False): # yapf: disable
    #     #     logger.debug(f'series.df_series \t= \n{series.df_table_series}')
    #     # df_s = series.df_table_series[series_cols]
    #     # with pd.option_context("display.max_rows", 10, "display.max_columns", None, "display.width", 0, "display.max_colwidth", None, "display.precision", 3, "display.expand_frame_repr", False): # yapf: disable
    #     #     logger.debug(f'df_s \t= \n{df_s}')
    #     # logger.warning('FIXME: Remove PDB!')
    #     # import pdb; pdb.set_trace()  #### FIXME PDB #### yapf: disable

    #     # df_meta = df_registered.loc[:, competitor_cols]
    #     # assert df_meta.index.is_unique
    #     # assert df_summary.index.is_unique
    #     # df_display = df_meta.join(df_summary, how="left").join(df_s)
    #     # with pd.option_context("display.max_rows", None, "display.max_columns", None, "display.width", 0, "display.max_colwidth", None, "display.precision", 3, "display.expand_frame_repr", False): # yapf: disable
    #     #     logger.debug(f'df_display \t= \n{df_display}')
    #     # ==============================================================
    #     group = COLUMN_SPECS[Col.HANDICAP_POST_SERIES].group
    #     df_display = df_display.sort_values(by=(group, Col.HANDICAP_POST_SERIES), ascending=[False], na_position='last')

    #     # # Add series summary columns from df_scores
    #     # rank_colspec = html_colspec(Col.RANK)
    #     # rank_col = (rank_colspec.group, rank_colspec.label)

    #     # if Col.RANK.value in df_scores.columns:
    #     #     df_display.insert(
    #     #         0,
    #     #         rank_col,
    #     #         df_scores[Col.RANK],  # type: ignore
    #     #     )
    #     # #  col_net_points = resolve_col(SemanticCol.NET_POINTS, fleet=fleet)
    #     # col_net_points = canonical(SemanticCol.NET_POINTS, fleet=fleet)
    #     # points_colspec = html_colspec(SemanticCol.NET_POINTS, fleet=fleet)
    #     # points_col = (points_colspec.group, points_colspec.label)
    #     # if col_net_points in df_scores.columns:
    #     #     df_display.insert(
    #     #         len(df_display.columns), # RHS.
    #     #         points_col,
    #     #         df_scores[col_net_points],  # type: ignore
    #     #     )

    #     # # Sort by rank if available
    #     # if rank_col in df_display.columns:
    #     #     df_display = df_display.sort_values(rank_col)

    #     # --------------------------------------------------------------
    #     # with pd.option_context("display.max_rows", 10, "display.max_columns", None, "display.width", 0, "display.max_colwidth", None, "display.precision", 3, "display.expand_frame_repr", False): # yapf: disable
    #     #     logger.debug(f'df_display  \t= \n{df_display }')
    #     # logger.debug(f'df_display .types \t= \n{df_display .dtypes}') # or df.dtypes["A"]

    #     return df_display


    # def build_competitors_series_frame(self,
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
    #         c: COLUMN_SPECS[c]
    #         for c in (table_spec.competitor_cols or [])
    #         if c in df_competitors.columns
    #     }
    #     race_colspecs = {
    #         c: COLUMN_SPECS[c]
    #         for c in (table_spec.race_cols or []) if c in df_races.columns
    #     }
    #     series_colspecs = {
    #         c: COLUMN_SPECS[c]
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
    #     df_summary.columns = pd.MultiIndex.from_product([[Col.GROUP_RACE],
    #                                                      df_summary.columns])
    #     df_meta_series.columns = pd.MultiIndex.from_product([[Col.GROUP_SERIES],
    #                                                          df_meta_series.columns
    #                                                          ])
    #     df_meta_competitor.columns = pd.MultiIndex.from_product(
    #         [[Col.GROUP_COMPETITOR], df_meta_competitor.columns])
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
