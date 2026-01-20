import logging
import re
import sys
from dataclasses import dataclass, field
from pathlib import Path
from datetime import datetime

import pandas as pd
from jinja2 import Environment, FileSystemLoader, Template
from pandas import DataFrame
from pandas.io.formats.style import Styler

from ..columns.html import (HTML_COLUMN_SPECS, ColumnSpec, html_colspec,
                            html_colspecs, rename_canonical_to_display,
                            html_header)
from ..columns.semantic import SemanticCol, canonical, resolve_col
from ..series import Series
from ..utils import FleetType
from .base import Exporter
from .html_tables import (HTML_TABLES, TABLE_STYLES, Col, HtmlTableSpec,
                          apply_column_kinds)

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
    race_colspecs: list[ColumnSpec],
    competitor_colspecs: list[ColumnSpec],
):
    """
    Adjust competitors to be multi-index and merge with 
    pivoted race data so races appear side-by-side
    Usage:
        for race_num in df_pivot.columns.levels[0]:
           col_tuples = [col for col in df_pivot.columns if col[0] == race_num]
    :param df_races: 
    :param df_competitors: 
    :param race_cols: Col enums to display
    :param competitor_cols: Col enums to display
    :returns: Multi-index results frame with competitors and races.

    """
    df_competitors = df_competitors.copy()  # don't trash competitors
    # with pd.option_context("display.max_rows", 10, "display.max_columns", None, "display.width", 0, "display.max_colwidth", None, "display.precision", 3, "display.expand_frame_repr", False): # yapf: disable
    #     logger.debug(f'df_competitors \t= \n{df_competitors}')
    #     logger.debug(f'competitor_cols \t= \n{competitor_cols}')
    # --------------------------------------------------------------
    # NOTE: We use display column names here not canonical!
    race_cols: list[str] = [c.label for c in race_colspecs]
    competitor_cols: list[str] = [c.label for c in competitor_colspecs]
    # logger.debug(f'race_cols \t= \n{race_cols}')
    # logger.debug(f'competitor_cols \t= \n{competitor_cols}')

    # Safety.  An empty value creates an empty column label after pivot.
    race_cols = [c for c in race_cols if c and c.strip()]
    # --------------------------------------------------------------
    df_reset = df_races.reset_index()
    # logger.debug(f'df_reset.types \t= \n{df_reset.dtypes}') # or df.dtypes["A"]
    df_pivot = df_reset.pivot(
        index="ID",
        columns="Race No",
        values=race_cols,
    )  # Now access by tuple (metric [e.g. Points], Race No)

    # WARNING: Some items will be coerced to object by pivot!! This may depend on column content!
    # Fix the typing of all columns after pivot:
    apply_column_kinds(df_pivot, race_colspecs)

    # logger.debug(f'df_pivot.index.names \t= \n{df_pivot.index.names}')
    # logger.debug(f'df_pivot.columns \t= \n{df_pivot.columns}')
    # logger.debug(f'df_pivot.columns.names \t= \n{df_pivot.columns.names}')
    # logger.debug(f'df_pivot.types \t= \n{df_pivot.dtypes}') # or df.dtypes["A"]


    # Note: Metric is the name for any per-race data like "Elapsed Time":
    df_pivot = (
        df_pivot  #
        .swaplevel(0, 1, axis=1)  # Change to (Race No, metric)
        .reindex(race_cols, axis=1,
                 level=1)  # Reindex without caring about order
        .sort_index(axis=1, level=0)  # Sort to physically group
        .reindex(race_cols, axis=1, level=1)  # Order the metrics inside each race
        .rename_axis(["Race No", "Metric"], axis=1)  # Required by styler
    )
    # logger.debug(f'df_pivot.types \t= \n{df_pivot.dtypes}') # or df.dtypes["A"]
    # logger.debug(f'df_pivot.index.names \t= \n{df_pivot.index.names}')
    # logger.debug(f'df_pivot.columns \t= \n{df_pivot.columns}')
    # logger.debug(f'df_pivot.columns.names \t= \n{df_pivot.columns.names}')

    # Safety not to get empty columns that confuses styler.
    # df_pivot.columns = df_pivot.columns.remove_unused_levels()

    # --------------------------------------------------------------
    # Change Race No index to R1, R2 etc:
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
    # df_meta.columns = df_meta.columns.set_names(["Race No", "Metric"])
    df_display = df_meta.join(df_pivot, how="left")
    # --------------------------------------------------------------
    # Safety not to get empty columns that confuses styler.
    df_display.columns = df_display.columns.remove_unused_levels()

    # with pd.option_context("display.max_rows", None, "display.max_columns", None, "display.width", 0, "display.max_colwidth", None, "display.precision", 3, "display.expand_frame_repr", False): # yapf: disable
    #     logger.debug(f'df_display \t= \n{df_display}')
    #     logger.debug(
    #         f'df_display.types \t= {df_display.dtypes}')  # or omit ["A"]
    # --------------------------------------------------------------
    return pd.DataFrame(df_display)



