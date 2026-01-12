import logging
import re
import sys
from dataclasses import dataclass, field
from pathlib import Path

import pandas as pd
from jinja2 import Environment, FileSystemLoader, Template
from pandas import DataFrame
from pandas.io.formats.style import Styler

from ..series import Series
from ..utils import FleetType
from .base import Exporter
from .html_tables import (COLUMN_SPECS, HTML_TABLES, TABLE_STYLES, Col,
                          ColumnSpec, HtmlTableSpec, get_col_specs,
                          rename_canonical_to_display, resolve_column,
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
    race_col_specs: list[ColumnSpec],
    competitor_col_specs: list[ColumnSpec],
    race_cols: list[str],
    competitor_cols: list[str],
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
    # Safety.  An empty value creates an empty column label after pivot.
    race_cols = [c for c in race_cols if c and c.strip()]

    df_reset = df_races.reset_index()
    # logger.debug(f'df_reset.types \t= \n{df_reset.dtypes}') # or df.dtypes["A"]
    df_pivot = df_reset.pivot(
        index="ID",
        columns="Race No",
        values=race_cols,
    )  # Now access by tuple (metric [e.g. Points], Race No)

    # WARNING: Some items will be coerced to object by pivot!! This may depend on column content!
    # Fix the typing of all columns after pivot:
    apply_column_kinds(df_pivot, race_col_specs)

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
        .sort_index(axis=1, level=0)  # 3. Sort to physically group
        .reindex(race_cols, axis=1, level=1)  # Order metrics inside each race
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


# def fmt_with_brackets_OLD(
#     x,
#     fmt: str,
#     is_discard: bool,
#     *,
#     mode: Literal["text", "css"] = "text",
# ) -> str:
#     """
#     Format a numeric value with optional discard brackets.
#     mode="text":
#         Returns '(5.5)' – suitable for HTML output no CSS styling
#     mode="css":
#         Returns '5.5' – brackets & styling handled via CSS
#     """
#     if not is_discard:
#         return format(x, fmt)
#     if mode == "css":
#         return format(x, fmt)
#     # mode == "text"
#     return f"({format(x, fmt)})"


# def discard_css(_):
#     """Special HTML CSS styling for Discards
#     :param _:
#     :returns:

#     """
#     return {
#         "selector":
#         "td.discard",
#         "props": [
#             ("font-style", "italic"),
#             ("color", "#666"),
#             ("position", "relative"),
#         ],
#     }


# # def style_races_in_results_OLD(df_results: pd.DataFrame, table_spec: HtmlTableSpec):
# #     """Add a style to df_results which puts () around discarded race data
# #     when df_races is rendered to HTML
# #     Note: df_results includes competitors merged with races.

# # html = (
# #     df.style
# #       .format({
# #           "Performance Mean": "{:.2f}",
# #           "Performance Std Devn": "{:.2f}",
# #       })
# #       .to_html()
# # )
# #     :param df_races_annotated:
# #     :returns:

# #     """
# #     fleet =  table_spec.fleet
# #     with pd.option_context("display.max_rows", 10, "display.max_columns", None, "display.width", 0, "display.max_colwidth", None, "display.precision", 3, "display.expand_frame_repr", False): # yapf: disable
# #         logger.debug(f'df_results \t= \n{df_results}')
# #     logger.warning('FIXME: Remove PDB!')
# #     import pdb; pdb.set_trace()  #### FIXME PDB #### yapf: disable


# #     logger.warning('FIXME: Names must match columns')
# #     col_fmts = get_formats(table_spec.race_columns, fleet)

# #     discard = df_results["Discard"]

# #     def css_discard_class(df: pd.DataFrame) -> pd.DataFrame:
# #         return pd.DataFrame(
# #             {
# #                 col: discard.map(lambda d: "discard" if d else "")
# #                 for col in col_fmts
# #             },
# #             index=df.index,
# #         )

# #     df_styled = (
# #         df_results.style.format({
# #             col: (lambda x, fmt=fmt: fmt_with_brackets(
# #                 x, fmt, discard.loc[x.name], mode="css")) # type: ignore
# #             for col, fmt in col_fmts
# #         })  #
# #         .apply(  # pyright: ignore[reportAttributeAccessIssue]
# #             css_discard_class,
# #             axis=None).set_table_styles([
# #                 {
# #                     "selector": "td.discard::before",
# #                     "props": [("content", "'('")],
# #                 },
# #                 {
# #                     "selector": "td.discard::after",
# #                     "props": [("content", "')'")],
# #                 },
# #             ]))
# #     return df_styled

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

# def css_if_discard(row: pd.Series) -> list[str]:
#     """
#     Row-wise CSS: style this column if the corresponding Discard column is True.
#     """
#     race_no, metric = key
#     discard_key = (race_no, "Discard")

#     if discard_key in row.index and bool(row[discard_key]):
#         return ["color: #999; text-decoration: line-through;"]
#     else:
#         return [""]

# def css_if_discard_factory(key: tuple[str, str], discard_col: str):
#     """
#     Create a row-wise CSS function that styles `key`
#     when the corresponding (race_no, 'Discard') column is True.
#     """
#     race_no, _ = key
#     discard_key = (race_no, discard_col)
#     # logger.debug(f'discard_key \t= {discard_key}')

#     def css_func(row):
#         discard_val = bool(row.get(discard_key, False))
#         # logger.debug(f'discard_val \t= {discard_val}')
#         if discard_val:
#             # IMPORTANT: length must match subset (= 1 column)
#             #if discard_key in row.index and bool(row[discard_key]):
#             logger.debug(f'discard_val \t= {discard_val}')
#             return "color: #999; text-decoration: line-through;"
#         return ""

#     return css_func

def build_styler(df: DataFrame, table_spec: HtmlTableSpec) -> Styler:
    """
    Build a Pandas Styler for a display DataFrame.
    Automatically detects race columns using regex.
    """
    specs: list[ColumnSpec] = (
        [COLUMN_SPECS[Col.RANK][table_spec.fleet]]
        + get_col_specs(table_spec.competitor_columns, table_spec.fleet)
        + get_col_specs(table_spec.race_columns, table_spec.fleet)
        + [COLUMN_SPECS[Col.NET_POINTS][table_spec.fleet]]
    )

    # with pd.option_context("display.max_rows", 10, "display.max_columns", None, "display.width", 0, "display.max_colwidth", None, "display.precision", 3, "display.expand_frame_repr", False): # yapf: disable
    #     logger.debug(f'df \t= \n{df}')
    # logger.debug(f'df.types \t= \n{df.dtypes}') # or df.dtypes["A"]
    # logger.debug(f'df.index.names \t= \n{df.index.names}')
    # logger.debug(f'df.columns \t= \n{df.columns}')
    # logger.debug(f'df.columns.names \t= \n{df.columns.names}')

    discard_col: str = COLUMN_SPECS[Col.DISCARD][table_spec.fleet].display

    race_cols_to_style: list[str] = [COLUMN_SPECS[Col.POINTS][table_spec.fleet].display]

    styler: Styler = df.style
    hidden_cols: list[tuple[str, str]] = []

    # --------------------------------------------------------------
    # IMPORTANT: collect ALL formatters first (Styler.format is NOT additive)
    formatters: dict[tuple[str, str], str] = {}

    # Holder for cell (table data) css class strings.
    td_classes = pd.DataFrame("", index=df.index, columns=df.columns)

    # logger.debug(f'specs \t= \n{specs}')

    for spec in specs:
        # logger.debug(f'spec \t= {spec}')
        # Loop over all columns in the DataFrame
        # Apply generic column styling to all columns:
        if spec.css_class:
            cols = df.columns[
                df.columns.get_level_values("Metric") == spec.display
            ]
            # logger.debug(f'spec.display \t= "{spec.display}"')
            # logger.debug(f'cols \t= \n{cols}')
            td_classes.loc[:, cols] += f" {spec.css_class}"

        for col in df.columns:
            race_no, metric = col  # get level name tuples.
            # logger.debug(f'spec = {spec}col \t= {col}')


            # Determine if this column is a race column
            is_race_col = bool(re.match(RACE_PATTERN, str(race_no))) and spec.is_race_data

            # Non-race columns
            if not is_race_col and not spec.is_race_data:
                key = spec.display_key()
                if key != col:
                    # logger.debug(f'col and key \t= {col} and {key}')
                    continue
                # if spec.css_class:
                #     td_classes.loc[:, key] += f" {spec.css_class}" # all rows in column "key"
            else:
                # Race column: match metric name
                if metric != spec.display:
                    # logger.debug(f'metric = {metric}; \tspec.display = {spec.display}')
                    continue
                # ==============================================================
                # Legit race column:
                key = col
                #logger.debug(f'MATCH! metric = {metric}; \tspec.display = {spec.display}')
                #logger.debug(f'key \t= {key}')
                # --------------------------------------------------------------
                # APPLY DISCARD STYLING (row-wise)
                race_no, _ = key
                discard_key = (race_no, discard_col)

                if key[1] in race_cols_to_style:
                    if discard_key in df.columns:
                        mask = df[discard_key] == True
                        # logger.debug(f"Discard mask for {key}:\n{mask}")
                        # Append "discard" class string for cells of matching rows in this column
                        td_classes.loc[mask, key] += " discard"
                    else:
                        logger.warning(
                            f"Discard column {discard_key} not found; skipping CSS for {key}"
                        )
                else:
                    # logger.debug(
                    #     f"Skipping discard styling for column {key} (not in allowed list)."
                    # )
                    pass

            # --------------------------------------------------------------
            # Apply formatting (COLLECT, do NOT apply yet)
            if spec.fmt is not None:
                # logger.debug(f'STYLING! key = {key}; \tspec.fmt = {spec.fmt}')
                # logger.debug(f'df[key].dtype \t= {df[key].dtype}')
                # Coerce dtype for presentation (required for Styler.format)
                # df[key] = df[key].astype(float)
                formatters[key] = spec.fmt # type: ignore # build dict

            # Track hidden columns
            if not spec.is_visible:
                hidden_cols.append(key)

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


@dataclass
class HTMLResultsExporter(Exporter):
    template_dir: Path = field(
        default_factory=lambda: Path(__file__).parent / "templates")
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
        # --------------------------------------------------------------
        styler = build_styler(df_display, table_spec)
        # with pd.option_context("display.max_rows", 10, "display.max_columns", None, "display.width", 0, "display.max_colwidth", None, "display.precision", 3, "display.expand_frame_repr", False): # yapf: disable
        #     logger.debug(f'styler \t= \n{styler}')
        html_table = styler.to_html()
        # ==============================================================
        template: Template = self.env.get_template("series_results.html")
        html: str = template.render(
            series=series,
            fleet="Scratch" if fleet == FleetType.SCRATCH else "Handicap",
            table=html_table)
        path: Path = self._path(f"{series.name}-{self.filename}")
        path.write_text(html, encoding="utf-8")
        return path

    # def df_for_html(self, df: pd.DataFrame):
    #     """Convert all cells to strings and replace NaN with blanks.

    #     :param df:
    #     :returns: df

    #     """
    #     return df.astype(str).replace(["nan", "<NA>"], "")

    # def df_races_to_strings(self, df_races: pd.DataFrame, fleet: FleetType,
    #                         table_spec: HtmlTableSpec) -> pd.DataFrame:
    #     """Convert the races dataframe to strings.
    #     Values that are discarded are in brackets.

    #     :param series:
    #     :returns: print ready dataframe
    #     """
    #     # Cleanup for display!
    #     for col in df_races.columns:
    #         if "Elapsed" in col:
    #             df_races[col] = df_races[col].apply(seconds_to_hms)
    #     col_fmts = get_formats(table_spec.race_columns, fleet)
    #     # Find columns that match canonical names in COLUMN_SPECS can convert to strings:
    #     for col, fmt in col_fmts:
    #         if col in df_races.columns:
    #             df_races[col] = (df_races[col].astype(
    #                 object).apply(lambda x: (format(x, fmt) # type: ignore
    #                                          if isinstance(
    #                     x, (int, float)) else ("" if pd.isna(x) else x))))
    #     return df_races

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
        # CLEANUP
        # --------------------------------------------------------------
        # Will add brackets to race values when exporting to HTML
        # df_races = style_df_races(df_races, fleet, table_spec)
        # df_races = self.df_races_to_strings(df_races, fleet, table_spec)
        # --------------------------------------------------------------
        # # Cleanup for display!
        # for col in df_races.columns:
        #     if "Elapsed" in col:
        #         df_races[col] = df_races[col].apply(
        #             seconds_to_hms)
        # # --------------------------------------------------------------
        # col_fmts = get_formats(table_spec.race_columns, fleet)

        # df_races = df_races.round(5)  # significant figures
        # formatters = {
        #     "Pre-Race Handicap": "{:.3f}".format,
        #     "Post-Race Handicap": "{:.3f}".format,
        #     "Race Performance": "{:.3f}".format,
        #     "Performance Increase": "{:.4f}".format,
        #     # "Elapsed": "{:.0f}".format,
        #     "Corrected Elapsed": "{:.1f}".format,
        # }
        # # Formats columns that may have strings or floats or NaN. Blanks and NaN go to ""
        # for col, func in formatters.items():
        #     if col in df_races.columns:
        #         df_races[col] = df_races[col].astype(
        #             object).apply(lambda x: func(x) if isinstance(
        #                 x, (int, float)) else ("" if pd.isna(x) else x))
        #     # if col == "Elapsed":
        #     #     df[col] = df["Status"]
        # ==============================================================
        # RESHAPE
        # --------------------------------------------------------------
        # NOTE: Column order matches table_spec.XXXX_columns order!
        # Identify per-race data columns (exclude index levels)
        # --------------------------------------------------------------
        # SWITCH FROM CANONICAL TO DISPLAY NAMES:
        df_races = df_races.copy()
        race_col_specs = [
            resolve_column(c, table_spec.fleet)
            for c in table_spec.race_columns
        ]
        race_renamer = rename_canonical_to_display(race_col_specs)
        df_races = df_races.rename(columns=race_renamer)
        all_race_cols = [spec.display for spec in race_col_specs]
        race_cols = [c for c in all_race_cols if c in df_races.columns]
        # --------------------------------------------------------------
        # SWITCH FROM CANONICAL TO DISPLAY NAMES:
        df_competitors = series.df_competitors.copy()
        competitor_col_specs = [
            resolve_column(c, table_spec.fleet)
            for c in table_spec.competitor_columns
        ]
        competitor_renamer = rename_canonical_to_display(competitor_col_specs)
        df_competitors = df_competitors.rename(columns=competitor_renamer)
        all_competitor_cols = [spec.display for spec in competitor_col_specs]
        competitor_cols = [c for c in all_competitor_cols if c in df_competitors.columns] # yapf: disable
        # --------------------------------------------------------------
        df_display = pivot_and_merge_competitors(df_races,
                                                 df_competitors,
                                                 race_col_specs,
                                                 competitor_col_specs,
                                                 race_cols, competitor_cols)
        # ==============================================================
        # Add series summary columns from df_scores
        # NOTE: Take care to switch to display names!
        rank = COLUMN_SPECS[Col.RANK][fleet]
        # Insert as first column:
        if rank.canonical in df_scores.columns:
            df_display.insert(0, rank.display,
                              df_scores[rank.canonical])  # pyright: ignore
        points = COLUMN_SPECS[Col.NET_POINTS][fleet]
        if points.canonical in df_scores.columns:
            df_display[points.display] = df_scores[points.canonical]
        # --------------------------------------------------------------
        # Sort by rank if available
        if rank.display in df_display.columns:
            df_display = df_display.sort_values(rank.display)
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
