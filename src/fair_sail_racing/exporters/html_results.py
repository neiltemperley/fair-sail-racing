import logging
import re
import sys
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Mapping

import numpy as np
import pandas as pd
from fair_sail_racing import __distribution_name__
from jinja2 import Environment, FileSystemLoader, Template
from pandas import DataFrame
from pandas.io.formats.style import Styler

from ..columns.html import (HTML_COLUMN_SPECS, ColumnSpec, html_colspec,
                            rename_canonical_to_display)
from ..columns.semantic import SemanticCol, canonical
from ..series import Series
from ..utils import FleetType, format_time
from .base import Exporter
from .html_tables import (HTML_TABLES, TABLE_STYLES, Col, HtmlResultTableSpec,
                          apply_column_kinds, html_provenance, match_labels,
                          rename_and_build_styler)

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
RACE_PATTERN = r"^(R|Race )\d+"  # Matches "R1", "R2", "Race 1", etc.


def _format_race_label(race, race_name_map):
    """Used to rename race columns for display.
    :param race: 
    :param race_name_map: 
    :returns: 

    """
    label = f"R{race}"
    name = race_name_map.get(race)
    return f"{label}<br>{name}" if name else label


def build_race_stats_frame(
    df_races: pd.DataFrame,
    table_spec: HtmlResultTableSpec,
) -> pd.DataFrame:
    """
    :param df_races:
    :param race_colspecs: Columns to display
    :returns: Multi-index results frame with competitors and races ready for styling.

    """
    race_cols = [c for c in table_spec.race_cols if c in df_races.columns]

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
        race_rows[all_race_level_cols].droplevel(Col.ID)  #
        .T  # transpose
        .rename(columns=lambda r: f"R{r}"))

    with pd.option_context("display.max_rows", None, "display.max_columns", None, "display.width", 0, "display.max_colwidth", None, "display.precision", 3, "display.expand_frame_repr", False): # yapf: disable
        logger.debug(f'df_display_all \t= \n{df_display_all}')

    # Only show these rows:
    df_display = df_display_all.loc[race_cols]

    with pd.option_context("display.max_rows", None, "display.max_columns", None, "display.width", 0, "display.max_colwidth", None, "display.precision", 3, "display.expand_frame_repr", False): # yapf: disable
        logger.debug(f'df_display \t= \n{df_display}')
    return df_display


def build_competitors_series_frame(
    df_competitors: pd.DataFrame,
    df_races: pd.DataFrame,
    df_series: pd.DataFrame,
    table_spec: HtmlResultTableSpec,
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
        c: HTML_COLUMN_SPECS[c]
        for c in table_spec.competitor_cols if c in df_competitors.columns
    }
    race_colspecs = {
        c: HTML_COLUMN_SPECS[c]
        for c in table_spec.race_cols if c in df_races.columns
    }
    series_colspecs = {
        c: HTML_COLUMN_SPECS[c]
        for c in table_spec.series_cols if c in df_series.columns
    } if table_spec.series_cols else {}

    df_competitors = df_competitors.copy()  # don't trash competitors
    competitor_cols: list[str] = [c for c, _ in competitor_colspecs.items()]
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
    df_summary.columns = pd.MultiIndex.from_product([[Col.RACE_GROUP],
                                                     df_summary.columns])
    df_meta_series.columns = pd.MultiIndex.from_product([[Col.SERIES_GROUP],
                                                         df_meta_series.columns
                                                         ])
    df_meta_competitor.columns = pd.MultiIndex.from_product(
        [[Col.COMPETITOR_GROUP], df_meta_competitor.columns])
    # --------------------------------------------------------------
    assert df_meta_competitor.index.is_unique, "Non unique index before join."
    assert df_summary.index.is_unique, "Non unique index before join."
    assert df_meta_series.index.is_unique, "Non unique index before join."

    df_display = pd.DataFrame(
        df_meta_competitor.join(df_summary, how="left").join(df_meta_series))
    # Label the indexes for diagnostics:
    df_display.columns.names = ["Group", "Field"]
    # --------------------------------------------------------------
    # with pd.option_context("display.max_rows", None, "display.max_columns", None, "display.width", 0, "display.max_colwidth", None, "display.precision", 3, "display.expand_frame_repr", False): # yapf: disable
    #     logger.debug(f'df_display \t= \n{df_display}')
    #     logger.debug(f'df_display.types \t= \n{df_display.dtypes}')
    return df_display


def build_competitors_races_frame(
    df_competitors: pd.DataFrame,
    df_races: pd.DataFrame,
    table_spec: HtmlResultTableSpec,
) -> pd.DataFrame:
    """
    Combines race-by-race and competitor info for display.
    Adjust competitors to be multi-index and join with
    pivoted race data so races appear side-by-side
    Usage:
        for race_num in df_pivot.columns.levels[0]:
           col_tuples = [col for col in df_pivot.columns if col[0] == race_num]
    NOTE: PIVOT REQUIRES UNIQUE NAMES!!
    :param df_races:
    :param df_competitors:
    :param race_colspecs: Columns to display
    :param competitor_colspecs: Columns to display
    :returns: Multi-index results frame with competitors and races ready for styling.

    """
    race_colspecs = {
        c: HTML_COLUMN_SPECS[c]
        for c in table_spec.race_cols if c in df_races.columns
    }
    # competitor_colspecs = {
    #     c: HTML_COLUMN_SPECS[c]
    #     for c in table_spec.competitor_cols if c in df_competitors.columns
    # }

    df_competitors = df_competitors.copy()  # don't trash competitors
    competitor_cols: list[str] = [
        c for c in table_spec.competitor_cols if c in df_competitors.columns
    ]
    races_cols: list[str] = [
        c for c in table_spec.race_cols if c in df_races.columns
    ]
    # Safety.  An empty value creates an empty column label after pivot.
    races_cols = [c for c in races_cols if c and c.strip()]
    # --------------------------------------------------------------
    df_reset = df_races.reset_index()
    # dupes = df_reset.duplicated(subset=[Col.ID, Col.RACE_NO], keep=False)
    # logger.debug(f'Duplicates kill a pivot \t= \n{df_reset[dupes]}')

    # logger.debug(f'df_reset.types \t= \n{df_reset.dtypes}') # or df.dtypes["A"]
    #df_pivot = df_reset.pivot(
    df_pivot = df_reset.pivot_table(
        index=Col.ID, columns=Col.RACE_NO, values=races_cols, aggfunc="first"
    )  # Now access by tuple (metric [e.g. Points], Col.RACE_NO)

    # WARNING: Some items will be coerced to object by pivot!! This may depend on column content!
    # Fix the typing of all columns after pivot:
    apply_column_kinds(df_pivot, race_colspecs)

    # logger.debug(f'df_pivot.index.names \t= \n{df_pivot.index.names}')
    # logger.debug(f'df_pivot.columns \t= \n{df_pivot.columns}')
    # logger.debug(f'df_pivot.columns.names \t= \n{df_pivot.columns.names}')
    # logger.debug(f'df_pivot.types \t= \n{df_pivot.dtypes}') # or df.dtypes["A"]

    # Note: Metric is the name for any per-race data like Col.ELAPSED_TIME:
    df_pivot = (
        df_pivot  #
        .swaplevel(0, 1, axis=1)  # Change to (Col.RACE_NO, metric)
        .reindex(races_cols, axis=1,
                 level=1)  # Reindex without caring about order
        .sort_index(axis=1, level=0)  # Sort to physically group
        .reindex(races_cols, axis=1,
                 level=1)  # Order the metrics inside each race
        .rename_axis(["Group", "Field"],
                     axis=1)  # Helpful index names for diagnostics
    )
    # logger.debug(f'df_pivot.types \t= \n{df_pivot.dtypes}') # or df.dtypes["A"]
    # logger.debug(f'df_pivot.index.names \t= \n{df_pivot.index.names}')
    # logger.debug(f'df_pivot.columns \t= \n{df_pivot.columns}')
    # logger.debug(f'df_pivot.columns.names \t= \n{df_pivot.columns.names}')
    # --------------------------------------------------------------
    # Change Col.RACE_NO index to R1, R2 etc:
    df_pivot.columns = pd.MultiIndex.from_tuples(
        [(f"R{race}", metric) for race, metric in df_pivot.columns],
        names=df_pivot.columns.names)
    # --------------------------------------------------------------
    df_meta = df_competitors.loc[:, list(competitor_cols)]
    assert not df_meta.empty, "No matching competitor data found."
    # Convert flat competitor columns to MultiIndex for easy join to races:
    df_meta.columns = pd.MultiIndex.from_tuples([(Col.COMPETITOR_GROUP, col)
                                                 for col in df_meta.columns],
                                                names=df_pivot.columns.names)
    df_display = df_meta.join(df_pivot, how="left")
    # --------------------------------------------------------------
    # Safety not to get empty columns that confuses styler.
    df_display.columns = df_display.columns.remove_unused_levels()

    # with pd.option_context("display.max_rows", None, "display.max_columns", None, "display.width", 0, "display.max_colwidth", None, "display.precision", 3, "display.expand_frame_repr", False): # yapf: disable
    #     logger.debug(f'df_display       \t= \n{df_display}')
    #     logger.debug(f'df_display.types \t= \n{df_display.dtypes}')
    # --------------------------------------------------------------
    return pd.DataFrame(df_display)


