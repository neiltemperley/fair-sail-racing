import logging
import re
import sys
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path

import pandas as pd
from jinja2 import Environment, FileSystemLoader, Template
from pandas import DataFrame
from pandas.io.formats.style import Styler
from sail_racing import __distribution_name__

from ..columns.html import (HTML_COLUMN_SPECS, ColumnSpec, html_colspec,
                            rename_canonical_to_display)
from ..columns.semantic import SemanticCol, canonical, resolve_col
from ..series import Series
from ..utils import FleetType, format_time
from .base import Exporter
from .html_tables import (HTML_TABLES, TABLE_STYLES, Col, HtmlTableSpec,
                          apply_column_kinds, html_provenance)

# from sail_racing.excel.specs.discards import DISCARDS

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
RACE_PATTERN = r"^(R|Race )\d+$"  # Matches "R1", "R2", "Race 1", etc.


def pivot_and_merge_competitors(
    df_races: pd.DataFrame,
    df_competitors: pd.DataFrame,
    race_colspecs: dict[Col, ColumnSpec],
    competitor_colspecs: dict[Col, ColumnSpec],
):
    """
    Adjust competitors to be multi-index and merge with 
    pivoted race data so races appear side-by-side
    Usage:
        for race_num in df_pivot.columns.levels[0]:
           col_tuples = [col for col in df_pivot.columns if col[0] == race_num]
    NOTE: PIVOT REQUIRES UNIQUE DISPLAY NAMES!!
    :param df_races: 
    :param df_competitors: 
    :param race_cols: Col enums to display
    :param competitor_cols: Col enums to display
    :returns: Multi-index results frame with competitors and races.

    """
    df_competitors = df_competitors.copy()  # don't trash competitors
    # --------------------------------------------------------------
    competitor_cols: list[str] = [c for c, _ in competitor_colspecs.items()]
    race_cols: list[str] = [c for c, _ in race_colspecs.items()]
    # Safety.  An empty value creates an empty column label after pivot.
    race_cols = [c for c in race_cols if c and c.strip()]
    # --------------------------------------------------------------
    df_reset = df_races.reset_index()
    df_pivot = df_reset.pivot_table(
        index=Col.ID, columns=Col.RACE_NO, values=race_cols, aggfunc="first"
    )  # Now access by tuple (metric [e.g. Points], Col.RACE_NO)

    # WARNING: Some items will be coerced to object by pivot!! This may depend on column content!
    # Fix the typing of all columns after pivot:
    apply_column_kinds(df_pivot, race_colspecs)

    # logger.debug(f'df_pivot.index.names \t= \n{df_pivot.index.names}')
    # logger.debug(f'df_pivot.columns \t= \n{df_pivot.columns}')
    # logger.debug(f'df_pivot.columns.names \t= \n{df_pivot.columns.names}')
    # logger.debug(f'df_pivot.types \t= \n{df_pivot.dtypes}') # or df.dtypes["A"]

    # --------------------------------------------------------------
    # Note: Metric is the name for any per-race data like Col.ELAPSED_TIME:
    df_pivot = (
        df_pivot  #
        .swaplevel(0, 1, axis=1)  # Change to (Col.RACE_NO, metric)
        .reindex(race_cols, axis=1,
                 level=1)  # Reindex without caring about order
        .sort_index(axis=1, level=0)  # Sort to physically group
        .reindex(race_cols, axis=1,
                 level=1)  # Order the metrics inside each race
        .rename_axis([Col.RACE_NO, "Metric"], axis=1)  # Required by styler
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
    df_meta.columns = pd.MultiIndex.from_tuples([("Competitor", col)
                                                 for col in df_meta.columns],
                                                names=df_pivot.columns.names)
    df_display = df_meta.join(df_pivot, how="left")
    # --------------------------------------------------------------
    # Safety not to get empty columns that confuses styler.
    df_display.columns = df_display.columns.remove_unused_levels()

    # with pd.option_context("display.max_rows", None, "display.max_columns", None, "display.width", 0, "display.max_colwidth", None, "display.precision", 3, "display.expand_frame_repr", False): # yapf: disable
    #     logger.debug(f'df_display \t= \n{df_display}')
    #     logger.debug(f'df_display.types \t= {df_display.dtypes}')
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
    :param columns: 
    :param spec: 
    :returns: 
    """
    lvl0 = columns.get_level_values(0).astype(str)
    lvl1 = columns.get_level_values(1)

    if spec.group == "_Race":
        return lvl0.str.match(RACE_PATTERN) & (lvl1 == spec.label)

    return (lvl0 == spec.group) & (lvl1 == spec.label)


def build_styler(df: DataFrame, table_spec: HtmlTableSpec) -> Styler:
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
    col_spec_cols: tuple[Col, ...] = (
        (Col.RANK,) +
        table_spec.competitor_cols +
        table_spec.race_cols +
        (resolve_col(SemanticCol.NET_POINTS, fleet=table_spec.fleet),)
    )
    renamer = rename_canonical_to_display(col_spec_cols)
    df = df.rename(columns=renamer)

    col_specs: list[ColumnSpec] = [HTML_COLUMN_SPECS[col] for col in col_spec_cols]

    discard_col: str = html_colspec(SemanticCol.RACE_DISCARD, fleet=table_spec.fleet).label
    #logger.debug(f'discard_col \t= {discard_col!r}')

    # These columns get the discard style applied:
    race_cols_to_discard_style: list[str] = [
        HTML_COLUMN_SPECS[resolve_col(SemanticCol.RACE_POINTS, fleet=table_spec.fleet)].label,
        HTML_COLUMN_SPECS[resolve_col(SemanticCol.CORRECTED_RACE_POINTS, fleet=table_spec.fleet)].label,
        HTML_COLUMN_SPECS[resolve_col(SemanticCol.COMPACT_RACE_POINTS, fleet=table_spec.fleet)].label,
    ]
    # logger.debug(f'race_cols_to_discard_style \t= {race_cols_to_discard_style}')

    styler: Styler = df.style
    hidden_cols: list[tuple[str, str]] = []

    # --------------------------------------------------------------
    # IMPORTANT: collect ALL formatters first (Styler.format is NOT additive)
    formatters: dict[tuple[str, str], str] = {}

    # Holder for cell (table data) css class strings.
    df_td_classes = pd.DataFrame("", index=df.index, columns=df.columns)

    # logger.debug(f'specs \t= \n{specs}')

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

        mask = df[discard_key] == True
        df_td_classes.loc[mask, key] += " discard"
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



# def build_styler_OLD(df: DataFrame, table_spec: HtmlTableSpec) -> Styler:
#     """
#     Build a Pandas Styler for a display DataFrame.
#     Automatically detects race columns using regex.
#     """
#     # specs: list[ColumnSpecDEPRECATED] = (
#     #     [COLUMN_SPECS[Col.RANK][table_spec.fleet]]
#     #     + get_col_specs(table_spec.competitor_columns, table_spec.fleet)
#     #     + get_col_specs(table_spec.race_columns, table_spec.fleet)
#     #     + [COLUMN_SPECS[Col.NET_POINTS][table_spec.fleet]]
#     # )
#     col_specs: list[ColumnSpec] = (
#         [html_colspec(Col.RANK, fleet=table_spec.fleet)]
#         + html_colspecs(table_spec.competitor_cols, table_spec.fleet)
#         + html_colspecs(table_spec.race_cols, table_spec.fleet)
#         + [html_colspec(SemanticCol.NET_POINTS,fleet=table_spec.fleet)]
#     )
#     # logger.debug(f'specs \t= \n{[c.label for c in specs]}')

#     # with pd.option_context("display.max_rows", 10, "display.max_columns", None, "display.width", 0, "display.max_colwidth", None, "display.precision", 3, "display.expand_frame_repr", False): # yapf: disable
#     #     logger.debug(f'df \t= \n{df}')
#     # logger.debug(f'df.types \t= \n{df.dtypes}') # or df.dtypes["A"]
#     # logger.debug(f'df.index.names \t= \n{df.index.names}')
#     # logger.debug(f'df.columns \t= \n{df.columns}')
#     # logger.debug(f'df.columns.names \t= \n{df.columns.names}')

#     discard_col: str = html_colspec(SemanticCol.RACE_DISCARD, fleet=table_spec.fleet).label
#     #logger.debug(f'discard_col \t= {discard_col!r}')

#     # These columns get the discard style applied:
#     race_cols_to_discard_style: list[str] = [
#         HTML_COLUMN_SPECS[resolve_col(SemanticCol.RACE_POINTS, fleet=table_spec.fleet)].label,
#         HTML_COLUMN_SPECS[resolve_col(SemanticCol.CORRECTED_RACE_POINTS, fleet=table_spec.fleet)].label,
#         HTML_COLUMN_SPECS[resolve_col(SemanticCol.COMPACT_RACE_POINTS, fleet=table_spec.fleet)].label,
#     ]
#     # logger.debug(f'race_cols_to_discard_style \t= {race_cols_to_discard_style}')

#     styler: Styler = df.style
#     hidden_cols: list[tuple[str, str]] = []

#     # --------------------------------------------------------------
#     # IMPORTANT: collect ALL formatters first (Styler.format is NOT additive)
#     formatters: dict[tuple[str, str], str] = {}

#     # Holder for cell (table data) css class strings.
#     df_td_classes = pd.DataFrame("", index=df.index, columns=df.columns)

#     # logger.debug(f'specs \t= \n{specs}')

#     for col_spec in col_specs:
#         cols = match_columns(df.columns, col_spec)
#         # if spec.label == "Pre-Series Hcp":
#         #     logger.warning('FIXME: Remove PDB!')
#         #     import pdb; pdb.set_trace()  #### FIXME PDB ##
#         ## yapf: disable

#         if not cols.any():
#             continue
#         if col_spec.css_class:
#             df_td_classes.loc[:, cols] = (
#                 df_td_classes.loc[:, cols].astype(str) + f" {col_spec.css_class}"
#             )
#         # Apply a format:
#         if col_spec.fmt:
#             for col in df.columns[cols]:
#                 formatters[col] = col_spec.fmt # type: ignore

#         if not col_spec.is_visible:
#             hidden_cols.extend(df.columns[cols])

#     # Style discarded columns:
#     for race_no, metric in df.columns:
#         if not re.match(RACE_PATTERN, str(race_no)): # FIXME? Maybe be a weakness.
#             continue

#         key = (race_no, metric)
#         discard_key = (race_no, discard_col)

#         if key[1] not in race_cols_to_discard_style:
#             # logger.debug(f'key[1] \t= \n{key[1]} not in {race_cols_to_discard_style}')
#             continue

#         if discard_key not in df.columns:
#             raise ValueError(
#                 f"Discard column {discard_key} not found in:\n{df.columns}\n"
#                 f"  Add a Discard column to HTML_TABLES HtmlTableSpec(... race_cols=)!"
#             )

#         mask = df[discard_key] == True
#         df_td_classes.loc[mask, key] += " discard"
#         # logger.debug(f'### Found discard! mask \t= \n{mask}')

#     # --------------------------------------------------------------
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



@dataclass
class HTMLResultsExporter(Exporter):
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
    ) -> Path:
        """Render series results to HTML and return the output path.
        :param series: 
        :param fleet: FleetType.SCRATCH OR FleetType.HANDICAP
        :param display_cols: ("Elapsed", "Discard", "Points", "Place")
        OR ("Elapsed", "Discard", "Handicap Points", "Handicap Place")
        :param competitor_columns: (Col.SAIL_NO, "Boat Name", "Skipper", "Crew")
        :returns: path to output file
        """
        template: Template = self.env.get_template("series_results-template.html")
        table_spec = HTML_TABLES[table_key]
        fleet: FleetType = HTML_TABLES[table_key].fleet
        df_display = self.build_display_frame(series, table_spec)
        ts = datetime.now().astimezone()
        # --------------------------------------------------------------
        styler = build_styler(df_display, table_spec)
        # with pd.option_context("display.max_rows", 10, "display.max_columns", None, "display.width", 0, "display.max_colwidth", None, "display.precision", 3, "display.expand_frame_repr", False): # yapf: disable
        #     logger.debug(f'styler \t= \n{styler}')
        html_table = styler.to_html()
        #
        # --------------------------------------------------------------
        path_temp: Path = self._path(f"{self.filename}")
        tmp_path = path_temp.with_name(f"z{path_temp.stem}-tmp.xlsx")
        # df_display = df_display.astype(object).fillna("")
        df_display = df_display.fillna("")
        # Tidy ALL times prior to display:
        df_display = df_display.map(format_time)
        s = build_styler(df_display, table_spec)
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


    def build_display_frame(self, series: Series,
                            table_spec: HtmlTableSpec) -> pd.DataFrame:
        """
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
        # ==============================================================
        # RESHAPE
        # --------------------------------------------------------------
        # NOTE: Column order matches table_spec.XXXX_columns order!
        # Identify per-race data columns (exclude index levels)
        # --------------------------------------------------------------
        df_competitors = series.df_competitors.copy()
        df_races = df_races.copy()
        # race_cols = table_spec.race_cols
        # Only display registered competitors:
        df_registered = df_competitors.loc[df_competitors[Col.REGISTERED]].copy()
        race_colspecs = {
            c: HTML_COLUMN_SPECS[c]
            for c in table_spec.race_cols if c in df_races.columns}
        competitor_colspecs = {
            c: HTML_COLUMN_SPECS[c]
            for c in table_spec.competitor_cols if c in df_competitors.columns}
        # --------------------------------------------------------------
        # NOTE: Pivot requires unique column names!!
        df_display = pivot_and_merge_competitors(df_races,
                                                 df_registered,
                                                 race_colspecs,
                                                 competitor_colspecs)
        # ==============================================================
        # Add series summary columns from df_scores
        rank_colspec = html_colspec(Col.RANK)
        rank_col = (rank_colspec.group, rank_colspec.label)

        if Col.RANK.value in df_scores.columns:
            df_display.insert(
                0,
                rank_col,
                df_scores[Col.RANK],  # type: ignore
            )
        #  col_net_points = resolve_col(SemanticCol.NET_POINTS, fleet=fleet)
        col_net_points = canonical(SemanticCol.NET_POINTS, fleet=fleet)
        points_colspec = html_colspec(SemanticCol.NET_POINTS, fleet=fleet)
        points_col = (points_colspec.group, points_colspec.label)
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

    # def build_display_frame_OLD(self, series: Series,
    #                         table_spec: HtmlTableSpec) -> pd.DataFrame:
    #     """
    #     Assemble full regatta-style DataFrame formatted table with metadata, race data,
    #     and summary columns.
    #     NOTE: Changes from canonical to display names for all columns!!!
    #     No formatting.
    #     :param series:
    #     :param table_spec: Specification for this table.
    #     :returns: display DataFrame with display column names.
    #     """
    #     fleet = table_spec.fleet
    #     df_scores, df_races = self.score(series, table_spec)

    #     # Create compact scoring column
    #     # df_races[Col.COMPACT_RACE_POINTS] = df_races[Col.CORRECTED_RACE_POINTS].astype(str)
    #     # mask = df_races[Col.SCORING_CODE].notna()
    #     # df_races.loc[mask, Col.COMPACT_RACE_POINTS] = df_races.loc[mask, Col.COMPACT_RACE_POINTS] + "\n" + df_races.loc[mask, Col.SCORING_CODE]
    #     # with pd.option_context("display.max_rows", 60, "display.max_columns", None, "display.width", 0, "display.max_colwidth", None, "display.precision", 3, "display.expand_frame_repr", False): # yapf: disable
    #     #     logger.debug(f'df_races \t= \n{df_races}')

    #     # ==============================================================
    #     # RESHAPE
    #     # --------------------------------------------------------------
    #     # NOTE: Column order matches table_spec.XXXX_columns order!
    #     # Identify per-race data columns (exclude index levels)
    #     # --------------------------------------------------------------
    #     # SWITCH FROM CANONICAL TO DISPLAY NAMES:
    #     df_races = df_races.copy()
    #     # logger.debug(f'table_spec.race_columns \t= \n{table_spec.race_cols}')

    #     # race_col_specs = [
    #     #     resolve_column(c, table_spec.fleet)
    #     #     for c in table_spec.race_columns
    #     # ]
    #     race_cols = table_spec.race_cols

    #     race_renamer = rename_canonical_to_display_OLD(race_cols)
    #     df_races = df_races.rename(columns=race_renamer)
    #     # all_race_cols = [spec.display[1] for spec in race_cols]
    #     # race_cols = [c for c in all_race_cols if c in df_races.columns]
    #     race_colspecs = [HTML_COLUMN_SPECS[c] for c in table_spec.race_cols
    #                      if HTML_COLUMN_SPECS[c].label in df_races.columns]
    #     # --------------------------------------------------------------
    #     # SWITCH FROM CANONICAL TO DISPLAY NAMES:
    #     df_competitors = series.df_competitors.copy()

    #     # competitor_cols = table_spec.competitor_cols
    #     # competitor_col_specs = [
    #     #     resolve_column(c, table_spec.fleet)
    #     #     for c in table_spec.competitor_cols
    #     # ]
    #     competitor_renamer = rename_canonical_to_display_OLD(table_spec.competitor_cols)
    #     df_competitors = df_competitors.rename(columns=competitor_renamer)
    #     df_registered = df_competitors.loc[df_competitors[Col.REGISTERED]].copy()

    #     # all_competitor_cols = [spec.display[1] for spec in competitor_col_specs]
    #     # competitor_cols = [c for c in all_competitor_cols if c in df_competitors.columns] # yapf: disable
    #     competitor_colspecs = [HTML_COLUMN_SPECS[c] for c in table_spec.competitor_cols
    #                            if HTML_COLUMN_SPECS[c].label in df_competitors.columns]
    #     # --------------------------------------------------------------
    #     # NOTE: PIVOT REQUIRES UNIQUE DISPLAY NAMES!!
    #     df_display = pivot_and_merge_competitors_OLD(df_races,
    #                                              # df_competitors,
    #                                              df_registered,
    #                                              race_colspecs,
    #                                              competitor_colspecs)
    #     with pd.option_context("display.max_rows", 10, "display.max_columns", None, "display.width", 0, "display.max_colwidth", None, "display.precision", 3, "display.expand_frame_repr", False): # yapf: disable
    #         logger.debug(f'df_display \t= \n{df_display}')
    #     # ==============================================================
    #     # Add series summary columns from df_scores
    #     # NOTE: Take care to switch to display names!
    #     # Add series summary columns from df_scores
    #     # nk = COLUMN_SPECS[Col.RANK][fleet]
    #     rank_colspec = html_colspec(Col.RANK)
    #     rank_col = (rank_colspec.group, rank_colspec.label)

    #     if Col.RANK.value in df_scores.columns:
    #         df_display.insert(
    #             0,
    #             rank_col,
    #             df_scores[Col.RANK],  # type: ignore
    #         )
    #     #  col_net_points = resolve_col(SemanticCol.NET_POINTS, fleet=fleet)
    #     col_net_points = canonical(SemanticCol.NET_POINTS, fleet=fleet)
    #     points_colspec = html_colspec(SemanticCol.NET_POINTS, fleet=fleet)
    #     points_col = (points_colspec.group, points_colspec.label)
    #     if col_net_points in df_scores.columns:
    #         df_display.insert(
    #             len(df_display.columns), # RHS.
    #             points_col,
    #             df_scores[col_net_points],  # type: ignore
    #         )

    #     # Sort by rank if available
    #     if rank_col in df_display.columns:
    #         df_display = df_display.sort_values(rank_col)

    #     # --------------------------------------------------------------
    #     # with pd.option_context("display.max_rows", 10, "display.max_columns", None, "display.width", 0, "display.max_colwidth", None, "display.precision", 3, "display.expand_frame_repr", False): # yapf: disable
    #     #     logger.debug(f'df_display  \t= \n{df_display }')
    #     # logger.debug(f'df_display .types \t= \n{df_display .dtypes}') # or df.dtypes["A"]

    #     return df_display

    def score(
        self,
        series: Series,
        table_spec: HtmlTableSpec,
    ):
        fleet = table_spec.fleet
        (scratch_scores, handicap_scores,
         df_races_annotated) = series.score_series()
        if fleet is FleetType.HANDICAP:
            df_scores = handicap_scores.df_scores
        else:
            df_scores = scratch_scores.df_scores
        df_races_annotated = self.add_compact_points_column(df_races_annotated, fleet=fleet)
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