def get_race_nos(df: pd.DataFrame, pattern: str = r"^R\d+$") -> list[str]:
    """
    Extract Race No values from the first level of a pivoted MultiIndex DataFrame.

    :param df: Pivoted DataFrame with MultiIndex columns (Race No, Metric)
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
    specs: list[ColumnSpec] = (
        [html_colspec(Col.RANK, fleet=table_spec.fleet)]
        # [get_column_spec_DEPRECATED(Col.RANK, fleet=table_spec.fleet)]
        + html_colspecs(table_spec.competitor_cols, table_spec.fleet)
        + html_colspecs(table_spec.race_cols, table_spec.fleet)
        + [html_colspec(SemanticCol.NET_POINTS,fleet=table_spec.fleet)]
        # + [get_column_spec_DEPRECATED(Col.NET_POINTS,fleet=table_spec.fleet)]
    )
    # logger.debug(f'specs \t= \n{[c.label for c in specs]}')

    # with pd.option_context("display.max_rows", 10, "display.max_columns", None, "display.width", 0, "display.max_colwidth", None, "display.precision", 3, "display.expand_frame_repr", False): # yapf: disable
    #     logger.debug(f'df \t= \n{df}')
    # logger.debug(f'df.types \t= \n{df.dtypes}') # or df.dtypes["A"]
    # logger.debug(f'df.index.names \t= \n{df.index.names}')
    # logger.debug(f'df.columns \t= \n{df.columns}')
    # logger.debug(f'df.columns.names \t= \n{df.columns.names}')

    discard_col: str = html_colspec(SemanticCol.RACE_DISCARD, fleet=table_spec.fleet).label

    # )HTML_COLUMN_SPECS[discard_c].label # display name

    # logger.debug(f'discard_col \t= {discard_col}')
    # logger.debug(f'resolve_col(SemanticCol.POINTS, fleet=table_spec.fleet) \t= {resolve_col(SemanticCol.RACE_POINTS, fleet=table_spec.fleet)}')

    logger.debug('FIXME: Maybe extend this list')
    race_cols_to_discard_style: list[str] = [
        HTML_COLUMN_SPECS[resolve_col(SemanticCol.RACE_POINTS, fleet=table_spec.fleet)].label,
    ]


    # logger.debug(f'race_cols_to_style \t= {race_cols_to_style}')

    styler: Styler = df.style
    hidden_cols: list[tuple[str, str]] = []

    # --------------------------------------------------------------
    # IMPORTANT: collect ALL formatters first (Styler.format is NOT additive)
    formatters: dict[tuple[str, str], str] = {}

    # Holder for cell (table data) css class strings.
    td_classes = pd.DataFrame("", index=df.index, columns=df.columns)

    # logger.debug(f'specs \t= \n{specs}')

    for spec in specs:
        cols = match_columns(df.columns, spec)
        # if spec.label == "Pre-Series Hcp":
        #     logger.warning('FIXME: Remove PDB!')
        #     import pdb; pdb.set_trace()  #### FIXME PDB ##
        ## yapf: disable

        if not cols.any():
            continue
        if spec.css_class:
            td_classes.loc[:, cols] = (
                td_classes.loc[:, cols].astype(str) + f" {spec.css_class}"
            )
        if spec.fmt:
            for col in df.columns[cols]:
                formatters[col] = spec.fmt # type: ignore

        if not spec.is_visible:
            hidden_cols.extend(df.columns[cols])

    # Style discarded columns:
    for race_no, metric in df.columns:
        if not re.match(RACE_PATTERN, str(race_no)): # FIXME? Maybe be a weakness.
            continue

        key = (race_no, metric)
        discard_key = (race_no, discard_col)
        # discard_key = html_header(html_colspec(SemanticCol.DISCARD, fleet=table_spec.fleet), ra)

        if key[1] not in race_cols_to_discard_style:
            continue

        if discard_key not in df.columns:
            logger.warning(
                f"Discard column {discard_key} not found; skipping CSS for {key}"
            )
            continue

        mask = df[discard_key] == True
        td_classes.loc[mask, key] += " discard"

    # --------------------------------------------------------------
    # logger.debug("Formatter keys:\n%s", list(formatters.keys()))
    # logger.debug(f'formatters.keys() \t= \n{formatters}')
    # --------------------------------------------------------------
    # Apply Formatters ONCE for whole dataframe (critical fix)
    if formatters:
        #logger.debug(f'APPLYING FORMATTERS \t= \n{formatters}')
        styler.format(formatters, na_rep="") # type: ignore

    # Apply classes:
    styler.set_td_classes(td_classes)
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
#     specs: list[ColumnSpecDEPRECATED] = (
#         [COLUMN_SPECS[Col.RANK][table_spec.fleet]]
#         + get_col_specs(table_spec.competitor_columns, table_spec.fleet)
#         + get_col_specs(table_spec.race_columns, table_spec.fleet)
#         + [COLUMN_SPECS[Col.NET_POINTS][table_spec.fleet]]
#     )

#     # with pd.option_context("display.max_rows", 10, "display.max_columns", None, "display.width", 0, "display.max_colwidth", None, "display.precision", 3, "display.expand_frame_repr", False): # yapf: disable
#     #     logger.debug(f'df \t= \n{df}')
#     # logger.debug(f'df.types \t= \n{df.dtypes}') # or df.dtypes["A"]
#     # logger.debug(f'df.index.names \t= \n{df.index.names}')
#     # logger.debug(f'df.columns \t= \n{df.columns}')
#     # logger.debug(f'df.columns.names \t= \n{df.columns.names}')

#     discard_col: str = COLUMN_SPECS[Col.DISCARD][table_spec.fleet].display

#     race_cols_to_style: list[str] = [COLUMN_SPECS[Col.POINTS][table_spec.fleet].display]

#     styler: Styler = df.style
#     hidden_cols: list[tuple[str, str]] = []

#     # --------------------------------------------------------------
#     # IMPORTANT: collect ALL formatters first (Styler.format is NOT additive)
#     formatters: dict[tuple[str, str], str] = {}

#     # Holder for cell (table data) css class strings.
#     td_classes = pd.DataFrame("", index=df.index, columns=df.columns)

#     # logger.debug(f'specs \t= \n{specs}')
#     for spec in specs:
#         group, label = spec.display

#         # --- column matching ---
#         if group == "Race":
#             cols = (
#                 df.columns.get_level_values(0).astype(str).str.match(RACE_PATTERN)
#                 & (df.columns.get_level_values(1) == label)
#             )
#         else:
#             cols = (
#                 (df.columns.get_level_values(0) == group)
#                 & (df.columns.get_level_values(1) == label)
#             )
#         if not cols.any():
#             continue
#         # --- CSS classes ---
#         if spec.css_class:
#             td_classes.loc[:, cols] = (
#                 td_classes.loc[:, cols].astype(str) + f" {spec.css_class}"
#             )

#         # # --- formatting ---
#         # if spec.fmt:
#         #     formatters[key] = spec.fmt # type: ignore # build dict

#         #     styler = styler.format(
#         #         spec.fmt,
#         #         subset=pd.IndexSlice[:, df.columns[cols]],
#         #     )

#     for spec in specs:
#         group, label = spec.display
#         # logger.debug(f'spec \t= {spec}')
#         # Loop over all columns in the DataFrame
#         # Apply generic column styling to all columns:
#         for col in df.columns:
#             race_no, metric = col  # get level name tuples.
#             # logger.debug(f'spec = {spec}col \t= {col}')
#             # Determine if this column is a race column
#             is_race_col = bool(re.match(RACE_PATTERN, str(race_no))) and spec.display[0] == "Race"


#             # Non-race columns
#             if not is_race_col and not spec.display[0] == "Race":
#                 key = spec.display_key()
#                 if key != col:
#                     # logger.debug(f'col and key \t= {col} and {key}')
#                     continue
#                 # if spec.css_class:
#                 #     td_classes.loc[:, key] += f" {spec.css_class}" # all rows in column "key"
#             else:
#                 # Race column: match metric name
#                 if metric != spec.display:
#                     # logger.debug(f'metric = {metric}; \tspec.display = {spec.display}')
#                     continue
#                 # ==============================================================
#                 # Legit race column:
#                 key = col
#                 #logger.debug(f'MATCH! metric = {metric}; \tspec.display = {spec.display}')
#                 #logger.debug(f'key \t= {key}')
#                 # --------------------------------------------------------------
#                 # APPLY DISCARD STYLING (row-wise)
#                 race_no, _ = key
#                 discard_key = (race_no, discard_col)

#                 if key[1] in race_cols_to_style:
#                     if discard_key in df.columns:
#                         mask = df[discard_key] == True
#                         # logger.debug(f"Discard mask for {key}:\n{mask}")
#                         # Append "discard" class string for cells of matching rows in this column
#                         td_classes.loc[mask, key] += " discard"
#                     else:
#                         logger.warning(
#                             f"Discard column {discard_key} not found; skipping CSS for {key}"
#                         )
#                 else:
#                     # logger.debug(
#                     #     f"Skipping discard styling for column {key} (not in allowed list)."
#                     # )
#                     pass

#             # --------------------------------------------------------------
#             # Apply formatting (COLLECT, do NOT apply yet)
#             if spec.fmt is not None:
#                 # logger.debug(f'STYLING! key = {key}; \tspec.fmt = {spec.fmt}')
#                 # logger.debug(f'df[key].dtype \t= {df[key].dtype}')
#                 # Coerce dtype for presentation (required for Styler.format)
#                 # df[key] = df[key].astype(float)
#                 formatters[key] = spec.fmt # type: ignore # build dict

#             # Track hidden columns
#             if not spec.is_visible:
#                 hidden_cols.append(key)

#     # --------------------------------------------------------------
#     # Apply Formatters ONCE for whole dataframe (critical fix)
#     if formatters:
#         #logger.debug(f'APPLYING FORMATTERS \t= \n{formatters}')
#         styler.format(formatters, na_rep="") # type: ignore

#     # Apply classes:
#     styler.set_td_classes(td_classes)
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
        :param competitor_columns: ("Sail No", "Boat Name", "Skipper", "Crew")
        :returns: path to output file
        """
        table_spec = HTML_TABLES[table_key]
        fleet: FleetType = HTML_TABLES[table_key].fleet
        df_display = self.build_display_frame(series, table_spec)
        ts = datetime.now().astimezone()
        # --------------------------------------------------------------
        styler = build_styler(df_display, table_spec)
        # with pd.option_context("display.max_rows", 10, "display.max_columns", None, "display.width", 0, "display.max_colwidth", None, "display.precision", 3, "display.expand_frame_repr", False): # yapf: disable
        #     logger.debug(f'styler \t= \n{styler}')
        html_table = styler.to_html()
        # ==============================================================
        template: Template = self.env.get_template("series_results.html")
        # with pd.option_context("display.max_rows", 10, "display.max_columns", None, "display.width", 0, "display.max_colwidth", None, "display.precision", 3, "display.expand_frame_repr", False): # yapf: disable
        #     logger.debug(f'series.event.df \t= \n{series.event.df}')
        #     logger.debug(f'colcanonical(Col.EVENT_VENUE, fleet) \t= {colcanonical(Col.EVENT_VENUE, fleet)}')

        # Change any empty event values to None which will render as empty.
        event_row0 = series.event.df.iloc[0]
        event_row0_display = {
            col: (None if pd.isna(event_row0[col]) else event_row0[col])
            for col in series.event.df.columns
        }
        html: str = template.render(
            # series=series,
            event_title=event_row0_display[canonical(Col.EVENT_TITLE)],
            event_subtitle=event_row0_display[canonical(Col.EVENT_SUBTITLE)],
            event_venue=event_row0_display[canonical(Col.EVENT_VENUE)],
            # event_date="Start",
            # status="Preliminary Results",
            processed_date = ts.isoformat(),
            generator = "SailRacing",
            created_date = ts.strftime("Generated on %d %b %Y at %H:%M (%Z)."),
            fleet="Scratch" if fleet == FleetType.SCRATCH else "Handicap",
            table=html_table,
            footnote="* Discarded results are shown in brackets.\n"
            + ("* HER means Handicap Establishment Race. Race(s) used to calculate a valid handicap; awarded maximum points and typically discarded.\n" if fleet is FleetType.HANDICAP else "")
            + "* NC means Not Counted and is treated like DNC.  Raced but not included in this series calculation."
        )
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

        # with pd.option_context("display.max_rows", 20, "display.max_columns", None, "display.width", 0, "display.max_colwidth", None, "display.precision", 3, "display.expand_frame_repr", False): # yapf: disable
        #     logger.debug(f'df_races \t= \n{df_races}')
        # ==============================================================
        # RESHAPE
        # --------------------------------------------------------------
        # NOTE: Column order matches table_spec.XXXX_columns order!
        # Identify per-race data columns (exclude index levels)
        # --------------------------------------------------------------
        # SWITCH FROM CANONICAL TO DISPLAY NAMES:
        df_races = df_races.copy()
        # logger.debug(f'table_spec.race_columns \t= \n{table_spec.race_cols}')

        # race_col_specs = [
        #     resolve_column(c, table_spec.fleet)
        #     for c in table_spec.race_columns
        # ]
        race_cols = table_spec.race_cols

        race_renamer = rename_canonical_to_display(race_cols)
        df_races = df_races.rename(columns=race_renamer)
        # all_race_cols = [spec.display[1] for spec in race_cols]
        # race_cols = [c for c in all_race_cols if c in df_races.columns]
        race_colspecs = [HTML_COLUMN_SPECS[c] for c in table_spec.race_cols
                         if HTML_COLUMN_SPECS[c].label in df_races.columns]
        # --------------------------------------------------------------
        # SWITCH FROM CANONICAL TO DISPLAY NAMES:
        df_competitors = series.df_competitors.copy()

        # competitor_cols = table_spec.competitor_cols
        # competitor_col_specs = [
        #     resolve_column(c, table_spec.fleet)
        #     for c in table_spec.competitor_cols
        # ]
        competitor_renamer = rename_canonical_to_display(table_spec.competitor_cols)
        df_competitors = df_competitors.rename(columns=competitor_renamer)
        # all_competitor_cols = [spec.display[1] for spec in competitor_col_specs]
        # competitor_cols = [c for c in all_competitor_cols if c in df_competitors.columns] # yapf: disable
        competitor_colspecs = [HTML_COLUMN_SPECS[c] for c in table_spec.competitor_cols
                               if HTML_COLUMN_SPECS[c].label in df_competitors.columns]
        # --------------------------------------------------------------
        df_display = pivot_and_merge_competitors(df_races,
                                                 df_competitors,
                                                 race_colspecs,
                                                 competitor_colspecs)
        # ==============================================================
        # Add series summary columns from df_scores
        # NOTE: Take care to switch to display names!
        # Add series summary columns from df_scores
        # nk = COLUMN_SPECS[Col.RANK][fleet]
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
        # with pd.option_context("display.max_rows", None, "display.max_columns", None, "display.width", 0, "display.max_colwidth", None, "display.precision", 3, "display.expand_frame_repr", False): # yapf: disable
        #     logger.debug(f'Handicap? = {fleet is FleetType.HANDICAP}; df_races_annotated \t= \n{df_races_annotated}')

        return df_scores, df_races_annotated