# def pivot_and_merge_competitors_OLD(
#     df_races: pd.DataFrame,
#     df_competitors: pd.DataFrame,
#     race_colspecs: list[ColumnSpec],
#     competitor_colspecs: list[ColumnSpec],
# ):
#     """
#     Adjust competitors to be multi-index and merge with
#     pivoted race data so races appear side-by-side
#     Usage:
#         for race_num in df_pivot.columns.levels[0]:
#            col_tuples = [col for col in df_pivot.columns if col[0] == race_num]
#     NOTE: PIVOT REQUIRES UNIQUE DISPLAY NAMES!!
#     :param df_races:
#     :param df_competitors:
#     :param race_cols: Col enums to display
#     :param competitor_cols: Col enums to display
#     :returns: Multi-index results frame with competitors and races.

#     """
#     df_competitors = df_competitors.copy()  # don't trash competitors
#     # with pd.option_context("display.max_rows", 10, "display.max_columns", None, "display.width", 0, "display.max_colwidth", None, "display.precision", 3, "display.expand_frame_repr", False): # yapf: disable
#     #     logger.debug(f'df_competitors \t= \n{df_competitors}')
#     #     logger.debug(f'competitor_cols \t= \n{competitor_cols}')
#     # --------------------------------------------------------------
#     # NOTE: We use display column names here not canonical!
#     race_cols: list[str] = [c.label for c in race_colspecs]
#     competitor_cols: list[str] = [c.label for c in competitor_colspecs]
#     # logger.debug(f'race_cols \t= \n{race_cols}')
#     # logger.debug(f'competitor_cols \t= \n{competitor_cols}')

#     # Safety.  An empty value creates an empty column label after pivot.
#     race_cols = [c for c in race_cols if c and c.strip()]
#     # --------------------------------------------------------------
#     df_reset = df_races.reset_index()
#     # dupes = df_reset.duplicated(subset=[Col.ID, Col.RACE_NO], keep=False)
#     # logger.debug(f'Duplicates kill a pivot \t= \n{df_reset[dupes]}')

#     # logger.debug(f'df_reset.types \t= \n{df_reset.dtypes}') # or df.dtypes["A"]
#     #df_pivot = df_reset.pivot(
#     df_pivot = df_reset.pivot_table(
#         index=Col.ID,
#         columns=Col.RACE_NO,
#         values=race_cols,
#         aggfunc="first"
#     )  # Now access by tuple (metric [e.g. Points], Col.RACE_NO)

#     # WARNING: Some items will be coerced to object by pivot!! This may depend on column content!
#     # Fix the typing of all columns after pivot:
#     apply_column_kinds(df_pivot, race_colspecs)

#     # logger.debug(f'df_pivot.index.names \t= \n{df_pivot.index.names}')
#     # logger.debug(f'df_pivot.columns \t= \n{df_pivot.columns}')
#     # logger.debug(f'df_pivot.columns.names \t= \n{df_pivot.columns.names}')
#     # logger.debug(f'df_pivot.types \t= \n{df_pivot.dtypes}') # or df.dtypes["A"]

#     # Note: Metric is the name for any per-race data like Col.ELAPSED_TIME:
#     df_pivot = (
#         df_pivot  #
#         .swaplevel(0, 1, axis=1)  # Change to (Col.RACE_NO, metric)
#         .reindex(race_cols, axis=1,
#                  level=1)  # Reindex without caring about order
#         .sort_index(axis=1, level=0)  # Sort to physically group
#         .reindex(race_cols, axis=1, level=1)  # Order the metrics inside each race
#         .rename_axis([Col.RACE_NO, "Metric"], axis=1)  # Required by styler
#     )
#     # logger.debug(f'df_pivot.types \t= \n{df_pivot.dtypes}') # or df.dtypes["A"]
#     # logger.debug(f'df_pivot.index.names \t= \n{df_pivot.index.names}')
#     # logger.debug(f'df_pivot.columns \t= \n{df_pivot.columns}')
#     # logger.debug(f'df_pivot.columns.names \t= \n{df_pivot.columns.names}')

#     # Safety not to get empty columns that confuses styler.
#     # df_pivot.columns = df_pivot.columns.remove_unused_levels()

#     # --------------------------------------------------------------
#     # Change Col.RACE_NO index to R1, R2 etc:
#     df_pivot.columns = pd.MultiIndex.from_tuples(
#         [(f"R{race}", metric) for race, metric in df_pivot.columns],
#         names=df_pivot.columns.names)
#     # --------------------------------------------------------------
#     df_meta = df_competitors.loc[:, list(competitor_cols)]
#     assert not df_meta.empty, "No matching competitor data found."
#     # Convert flat competitor columns to MultiIndex for easy join to races:
#     df_meta.columns = pd.MultiIndex.from_tuples([("Competitor", col)
#                                                  for col in df_meta.columns],
#                                                 names=df_pivot.columns.names)
#     # df_meta.columns = df_meta.columns.set_names([Col.RACE_NO, "Metric"])
#     df_display = df_meta.join(df_pivot, how="left")
#     # --------------------------------------------------------------
#     # Safety not to get empty columns that confuses styler.
#     df_display.columns = df_display.columns.remove_unused_levels()

#     # with pd.option_context("display.max_rows", None, "display.max_columns", None, "display.width", 0, "display.max_colwidth", None, "display.precision", 3, "display.expand_frame_repr", False): # yapf: disable
#     #     logger.debug(f'df_display \t= \n{df_display}')
#     #     logger.debug(
#     #         f'df_display.types \t= {df_display.dtypes}')  # or omit ["A"]
#     # --------------------------------------------------------------
#     return pd.DataFrame(df_display)



def get_race_nos(df: pd.DataFrame, pattern: str = r"^R\d+$") -> list[str]:
    """
    Extract Col.RACE_NO values from the first level of a pivoted MultiIndex DataFrame.

    :param df: Pivoted DataFrame with MultiIndex columns (Col.RACE_NO, Metric)
    :param pattern: Regex pattern to match race column names
    :return: Sorted list of race numbers
    """
    first_level = df.columns.get_level_values(0)
    race_nos = [str(r) for r in pd.unique(first_level) if re.match(pattern, str(r))]
    return sorted(race_nos)

def match_columns(columns, spec: ColumnSpec):
    """Column matching spec where spec may refer to a race.
    :param columns: Multi-index names: (Group, Field)
    :param spec: 
    :returns: 
    """
    lvl0 = columns.get_level_values(0).astype(str)
    lvl1 = columns.get_level_values(1)

    if spec.group == "_Race":
        return lvl0.str.match(RACE_PATTERN) & (lvl1 == spec.display_name)

    # logger.debug(f'(lvl0 == spec.group) & (lvl1 == spec.label) \t= \n{(lvl0 == spec.group) & (lvl1 == spec.label)}')
    return (lvl0 == spec.group) & (lvl1 == spec.display_name)


@dataclass
class HTMLRaceResultsExporter(Exporter):
    template_dir: Path = field(
        default_factory=lambda: Path(__file__).parent / "html_templates")
    filename: str = "results.html"
    env: Environment = field(init=False)

    def __post_init__(self):
        super().__post_init__()  # ensure output_dir exists
        self.env = Environment(loader=FileSystemLoader(self.template_dir))

    def export(
        self,
        series: Series,
        table_key: str = "scratch_points",
        is_copy_to_excel: bool = False,
    ) -> Path:
        """Render series results to HTML and return the output path.
        :param series:
        :param is_copy_to_excel: True then save diagnostic copy of html table.
        :returns: path to output file
        """
        # (find-file "./html_templates/series_race_results-template.html")
        template: Template = self.env.get_template("series_race_results-template.html")
        table_spec = HTML_TABLES[table_key]
        fleet: FleetType = HTML_TABLES[table_key].fleet
        df_display = self.build_boats_display_frame(series, table_spec)
        ts = datetime.now().astimezone()
        # with pd.option_context("display.max_rows", 10, "display.max_columns", None, "display.width", 0, "display.max_colwidth", None, "display.precision", 3, "display.expand_frame_repr", False): # yapf: disable
        #     logger.debug(f'df_display \t= \n{df_display}')
        # --------------------------------------------------------------
        logger.debug(f'self.filename \t= {self.filename}')
        _, styler = rename_and_build_styler(df_display, table_spec, axis="columns")
        styler = styler.set_table_attributes('class="series-race-results"')
        # Thicker column line between Race headings. BUT THIS TRASHES DISCARD STYLES!!
        # styler.set_table_styles([
        #     {
        #         "selector": "thead tr:first-child th:not(:last-child)",
        #         "props": [("border-right", "2px solid black")]
        #     }
        # ])
        # CSS class specific to this template and HTMLRaceResultsExporter:
        html_table = styler.to_html()
        # ==============================================================
        if is_copy_to_excel:
            path_temp: Path = self._path(f"{self.filename}")
            tmp_path = path_temp.with_name(f"z{path_temp.stem}-tmp.xlsx")
            # df_display = df_display.astype(object).fillna("")
            df_display = df_display.fillna("")
            # Tidy ALL times prior to display:
            df_display = df_display.map(format_time)
            s = self.build_styler(df_display, table_spec)
            s.to_excel(tmp_path, engine="openpyxl")
            logger.debug(f'"{tmp_path}" created!')
        # ==============================================================
        # with pd.option_context("display.max_rows", 10, "display.max_columns", None, "display.width", 0, "display.max_colwidth", None, "display.precision", 3, "display.expand_frame_repr", False): # yapf: disable
        #     logger.debug(f'series.event.df \t= \n{series.event.df}')
        #     logger.debug(f'colcanonical(Col.EVENT_VENUE, fleet) \t= {colcanonical(Col.EVENT_VENUE, fleet)}')

        # Change any empty event values to None which will render as empty.
        event_row0 = series.event.df.iloc[0]
        event_row0_display = {
            col: (None if pd.isna(event_row0[col]) else event_row0[col])
            for col in series.event.df.columns
        }
        html_head_extra = html_provenance(__distribution_name__)
        # logger.debug(f'html_head_extra  \t= \n{html_head_extra }')
        # --------------------------------------------------------------
        html: str = template.render(
            # series=series,
            event_title=event_row0_display[Col.EVENT_TITLE],
            event_subtitle=event_row0_display[Col.EVENT_SUBTITLE],
            event_venue=event_row0_display[Col.EVENT_VENUE],
            processed_date = ts.isoformat(),
            created_date = ts.strftime("Generated on %d %b %Y at %H:%M (%Z)."),
            html_head_extra = html_head_extra,
            fleet="Scratch" if fleet == FleetType.SCRATCH else "Handicap",
            table=html_table,
            footnote=(table_spec.footnote if table_spec.footnote else "")
            + "* Discarded results are shown in brackets.\n"
            + ("* HER means Handicap Establishment Race. Race(s) used to calculate a valid handicap; awarded maximum points and typically discarded.\n" if fleet is FleetType.HANDICAP else "")
            # + "* NC means Not Counted and is treated like DNC.  Raced but not included in this series calculation."
        )
        # --------------------------------------------------------------
        path: Path = self._path(f"{self.filename}")
        path.write_text(html, encoding="utf-8")
        # ==============================================================
        return path


    def build_boats_display_frame(self, series: Series,
                            table_spec: HtmlResultTableSpec) -> pd.DataFrame:
        """
        Series results for boats (not groups)
        Assemble full regatta-style DataFrame formatted table with metadata, race data,
        and summary columns.
        NOTE: Changes from canonical to display names for all columns!!!
        No formatting.
        :param series: 
        :param table_spec: Specification for this table.
        :returns: display DataFrame with display column names.
        """
        fleet = table_spec.fleet

        df_scores, df_races = self.score(series, table_spec)
        # with pd.option_context("display.max_rows", 10, "display.max_columns", None, "display.width", 0, "display.max_colwidth", None, "display.precision", 3, "display.expand_frame_repr", False): # yapf: disable
        #     logger.debug(f'df_races  \t= \n{df_races}')
        #     logger.debug(f'df_scores \t= \n{df_scores}')
        # logger.warning('FIXME: Remove PDB!')
        # import pdb; pdb.set_trace()  #### FIXME PDB #### yapf: disable
        # ==============================================================
        # RESHAPE
        # --------------------------------------------------------------
        # NOTE: Column order matches table_spec.XXXX_columns order!
        # Identify per-race data columns (exclude index levels)
        # --------------------------------------------------------------
        df_competitors = series.df_competitors.copy()
        df_races = df_races.copy()
        # Only display registered competitors:
        df_registered = df_competitors.loc[df_competitors[Col.REGISTERED]].copy()
        # --------------------------------------------------------------
        df_display = build_competitors_races_frame(df_registered, df_races, table_spec)
        # ==============================================================
        # Add series summary columns from df_scores
        rank_colspec = html_colspec(Col.SERIES_RANK)
        rank_col = (rank_colspec.group, rank_colspec.display_name)

        if Col.SERIES_RANK.value in df_scores.columns:
            df_display.insert(
                0,
                rank_col,
                df_scores[Col.SERIES_RANK],  # type: ignore
            )
        #  col_net_points = resolve_col(SemanticCol.NET_POINTS, fleet=fleet)
        col_net_points = canonical(SemanticCol.NET_POINTS, fleet=fleet)
        points_colspec = html_colspec(SemanticCol.NET_POINTS, fleet=fleet)
        points_col = (points_colspec.group, points_colspec.display_name)
        if col_net_points in df_scores.columns:
            df_display.insert(
                len(df_display.columns), # RHS.
                points_col,
                df_scores[col_net_points],  # type: ignore
            )

        # Sort by rank if available
        if rank_col in df_display.columns:
            df_display = df_display.sort_values(rank_col)

        # --------------------------------------------------------------
        # with pd.option_context("display.max_rows", 10, "display.max_columns", None, "display.width", 0, "display.max_colwidth", None, "display.precision", 3, "display.expand_frame_repr", False): # yapf: disable
        #     logger.debug(f'df_display  \t= \n{df_display }')
        # logger.debug(f'df_display .types \t= \n{df_display .dtypes}') # or df.dtypes["A"]

        return df_display

    def build_styler(self, df: DataFrame, table_spec: HtmlResultTableSpec,
                     is_discard_brackets=True,) -> Styler:
        """
        Build a Pandas Styler for a display DataFrame.
        Automatically detects race columns using regex.
        """
        # specs: list[ColumnSpecDEPRECATED] = (
        #     [COLUMN_SPECS[Col.RANK][table_spec.fleet]]
        #     + get_col_specs(table_spec.competitor_columns, table_spec.fleet)
        #     + get_col_specs(table_spec.race_columns, table_spec.fleet)
        #     + [COLUMN_SPECS[Col.NET_POINTS][table_spec.fleet]]
        # )
        col_spec_cols: list[Col] = (
            [Col.SERIES_RANK] +
            table_spec.competitor_cols +
            table_spec.race_cols +
            [canonical(SemanticCol.NET_POINTS, fleet=table_spec.fleet)]
        )
        renamer = rename_canonical_to_display(col_spec_cols)
        df = df.rename(columns=renamer)

        col_specs: list[ColumnSpec] = [HTML_COLUMN_SPECS[col] for col in col_spec_cols]

        discard_col: str = html_colspec(SemanticCol.RACE_DISCARD, fleet=table_spec.fleet).display_name
        #logger.debug(f'discard_col \t= {discard_col!r}')

        # These columns get the discard style applied:
        race_cols_to_discard_style: list[str] = [
            HTML_COLUMN_SPECS[canonical(SemanticCol.RACE_POINTS, fleet=table_spec.fleet)].display_name,
            HTML_COLUMN_SPECS[canonical(SemanticCol.CORRECTED_RACE_POINTS, fleet=table_spec.fleet)].display_name,
            HTML_COLUMN_SPECS[canonical(SemanticCol.COMPACT_RACE_POINTS, fleet=table_spec.fleet)].display_name,
        ]
        # logger.debug(f'race_cols_to_discard_style \t= {race_cols_to_discard_style}')

        styler: Styler = df.style
        hidden_cols: list[tuple[str, str]] = []

        # --------------------------------------------------------------
        # IMPORTANT: collect ALL formatters first (Styler.format is NOT additive)
        formatters: dict[tuple[str, str], str] = {}

        # Holder for cell (table data) css class strings.
        df_td_classes = pd.DataFrame("", index=df.index, columns=df.columns)

        for col_spec in col_specs:
            cols_mask = match_columns(df.columns, col_spec)
            if not cols_mask.any():
                continue
            if col_spec.css_class:
                df_td_classes.loc[:, cols_mask] = (
                    df_td_classes.loc[:, cols_mask].astype(str) + f" {col_spec.css_class}")
            # Apply a format:
            if col_spec.fmt:
                for col in df.columns[cols_mask]:
                    formatters[col] = col_spec.fmt # type: ignore

            if not col_spec.is_visible:
                hidden_cols.extend(df.columns[cols_mask])

        # Style discarded columns:
        for race_no, metric in df.columns:
            if not re.match(RACE_PATTERN, str(race_no)): # FIXME? Maybe be a weakness.
                continue

            key = (race_no, metric)
            discard_key = (race_no, discard_col)

            if key[1] not in race_cols_to_discard_style:
                # logger.debug(f'key[1] \t= \n{key[1]} not in {race_cols_to_discard_style}')
                continue

            if discard_key not in df.columns:
                raise ValueError(
                    f"Discard column {discard_key} not found in:\n{df.columns}\n"
                    f"  Add a Discard column to HTML_TABLES HtmlTableSpec(... race_cols=)!"
                )

            # Apply formatting to discards:
            mask = df[discard_key] # == True
            df_td_classes.loc[mask, key] += " discard"
            if is_discard_brackets:
                df.loc[mask, key] = "(" + df.loc[mask, key].astype(str) + ")"

            # logger.debug(f'### Found discard! mask \t= \n{mask}')

        # --------------------------------------------------------------
        # logger.debug("Formatter keys:\n%s", list(formatters.keys()))
        # logger.debug(f'formatters.keys() \t= \n{formatters}')
        # --------------------------------------------------------------
        # Apply Formatters ONCE for whole dataframe (critical fix)
        if formatters:
            #logger.debug(f'APPLYING FORMATTERS \t= \n{formatters}')
            styler.format(formatters, na_rep="") # type: ignore

        # Apply classes:
        styler.set_td_classes(df_td_classes)
        # with pd.option_context("display.max_rows", 10, "display.max_columns", None, "display.width", 0, "display.max_colwidth", None, "display.precision", 3, "display.expand_frame_repr", False): # yapf: disable
        #     logger.debug(f'td_classes \t= \n{td_classes}')

        if hidden_cols:
            #logger.debug(f'HIDING! hidden_cols\t= \n{hidden_cols}')
            # styler.hide(columns=hidden_cols)
            styler.hide(subset=hidden_cols, axis=1)

        # Hide the index column in rendered output
        styler.hide(axis="index")

        # styler.set_properties(subset=[("Competitor","Boat Name") **{"text-align": "left"})

        styler.set_table_styles(TABLE_STYLES) # type: ignore

        # logger.debug(f'styler.to_html() \t= {styler.to_html()}')
        return styler


    def score(
        self,
        series: Series,
        table_spec: HtmlResultTableSpec,
    ) -> tuple[pd.DataFrame, pd.DataFrame]:
        fleet = table_spec.fleet
        # (scratch_scores, handicap_scores,
        #  df_races_annotated, df_table_series) = series.score_series()
        if fleet is FleetType.HANDICAP:
            df_scores = series.series_scores_handicap.df_scores
        else:
            df_scores = series.series_scores_scratch.df_scores
        df_races_annotated = self.add_compact_points_column(series.df_races_scored, fleet=fleet)
        # with pd.option_context("display.max_rows", None, "display.max_columns", None, "display.width", 0, "display.max_colwidth", None, "display.precision", 3, "display.expand_frame_repr", False): # yapf: disable
        #     logger.debug(f'Handicap? = {fleet is FleetType.HANDICAP}; df_races_annotated \t= \n{df_races_annotated}')

        return df_scores, df_races_annotated


    def add_compact_points_column(self, df_races_annotated: pd.DataFrame, fleet: FleetType) -> pd.DataFrame:
        """Add COMPACT_RACE_POINTS HTML scoring column to races for display
        :param df_races_annotated: 
        :param fleet: 
        :returns: 

        """
        placing_col = canonical(SemanticCol.RACE_PLACE, fleet=fleet)
        compact_points_col = canonical(SemanticCol.COMPACT_RACE_POINTS, fleet=fleet)
        corrected_points_col = canonical(SemanticCol.CORRECTED_RACE_POINTS, fleet=fleet)
        # Initialise:
        df_races_annotated[compact_points_col] = "" # df_races_annotated[corrected_points_col].astype(str)
        # Get numberic values:
        mask_numeric = pd.Series(pd.notna(pd.to_numeric(df_races_annotated[placing_col], errors="coerce")))
        df_races_annotated.loc[mask_numeric, compact_points_col] = df_races_annotated.loc[mask_numeric, corrected_points_col].astype(str)
        mask_code = ~mask_numeric
        df_races_annotated.loc[mask_code, compact_points_col] = (
            df_races_annotated.loc[mask_code, corrected_points_col].astype(str) + "<br>" + # "\n" doesn't work.
            df_races_annotated.loc[mask_code, placing_col])

        # logger.debug(f'df_races_annotated[Col.SCORING_CODE] \t= \n{df_races_annotated[Col.SCORING_CODE]}')
        # logger.debug(f'df_races_annotated.loc[mask, compact_points_col] \t= \n{df_races_annotated.loc[mask, compact_points_col]}')
        # logger.debug(f'mask \t= \n{mask}')
        return df_races_annotated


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
        template: Template = self.env.get_template("sign_on_off_sheet-template.html")
        table_spec = HTML_TABLES[table_key]
        df_display = self.build_display_frame(series)
        ts = datetime.now().astimezone()
        _, styler = rename_and_build_styler(df_display, table_spec, axis="columns")
        styler = styler.set_table_attributes('class="sign-on-off-sheet"')
        # styler = self.build_styler(df_display)
        # styler = styler.set_table_attributes('class="sign-on-off-sheet"')
        html_table = styler.to_html()
        # ==============================================================
        if is_copy_to_excel:
            path_temp: Path = self._path(f"{self.filename}")
            tmp_path = path_temp.with_name(f"z{path_temp.stem}-tmp.xlsx")
            # df_display = df_display.astype(object).fillna("")
            df_display = df_display.fillna("")
            # Tidy ALL times prior to display:
            df_display = df_display.map(format_time)
            s = self.build_styler(df_display)
            s.to_excel(tmp_path, engine="openpyxl")
            logger.debug(f'"{tmp_path}" created!')
        # ==============================================================
        # Change any empty event values to None which will render as empty.
        event_row0 = series.event.df.iloc[0]
        event_row0_display = {
            col: (None if pd.isna(event_row0[col]) else event_row0[col])
            for col in series.event.df.columns
        }
        # --------------------------------------------------------------
        html_head_extra = html_provenance(__distribution_name__)
        # logger.debug(f'html_head_extra  \t= \n{html_head_extra }')
        # --------------------------------------------------------------
        html: str = template.render(
            # series=series,
            event_title=event_row0_display[Col.EVENT_TITLE],
            event_subtitle="Sign On/Off Sheet",
            event_venue=event_row0_display[Col.EVENT_VENUE],
            processed_date = ts.isoformat(),
            created_date = ts.strftime("Generated on %d %b %Y at %H:%M (%Z)."),
            html_head_extra = html_head_extra,
            table=html_table,
            footnote="", # (table_spec.footnote if table_spec.footnote else "")
            # + "* Discarded results are shown in brackets.\n"
            # + ("* HER means Handicap Establishment Race. Race(s) used to calculate a valid handicap; awarded maximum points and typically discarded.\n" if fleet is FleetType.HANDICAP else "")
            # + "* NC means Not Counted and is treated like DNC.  Raced but not included in this series calculation."
        )
        # --------------------------------------------------------------
        path: Path = self._path(f"{self.filename}")
        path.write_text(html, encoding="utf-8")
        # ==============================================================
        return path


    def build_display_frame(self, series: Series,) -> pd.DataFrame:
        df_competitors = series.df_competitors.copy()
        df_registered = df_competitors.loc[df_competitors[Col.REGISTERED]]
        # competitor_colspecs = {
        #     c: HTML_COLUMN_SPECS[c]
        #     for c in table_spec.competitor_cols if c in df_registered.columns}
        # registered_cols: list[str] = [c for c, _ in competitor_colspecs.items()]
        reg_competitor_cols=(Col.SAIL_NO, Col.BOAT_NAME, Col.HELM, Col.CREW, Col.CLUB)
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
                multiindex_tuples.append(("", col))  # optional, for uncategorized columns
        df_display.columns = pd.MultiIndex.from_tuples(multiindex_tuples, names=["Category", "Field"])

        # with pd.option_context("display.max_rows", 10, "display.max_columns", None, "display.width", 0, "display.max_colwidth", None, "display.precision", 3, "display.expand_frame_repr", False): # yapf: disable
        #     logger.debug(f'df_display  \t= \n{df_display}')
        return df_display

    def build_styler(self, df: DataFrame) -> Styler:
        """
        :param df: Multi-index DataFrame ["Catagory", "Field"]
        """
        col_spec_cols: list[Col] = [
            Col.SAIL_NO, Col.BOAT_NAME, Col.HELM, Col.CREW, Col.CLUB, Col.SIGN_ON, Col.SIGN_OFF,
        ]
        renamer = rename_canonical_to_display(col_spec_cols)
        df = df.rename(columns=renamer)

        col_specs: list[ColumnSpec] = [HTML_COLUMN_SPECS[col] for col in col_spec_cols]

        styler: Styler = df.style
        hidden_cols: list[tuple[str, str]] = []
        # --------------------------------------------------------------
        # IMPORTANT: collect ALL formatters first (Styler.format is NOT additive)
        formatters: dict[tuple[str, str], str] = {}

        # Holder for cell (table data) css class strings.
        df_td_classes = pd.DataFrame("", index=df.index, columns=df.columns)

        # logger.debug(f'col_specs \t= \n{col_specs}')

        for col_spec in col_specs:
            cols = match_columns(df.columns, col_spec)
            if not cols.any():
                continue
            if col_spec.css_class:
                df_td_classes.loc[:, cols] = (
                    df_td_classes.loc[:, cols].astype(str) + f" {col_spec.css_class}")
            # Apply a format:
            if col_spec.fmt:
                for col in df.columns[cols]:
                    formatters[col] = col_spec.fmt # type: ignore

            if not col_spec.is_visible:
                hidden_cols.extend(df.columns[cols])

        # ==============================================================
        # Apply Formatters ONCE for whole dataframe (critical fix)
        if formatters:
            #logger.debug(f'APPLYING FORMATTERS \t= \n{formatters}')
            styler.format(formatters, na_rep="") # type: ignore

        # styler = (
        #     df_td_classes
        #     .set_td_classes(df_td_classes)
        #     .set_table_styles([
        #         {
        #             "selector": "col.sign_on-off",
        #             "props": [("width", "20mm")]
        #         },
        #         {
        #             "selector": "td.sign_on-off",
        #             "props": [("text-align", "left")]
        #         },
        #     ])
        # )
        # Apply classes:
        styler.set_td_classes(df_td_classes)
        # Column style:
        styler.set_table_styles([
        {
            "selector": "col.sign-on-off",
            "props": [("width", "20mm")]
        }])
        # df_td_classes.style.set_td_classes(
        #     pd.DataFrame(
        #         [["sign-on-off" if c in [Col.SIGN_ON, Col.SIGN_OFF] else "" for c in df_td_classes.columns]],
        #         columns=df_td_classes.columns,
        #         index=df_td_classes.index
        #     )
        # )
        # with pd.option_context("display.max_rows", 10, "display.max_columns", None, "display.width", 0, "display.max_colwidth", None, "display.precision", 3, "display.expand_frame_repr", False): # yapf: disable
        #     logger.debug(f'td_classes \t= \n{td_classes}')

        if hidden_cols:
            #logger.debug(f'HIDING! hidden_cols\t= \n{hidden_cols}')
            # styler.hide(columns=hidden_cols)
            styler.hide(subset=hidden_cols, axis=1)

        # Hide the index column in rendered output
        styler.hide(axis="index")

        # styler.set_properties(subset=[("Competitor","Boat Name") **{"text-align": "left"})

        styler.set_table_styles(TABLE_STYLES) # type: ignore

        # logger.debug(f'styler.to_html() \t= {styler.to_html()}')
        return styler


@dataclass
class HTMLSeriesAnalyticsExporter(Exporter):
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
        table_key: str = "series_analytics",
        is_copy_to_excel: bool = False,
    ) -> Path:
        """Render series results to HTML and return the output path.
        :param series:
        :param is_copy_to_excel: True then save diagnostic copy of html table.
        :returns: path to output file
        """
        template: Template = self.env.get_template("series_competitor_analytics-template.html")
        table_spec = HTML_TABLES[table_key]
        fleet: FleetType = HTML_TABLES[table_key].fleet

        df_display = self.build_series_display_frame(series, table_spec)
        # with pd.option_context("display.max_rows", 10, "display.max_columns", None, "display.width", 0, "display.max_colwidth", None, "display.precision", 3, "display.expand_frame_repr", False): # yapf: disable
        #     logger.debug(f'df_display \t= \n{df_display}')
        ts = datetime.now().astimezone()
        # --------------------------------------------------------------
        styler = self.build_styler(df_display, table_spec)
        styler = styler.set_table_attributes('class="series-competitor-analytics"')
        html_table = styler.to_html(classes="results-table")
        # ==============================================================
        if is_copy_to_excel:
            path_temp: Path = self._path(f"{self.filename}")
            tmp_path = path_temp.with_name(f"z{path_temp.stem}-tmp.xlsx")
            # df_display = df_display.astype(object).fillna("")
            df_display = df_display.fillna("")
            # Tidy ALL times prior to display:
            df_display = df_display.map(format_time)
            s = self.build_styler(df_display, table_spec)
            s.to_excel(tmp_path, engine="openpyxl")
            logger.debug(f'"{tmp_path}" created!')
        # ==============================================================
        # with pd.option_context("display.max_rows", 10, "display.max_columns", None, "display.width", 0, "display.max_colwidth", None, "display.precision", 3, "display.expand_frame_repr", False): # yapf: disable
        #     logger.debug(f'series.event.df \t= \n{series.event.df}')
        #     logger.debug(f'colcanonical(Col.EVENT_VENUE, fleet) \t= {colcanonical(Col.EVENT_VENUE, fleet)}')

        # Change any empty event values to None which will render as empty.
        event_row0 = series.event.df.iloc[0]
        event_row0_display = {
            col: (None if pd.isna(event_row0[col]) else event_row0[col])
            for col in series.event.df.columns
        }
        html_head_extra = html_provenance(__distribution_name__)
        # logger.debug(f'html_head_extra  \t= \n{html_head_extra }')
        # --------------------------------------------------------------
        html: str = template.render(
            # series=series,
            event_title=event_row0_display[Col.EVENT_TITLE],
            event_subtitle=event_row0_display[Col.EVENT_SUBTITLE],
            event_venue=event_row0_display[Col.EVENT_VENUE],
            processed_date = ts.isoformat(),
            created_date = ts.strftime("Generated on %d %b %Y at %H:%M (%Z)."),
            html_head_extra = html_head_extra,
            #fleet="Scratch" if fleet == FleetType.SCRATCH else "Handicap",
            table=html_table,
            footnote=(table_spec.footnote if table_spec.footnote else "")
            + "* \n"
            # + ("* \n")
            # + "* NC means Not Counted and is treated like DNC.  Raced but not included in this series calculation."
        )
        # --------------------------------------------------------------
        path: Path = self._path(f"{self.filename}")
        path.write_text(html, encoding="utf-8")
        # ==============================================================
        return path


    def build_series_display_frame(self, series: Series,
                            table_spec: HtmlResultTableSpec) -> pd.DataFrame:
        """
        Series results for boats (not groups)
        Assemble full regatta-style DataFrame formatted table with metadata, race data,
        and summary columns.
        NOTE: Changes from canonical to display names for all columns!!!
        No formatting.
        :param series: 
        :param table_spec: Specification for this table.
        :returns: display DataFrame with display column names.
        """
        # These property assignments trigger calculations:
        scratch_scores = series.series_scores_scratch
        handicap_scores = series.series_scores_handicap
        df_races = series.df_races_scored
        #
        df_competitors = series.df_competitors.copy()
        df_races = df_races.copy()
        df_registered = df_competitors.loc[df_competitors[Col.REGISTERED]].copy()
        # --------------------------------------------------------------
        # with pd.option_context("display.max_rows", None, "display.max_columns", None, "display.width", 0, "display.max_colwidth", None, "display.precision", 3, "display.expand_frame_repr", False): # yapf: disable
        #     logger.debug(f'df_races \t= \n{df_races}')
        series_cols = [Col.POST_SERIES_HANDICAP]
        series_cols: list[str] = [c for c in series_cols if c in series.df_table_series.columns]

        df_display = build_competitors_series_frame(df_registered, df_races, series.df_table_performance, table_spec)

        # df_summary = df_races.groupby(level=Col.ID)[races_cols].first()
        # with pd.option_context("display.max_rows", 10, "display.max_columns", None, "display.width", 0, "display.max_colwidth", None, "display.precision", 3, "display.expand_frame_repr", False): # yapf: disable
        #     logger.debug(f'series.df_series \t= \n{series.df_table_series}')
        # df_s = series.df_table_series[series_cols]
        # with pd.option_context("display.max_rows", 10, "display.max_columns", None, "display.width", 0, "display.max_colwidth", None, "display.precision", 3, "display.expand_frame_repr", False): # yapf: disable
        #     logger.debug(f'df_s \t= \n{df_s}')
        # logger.warning('FIXME: Remove PDB!')
        # import pdb; pdb.set_trace()  #### FIXME PDB #### yapf: disable

        # df_meta = df_registered.loc[:, competitor_cols]
        # assert df_meta.index.is_unique
        # assert df_summary.index.is_unique
        # df_display = df_meta.join(df_summary, how="left").join(df_s)
        # with pd.option_context("display.max_rows", None, "display.max_columns", None, "display.width", 0, "display.max_colwidth", None, "display.precision", 3, "display.expand_frame_repr", False): # yapf: disable
        #     logger.debug(f'df_display \t= \n{df_display}')
        # ==============================================================
        group = HTML_COLUMN_SPECS[Col.POST_SERIES_HANDICAP].group
        df_display = df_display.sort_values(by=(group, Col.POST_SERIES_HANDICAP), ascending=[False], na_position='last')

        # # Add series summary columns from df_scores
        # rank_colspec = html_colspec(Col.RANK)
        # rank_col = (rank_colspec.group, rank_colspec.label)

        # if Col.RANK.value in df_scores.columns:
        #     df_display.insert(
        #         0,
        #         rank_col,
        #         df_scores[Col.RANK],  # type: ignore
        #     )
        # #  col_net_points = resolve_col(SemanticCol.NET_POINTS, fleet=fleet)
        # col_net_points = canonical(SemanticCol.NET_POINTS, fleet=fleet)
        # points_colspec = html_colspec(SemanticCol.NET_POINTS, fleet=fleet)
        # points_col = (points_colspec.group, points_colspec.label)
        # if col_net_points in df_scores.columns:
        #     df_display.insert(
        #         len(df_display.columns), # RHS.
        #         points_col,
        #         df_scores[col_net_points],  # type: ignore
        #     )

        # # Sort by rank if available
        # if rank_col in df_display.columns:
        #     df_display = df_display.sort_values(rank_col)

        # --------------------------------------------------------------
        # with pd.option_context("display.max_rows", 10, "display.max_columns", None, "display.width", 0, "display.max_colwidth", None, "display.precision", 3, "display.expand_frame_repr", False): # yapf: disable
        #     logger.debug(f'df_display  \t= \n{df_display }')
        # logger.debug(f'df_display .types \t= \n{df_display .dtypes}') # or df.dtypes["A"]

        return df_display

    def build_styler(self, df: DataFrame, table_spec: HtmlResultTableSpec) -> Styler:
        """
        Build a Pandas Styler for a display DataFrame.
        Automatically detects race columns using regex.
        """
        col_spec_cols: list[Col] = (
            # (Col.RANK,) +
            table_spec.competitor_cols +
            table_spec.race_cols +
            table_spec.series_cols
        )
        renamer = rename_canonical_to_display(col_spec_cols)
        df = df.rename(columns=renamer)

        col_specs: list[ColumnSpec] = [HTML_COLUMN_SPECS[col] for col in col_spec_cols]

        styler: Styler = df.style
        hidden_cols: list[tuple[str, str]] = []

        # --------------------------------------------------------------
        # IMPORTANT: collect ALL formatters first (Styler.format is NOT additive)
        formatters: dict[tuple[str, str], str] = {}

        # Holder for cell (table data) css class strings.
        df_td_classes = pd.DataFrame("", index=df.index, columns=df.columns)

        for col_spec in col_specs:
            cols = match_columns(df.columns, col_spec)
            if not cols.any():
                continue
            if col_spec.css_class:
                df_td_classes.loc[:, cols] = (
                    df_td_classes.loc[:, cols].astype(str) + f" {col_spec.css_class}")
            # Apply a format:
            if col_spec.fmt:
                for col in df.columns[cols]:
                    formatters[col] = col_spec.fmt # type: ignore

            if not col_spec.is_visible:
                hidden_cols.extend(df.columns[cols])

        # --------------------------------------------------------------
        # logger.debug("Formatter keys:\n%s", list(formatters.keys()))
        # logger.debug(f'formatters.keys() \t= \n{formatters}')
        # --------------------------------------------------------------
        # Apply Formatters ONCE for whole dataframe (critical fix)
        if formatters:
            #logger.debug(f'APPLYING FORMATTERS \t= \n{formatters}')
            styler.format(formatters, na_rep="") # type: ignore

        # Apply classes:
        styler.set_td_classes(df_td_classes)
        # with pd.option_context("display.max_rows", 10, "display.max_columns", None, "display.width", 0, "display.max_colwidth", None, "display.precision", 3, "display.expand_frame_repr", False): # yapf: disable
        #     logger.debug(f'td_classes \t= \n{td_classes}')

        if hidden_cols:
            #logger.debug(f'HIDING! hidden_cols\t= \n{hidden_cols}')
            # styler.hide(columns=hidden_cols)
            styler.hide(subset=hidden_cols, axis=1)

        # Hide the index column in rendered output
        styler.hide(axis="index")

        # styler.set_properties(subset=[("Competitor","Boat Name") **{"text-align": "left"})

        styler.set_table_styles(TABLE_STYLES) # type: ignore

        # logger.debug(f'styler.to_html() \t= {styler.to_html()}')
        return styler


    def score(
        self,
        series: Series,
        table_spec: HtmlResultTableSpec,
    ):
        fleet = table_spec.fleet
        # (scratch_scores, handicap_scores,
        #  df_races_annotated) = series.score_series()
        if fleet is FleetType.HANDICAP:
            df_scores = series.series_scores_handicap.df_scores
        else:
            df_scores = series.series_scores_scratch.df_scores
        df_races_annotated = self.add_compact_points_column(series.df_races_scored, fleet=fleet)
        # with pd.option_context("display.max_rows", None, "display.max_columns", None, "display.width", 0, "display.max_colwidth", None, "display.precision", 3, "display.expand_frame_repr", False): # yapf: disable
        #     logger.debug(f'Handicap? = {fleet is FleetType.HANDICAP}; df_races_annotated \t= \n{df_races_annotated}')

        return df_scores, df_races_annotated


    def add_compact_points_column(self, df_races_annotated: pd.DataFrame, fleet: FleetType) -> pd.DataFrame:
        """Add COMPACT_RACE_POINTS HTML scoring column to races for display
        :param df_races_annotated: 
        :param fleet: 
        :returns: 

        """
        placing_col = canonical(SemanticCol.RACE_PLACE, fleet=fleet)
        compact_points_col = canonical(SemanticCol.COMPACT_RACE_POINTS, fleet=fleet)
        corrected_points_col = canonical(SemanticCol.CORRECTED_RACE_POINTS, fleet=fleet)
        # Initialise:
        df_races_annotated[compact_points_col] = "" # df_races_annotated[corrected_points_col].astype(str)
        # Get numberic values:
        mask_numeric = pd.Series(pd.notna(pd.to_numeric(df_races_annotated[placing_col], errors="coerce")))
        df_races_annotated.loc[mask_numeric, compact_points_col] = df_races_annotated.loc[mask_numeric, corrected_points_col].astype(str)
        mask_code = ~mask_numeric
        df_races_annotated.loc[mask_code, compact_points_col] = (
            df_races_annotated.loc[mask_code, corrected_points_col].astype(str) + "<br>" + # "\n" doesn't work.
            df_races_annotated.loc[mask_code, placing_col])

        # logger.debug(f'df_races_annotated[Col.SCORING_CODE] \t= \n{df_races_annotated[Col.SCORING_CODE]}')
        # logger.debug(f'df_races_annotated.loc[mask, compact_points_col] \t= \n{df_races_annotated.loc[mask, compact_points_col]}')
        # logger.debug(f'mask \t= \n{mask}')
        return df_races_annotated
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
        """Render results to HTML and return the output path.
        :param series:
        :param is_copy_to_excel: True then save Excel diagnostic copy of html table.
        :returns: path to output file
        """
        template: Template = self.env.get_template("series_race_analytics-template.html")
        table_spec = HTML_TABLES[table_key]
        fleet: FleetType = HTML_TABLES[table_key].fleet
        datetime_signature = datetime.now().astimezone()
        html_head_extra = html_provenance(__distribution_name__)
        # --------------------------------------------------------------
        df_display = self.build_race_level_display_frame(series, table_spec)
        styler = rename_and_build_styler(df_display, table_spec, axis="rows")
        styler = styler.set_table_attributes('class="series-race-analytics"')
        html_table = styler.to_html()
        # ==============================================================
        if is_copy_to_excel:
            path_temp: Path = self._path(f"{self.filename}")
            tmp_path = path_temp.with_name(f"z{path_temp.stem}-tmp.xlsx")
            # df_display = df_display.astype(object).fillna("")
            df_display = df_display.fillna("")
            # Tidy ALL times prior to display:
            df_display = df_display.map(format_time)
            s = rename_and_build_styler(df_display, table_spec, axis="rows")
            s.to_excel(tmp_path, engine="openpyxl")
            logger.debug(f'"{tmp_path}" created!')
        # ==============================================================
        # Change any empty event values to None which will render as empty.
        event_row0 = series.event.df.iloc[0]
        event_row0_display = {
            col: (None if pd.isna(event_row0[col]) else event_row0[col])
            for col in series.event.df.columns
        }
        # --------------------------------------------------------------
        html: str = template.render(
            # series=series,
            event_title=event_row0_display[Col.EVENT_TITLE],
            event_subtitle=event_row0_display[Col.EVENT_SUBTITLE],
            event_venue=event_row0_display[Col.EVENT_VENUE],
            processed_date = datetime_signature.isoformat(),
            created_date = datetime_signature.strftime("Generated on %d %b %Y at %H:%M (%Z)."),
            html_head_extra = html_head_extra,
            #fleet="Scratch" if fleet == FleetType.SCRATCH else "Handicap",
            table=html_table,
            footnote=(table_spec.footnote if table_spec.footnote else "")
            + "* \n"
            # + ("* \n")
            # + "* NC means Not Counted and is treated like DNC.  Raced but not included in this series calculation."
        )
        # --------------------------------------------------------------
        path: Path = self._path(f"{self.filename}")
        path.write_text(html, encoding="utf-8")
        # ==============================================================
        return path


    def build_race_level_display_frame(self, series: Series,
                            table_spec: HtmlResultTableSpec) -> pd.DataFrame:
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
        df_display = build_race_stats_frame(df_races, table_spec)
        return df_display

    def build_styler_universal_OLD(self, df: DataFrame, table_spec: HtmlResultTableSpec,
                     axis = "rows") -> Styler:
        """
        Build a Pandas Styler for a display DataFrame.
        Automatically detects race columns using regex.
        """
        col_spec_cols: list[Col] = (
            # (Col.RANK,) +
            table_spec.competitor_cols +
            table_spec.race_cols +
            table_spec.series_cols
        )
        # Rename
        rename_map = rename_canonical_to_display(col_spec_cols)
        df = df.rename(columns=rename_map)

        col_specs: list[ColumnSpec] = [HTML_COLUMN_SPECS[col] for col in col_spec_cols]

        styler: Styler = df.style
        hidden_labels: list[tuple[str, str]] = []

        # --------------------------------------------------------------
        # IMPORTANT: collect ALL formatters first (Styler.format is NOT additive)
        formatters: dict[tuple[str, str], str] = {}

        # Holder for cell (table data) css class strings.
        df_td_classes = pd.DataFrame("", index=df.index, columns=df.columns)

        logger.warning('FIXME: Make it work properly for all frame types.')
        # Find which col_specs match DataFrame cols/rows headers/labels:
        for col_spec in col_specs:
            labels = df.columns if axis == "columns" else df.index
            mask = match_labels(labels, col_spec)
            # mask = (labels == col_spec.display_name)
            logger.debug(f'labels \t= \n{labels}')
            logger.debug(f'mask \t= \n{mask}')

            # cols_OLD = match_columns(df.columns, col_spec)
            if not mask.any():
                continue
            if col_spec.css_class:
                if axis == "columns":
                    df_td_classes.loc[:, mask] = (
                        df_td_classes.loc[:, mask].astype(str) + f" {col_spec.css_class}"
                    )
                else:
                    df_td_classes.loc[mask, :] = (
                        df_td_classes.loc[mask, :].astype(str) + f" {col_spec.css_class}"
                    )

            if col_spec.fmt:
                # Apply a format to matching columns/rows:
                if axis == "columns":
                    for col in df.columns[mask]:
                        formatters[col] = col_spec.fmt  # type: ignore
                else:
                    for row in df.index[mask]:
                        formatters[row] = col_spec.fmt # type: ignore

            if not col_spec.is_visible:
                if axis == "columns":
                    hidden_labels.extend(df.columns[mask])
                else:
                    hidden_labels.extend(df.index[mask])

        # ==============================================================
        logger.debug("Formatter keys:\n%s", list(formatters.keys()))
        logger.debug(f'formatters \t= \n{formatters}')
        # --------------------------------------------------------------
        # Apply Formatters ONCE for whole dataframe (critical fix)
        if axis == "columns":
            styler.format(formatters, na_rep="") # type: ignore
        else:
            idx = pd.IndexSlice
            for label, fmt in formatters.items():
                styler.format(fmt, subset=idx[label, :], na_rep="")

        # Apply classes:
        styler.set_td_classes(df_td_classes)
        # with pd.option_context("display.max_rows", 10, "display.max_columns", None, "display.width", 0, "display.max_colwidth", None, "display.precision", 3, "display.expand_frame_repr", False): # yapf: disable
        #     logger.debug(f'td_classes \t= \n{td_classes}')

        if hidden_labels:
            #logger.debug(f'HIDING! hidden_cols\t= \n{hidden_cols}')
            styler.hide(subset=hidden_labels, axis=1 if axis=="columns" else 0)

        # Hide the index column in rendered output
        if axis == "columns":
            styler.hide(axis="index")

        # styler.set_properties(subset=[("Competitor","Boat Name") **{"text-align": "left"})

        styler.set_table_styles(TABLE_STYLES) # type: ignore

        # logger.debug(f'styler.to_html() \t= {styler.to_html()}')
        return styler


    # def build_styler_OLD(self, df: DataFrame, table_spec: HtmlResultTableSpec) -> Styler:
    #     """
    #     Build a Pandas Styler for a display DataFrame.
    #     Automatically detects race columns using regex.
    #     """
    #     col_spec_cols: list[Col] = (
    #         # (Col.RANK,) +
    #         table_spec.competitor_cols +
    #         table_spec.race_cols +
    #         table_spec.series_cols
    #     )
    #     # Rename
    #     rename_map = rename_canonical_to_display(col_spec_cols)
    #     df = df.rename(columns=rename_map)

    #     col_specs: list[ColumnSpec] = [HTML_COLUMN_SPECS[col] for col in col_spec_cols]

    #     styler: Styler = df.style
    #     hidden_cols: list[tuple[str, str]] = []

    #     # --------------------------------------------------------------
    #     # IMPORTANT: collect ALL formatters first (Styler.format is NOT additive)
    #     formatters: dict[tuple[str, str], str] = {}

    #     # Holder for cell (table data) css class strings.
    #     df_td_classes = pd.DataFrame("", index=df.index, columns=df.columns)

    #     for col_spec in col_specs:
    #         cols = match_columns(df.columns, col_spec)
    #         if not cols.any():
    #             continue
    #         if col_spec.css_class:
    #             df_td_classes.loc[:, cols] = (
    #                 df_td_classes.loc[:, cols].astype(str) + f" {col_spec.css_class}")
    #         # Apply a format:
    #         if col_spec.fmt:
    #             for col in df.columns[cols]:
    #                 formatters[col] = col_spec.fmt # type: ignore

    #         if not col_spec.is_visible:
    #             hidden_cols.extend(df.columns[cols])

    #     # ==============================================================
    #     # logger.debug("Formatter keys:\n%s", list(formatters.keys()))
    #     # logger.debug(f'formatters.keys() \t= \n{formatters}')
    #     # --------------------------------------------------------------
    #     # Apply Formatters ONCE for whole dataframe (critical fix)
    #     if formatters:
    #         #logger.debug(f'APPLYING FORMATTERS \t= \n{formatters}')
    #         styler.format(formatters, na_rep="") # type: ignore

    #     # Apply classes:
    #     styler.set_td_classes(df_td_classes)
    #     # with pd.option_context("display.max_rows", 10, "display.max_columns", None, "display.width", 0, "display.max_colwidth", None, "display.precision", 3, "display.expand_frame_repr", False): # yapf: disable
    #     #     logger.debug(f'td_classes \t= \n{td_classes}')

    #     if hidden_cols:
    #         #logger.debug(f'HIDING! hidden_cols\t= \n{hidden_cols}')
    #         # styler.hide(columns=hidden_cols)
    #         styler.hide(subset=hidden_cols, axis=1)

    #     # Hide the index column in rendered output
    #     styler.hide(axis="index")

    #     # styler.set_properties(subset=[("Competitor","Boat Name") **{"text-align": "left"})

    #     styler.set_table_styles(TABLE_STYLES) # type: ignore

    #     # logger.debug(f'styler.to_html() \t= {styler.to_html()}')
    #     return styler


    def score(
        self,
        series: Series,
        table_spec: HtmlResultTableSpec,
    ):
        fleet = table_spec.fleet
        # (scratch_scores, handicap_scores,
        #  df_races_annotated) = series.score_series()
        if fleet is FleetType.HANDICAP:
            df_scores = series.series_scores_handicap.df_scores
        else:
            df_scores = series.series_scores_scratch.df_scores
        df_races_annotated = self.add_compact_points_column(series.df_races_scored, fleet=fleet)
        # with pd.option_context("display.max_rows", None, "display.max_columns", None, "display.width", 0, "display.max_colwidth", None, "display.precision", 3, "display.expand_frame_repr", False): # yapf: disable
        #     logger.debug(f'Handicap? = {fleet is FleetType.HANDICAP}; df_races_annotated \t= \n{df_races_annotated}')

        return df_scores, df_races_annotated


    def add_compact_points_column(self, df_races_annotated: pd.DataFrame, fleet: FleetType) -> pd.DataFrame:
        """Add COMPACT_RACE_POINTS HTML scoring column to races for display
        :param df_races_annotated: 
        :param fleet: 
        :returns: 

        """
        placing_col = canonical(SemanticCol.RACE_PLACE, fleet=fleet)
        compact_points_col = canonical(SemanticCol.COMPACT_RACE_POINTS, fleet=fleet)
        corrected_points_col = canonical(SemanticCol.CORRECTED_RACE_POINTS, fleet=fleet)
        # Initialise:
        df_races_annotated[compact_points_col] = "" # df_races_annotated[corrected_points_col].astype(str)
        # Get numberic values:
        mask_numeric = pd.Series(pd.notna(pd.to_numeric(df_races_annotated[placing_col], errors="coerce")))
        df_races_annotated.loc[mask_numeric, compact_points_col] = df_races_annotated.loc[mask_numeric, corrected_points_col].astype(str)
        mask_code = ~mask_numeric
        df_races_annotated.loc[mask_code, compact_points_col] = (
            df_races_annotated.loc[mask_code, corrected_points_col].astype(str) + "<br>" + # "\n" doesn't work.
            df_races_annotated.loc[mask_code, placing_col])

        # logger.debug(f'df_races_annotated[Col.SCORING_CODE] \t= \n{df_races_annotated[Col.SCORING_CODE]}')
        # logger.debug(f'df_races_annotated.loc[mask, compact_points_col] \t= \n{df_races_annotated.loc[mask, compact_points_col]}')
        # logger.debug(f'mask \t= \n{mask}')
        return df_races_annotated
