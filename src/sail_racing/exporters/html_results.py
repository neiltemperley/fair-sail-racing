import logging
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Literal

import pandas as pd
from jinja2 import Environment, FileSystemLoader, Template

from ..series import Series
from ..utils import FleetType, seconds_to_hms
from .base import Exporter
from .html_tables import (COLUMN_SPECS, HTML_TABLES, Col, HtmlTableSpec,
                          get_formats, resolve_column)

# ##############################################################
logger = logging.getLogger(__name__)
handler = logging.StreamHandler(sys.stdout)
formatter_str: str = '%(levelname)-8s:%(filename)-15s:%(lineno)4d: %(funcName)-12s: %(message)s'
formatter = logging.Formatter(formatter_str)
handler.setFormatter(formatter)
logger.addHandler(handler)
logger.setLevel(logging.DEBUG)  # DEBUG, INFO, WARNING, ERROR

# ##############################################################


def pivot_and_merge_competitors(
    df_races: pd.DataFrame,
    df_competitors: pd.DataFrame,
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

    # --------------------------------------------------------------
    df_reset = df_races.reset_index()
    df_pivot = df_reset.pivot(
        index="ID",
        columns="Race No",
        values=race_cols,
    )  # Now access by tuple (metric [e.g. Points], Race No)

    # After pivot: columns = (metric, Race No) switch these!
    # sort ensures it is tidy.
    df_pivot = (
        df_pivot.swaplevel(0, 1, axis=1)  # Change to (Race No, metric)
        .sort_index(axis=1, level=0))
    #
    # Change Race No index to R1, R2 etc:
    df_pivot.columns = pd.MultiIndex.from_tuples(
        [(f"R{race}", metric) for race, metric in df_pivot.columns],
        names=df_pivot.columns.names)
    # --------------------------------------------------------------
    df_meta = df_competitors.loc[:, list(competitor_cols)]
    assert not df_meta.empty, "No matching competitor data found."
    # Convert flat competitor columns to MultiIndex for easy join to races:
    df_meta.columns = pd.MultiIndex.from_tuples([("Competitor", col)
                                                 for col in df_meta.columns])
    df_display = df_meta.join(df_pivot,
                              how="left")  # aligned by shared index ID

    # with pd.option_context("display.max_rows", None, "display.max_columns", None, "display.width", 0, "display.max_colwidth", None, "display.precision", 3, "display.expand_frame_repr", False): # yapf: disable
    #     logger.debug(f'df_display \t= \n{df_display}')
    # --------------------------------------------------------------
    return pd.DataFrame(df_display)


def fmt_with_brackets(
    x,
    fmt: str,
    is_discard: bool,
    *,
    mode: Literal["text", "css"] = "text",
) -> str:
    """
    Format a numeric value with optional discard brackets.
    mode="text":
        Returns '(5.5)' – suitable for HTML output no CSS styling
    mode="css":
        Returns '5.5' – brackets & styling handled via CSS
    """
    if not is_discard:
        return format(x, fmt)
    if mode == "css":
        return format(x, fmt)
    # mode == "text"
    return f"({format(x, fmt)})"


def discard_css(_):
    """Special HTML CSS styling for Discards
    :param _: 
    :returns: 

    """
    return {
        "selector":
        "td.discard",
        "props": [
            ("font-style", "italic"),
            ("color", "#666"),
            ("position", "relative"),
        ],
    }


def style_races_in_results(df_results: pd.DataFrame, fleet: FleetType,
                           table_spec: HtmlTableSpec):
    """Add a style to df_results which puts () around discarded race data
    when df_races is rendered to HTML
    Note: df_results includes competitors merged with races.
    :param df_races_annotated: 
    :returns: 

    """
    logger.warning('FIXME: Names must match columns')
    col_fmts = get_formats(table_spec.race_columns, fleet)

    discard = df_results["Discard"]

    def css_discard_class(df: pd.DataFrame) -> pd.DataFrame:
        return pd.DataFrame(
            {
                col: discard.map(lambda d: "discard" if d else "")
                for col in col_fmts
            },
            index=df.index,
        )

    df_styled = (
        df_results.style.format({
            col: (lambda x, fmt=fmt: fmt_with_brackets(
                x, fmt, discard.loc[x.name], mode="css"))
            for col, fmt in col_fmts
        })  #
        .apply(  # pyright: ignore[reportAttributeAccessIssue] 
            css_discard_class,
            axis=None).set_table_styles([
                {
                    "selector": "td.discard::before",
                    "props": [("content", "'('")],
                },
                {
                    "selector": "td.discard::after",
                    "props": [("content", "')'")],
                },
            ]))
    return df_styled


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
        fleet: FleetType = HTML_TABLES[table_key].fleet
        df_series = self.build_display_frame(series,
                                             HTML_TABLES[table_key])
        # --------------------------------------------------------------
        html_table = df_series.to_html(
            index=False, classes="results"
        )  # .to_html(index=False, border=1, justify="center")
        # --------------------------------------------------------------
        template: Template = self.env.get_template("series_results.html")
        html: str = template.render(
            series=series,
            fleet="Scratch" if fleet == FleetType.SCRATCH else "Handicap",
            table=html_table)
        path: Path = self._path(f"{series.name}-{self.filename}")
        path.write_text(html, encoding="utf-8")
        return path

    def df_for_html(self, df: pd.DataFrame):
        """Convert all cells to strings and replace NaN with blanks.
        
        :param df: 
        :returns: df
        
        """
        return df.astype(str).replace(["nan", "<NA>"], "")



    def df_races_to_strings(self,
                            df_races: pd.DataFrame,
                            fleet: FleetType,
                            table_spec: HtmlTableSpec
                            ) -> pd.DataFrame:
        """Convert the races dataframe to strings.
        Values that are discarded are in brackets.

        :param series: 
        :returns: print ready dataframe
        """
        # Cleanup for display!
        for col in df_races.columns:
            if "Elapsed" in col:
                df_races[col] = df_races[col].apply(
                    seconds_to_hms)
        col_fmts = get_formats(table_spec.race_columns, fleet)
        # Find columns that match canonical names in COLUMN_SPECS can convert to strings:
        for col, fmt in col_fmts:
            if col in df_races.columns:
                df_races[col] = (
                    df_races[col]
                    .astype(object)
                    .apply(
                        lambda x: (
                            format(x, fmt)
                            if isinstance(x, (int, float))
                            else ("" if pd.isna(x) else x)
                        )
                    )
                )
        return df_races

    def build_display_frame(
        self,
        series: Series,
        table_spec: HtmlTableSpec
    ) -> pd.DataFrame:
        """Assemble full regatta-style DataFrame formatted table with metadata, race data, and summary columns.
        Still uses canonical names and no formatting.
        :param series: 
        :param fleet: FleetType.SCRATCH OR FleetType.HANDICAP
        :param display_cols: columns to display
        :param competitor_columns: columns to display
        :returns: 
        """
        fleet = table_spec.fleet
        df_scores, df_races = self.score(series, table_spec)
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
        # Identify per-race data columns (exclude index levels)
        race_col_specs = [
            resolve_column(c, table_spec.fleet) for c in table_spec.race_columns
        ]
        all_race_cols = [spec.canonical for spec in race_col_specs]
        race_cols = [c for c in df_races.columns if c in all_race_cols]
        #
        competitor_col_specs = [
            resolve_column(c, table_spec.fleet) for c in table_spec.competitor_columns
        ]
        all_competitor_cols = [spec.canonical for spec in competitor_col_specs]
        competitor_cols = [c for c in series.df_competitors.columns if c in all_competitor_cols]
        #
        df_display = pivot_and_merge_competitors(df_races, series.df_competitors,
                                             race_cols, competitor_cols)
        # ==============================================================
        # Add series summary columns
        #if not self.df_scores.empty:
        rank_name = COLUMN_SPECS[Col.RANK][fleet].canonical
        # Insert as first column:
        if rank_name in df_scores.columns:
            df_display.insert(0, rank_name,
                              df_scores[rank_name]) # pyright: ignore
        if COLUMN_SPECS[Col.NET_POINTS][fleet].canonical in df_scores.columns:
            df_display[COLUMN_SPECS[Col.NET_POINTS][fleet].display] = df_scores[COLUMN_SPECS[Col.NET_POINTS][fleet].canonical]

        # Sort by rank if available
        if rank_name in df_display.columns:
            df_display = df_display.sort_values(rank_name)
        # --------------------------------------------------------------
        # with pd.option_context("display.max_rows", None, "display.max_columns", None, "display.width", 0, "display.max_colwidth", None, "display.precision", 3, "display.expand_frame_repr", False): # yapf: disable
        #     logger.debug(f'df_display \t= \n{df_display}')
        return df_display


    def score(
        self,
        series: Series,
        table_spec: HtmlTableSpec,
    ):
        fleet = table_spec.fleet
        col_specs = [
            resolve_column(c, table_spec.fleet) for c in table_spec.race_columns
        ]
        # competitor_columns: list[str] = [spec.display for spec in col_specs]

        scratch_scores, handicap_scores, df_races = series.score_series(
        )

        # scorer = series.scorer(fleet=fleet)
        # scores = scorer.compute_series_scores(series.df_races)
        # df_scores = scores.df_scores
        if fleet == FleetType.HANDICAP:
            df_scores = handicap_scores.df_scores
            df_races["Place"] = handicap_scores.format_placings(
                df_races)
        else:
            df_scores = scratch_scores.df_scores
            df_races["Place"] = scratch_scores.format_placings(
                df_races)
        # with pd.option_context("display.max_rows", None, "display.max_columns", None, "display.width", 0, "display.max_colwidth", None, "display.precision", 3, "display.expand_frame_repr", False): # yapf: disable
        #     logger.debug(f'df_races_annotated \t= \n{df_races_annotated}')

        return df_scores, df_races

    def build_series_display_frame_OLD3(
        self,
        series: Series,
        table_spec: HtmlTableSpec,
        # display_cols: tuple[str,
        #                     ...] = ("Elapsed", "Discard", "Points", "Place"),
        # competitor_columns: tuple[str, ...] = ("Sail No", "Boat Name",
        #                                        "Skipper", "Crew"),
    ) -> pd.DataFrame:
        """Assemble full regatta-style DataFrame table with metadata, race data, and summary columns.
        Still uses canonical names and no formatting.
        :param series: 
        :param fleet: FleetType.SCRATCH OR FleetType.HANDICAP
        :param display_cols: columns to display
        :param competitor_columns: columns to display
        :returns: 
        """
        fleet = table_spec.fleet
        col_specs = [
            resolve_column(c, table_spec.fleet) for c in table_spec.race_columns
        ]
        # competitor_columns: list[str] = [spec.display for spec in col_specs]

        scratch_scores, handicap_scores, df_races = series.score_series(
        )

        # scorer = series.scorer(fleet=fleet)
        # scores = scorer.compute_series_scores(series.df_races)
        # df_scores = scores.df_scores
        if fleet == FleetType.HANDICAP:
            df_scores = handicap_scores.df_scores
            df_races["Place"] = handicap_scores.format_placings(
                df_races)
        else:
            df_scores = scratch_scores.df_scores
            df_races["Place"] = scratch_scores.format_placings(
                df_races)
        # with pd.option_context("display.max_rows", None, "display.max_columns", None, "display.width", 0, "display.max_colwidth", None, "display.precision", 3, "display.expand_frame_repr", False): # yapf: disable
        #     logger.debug(f'df_races_annotated \t= \n{df_races_annotated}')
        # --------------------------------------------------------------
        all_cols = [spec.canonical for spec in col_specs]
        race_cols = [c for c in df_races.columns if c in all_cols]
        logger.debug(f'race_cols \t= \n{race_cols}')
        # --------------------------------------------------------------
        # Pivot race data so that races appear side-by-side
        # Note: After pivot each column header is a tuple(race, col)
        df_reset = df_races.reset_index(
        )  # Switch ID from index to column
        df_pivot = df_reset.pivot(index="ID",
                                  columns="Race No",
                                  values=race_cols)
        df_pivot = df_pivot.swaplevel(axis=1).sort_index(axis=1, level=0)
        # --------------------------------------------------------------
        # After pivot, columns are messed up.
        # Reshuffle columns in preferred order:
        new_cols = []
        for race in sorted(
                df_pivot.columns.get_level_values(0).unique()):  # 1,2,3,4,5,6
            for col in race_cols:  # race_cols is in preferred order
                if (race, col) in df_pivot.columns:
                    new_cols.append((race, col))
        df_pivot = df_pivot[new_cols]
        with pd.option_context("display.max_rows", None, "display.max_columns", None, "display.width", 0, "display.max_colwidth", None, "display.precision", 3, "display.expand_frame_repr", False): # yapf: disable
            logger.debug(f'df_pivot \t= \n{df_pivot}')
        # # --------------------------------------------------------------
        # Flatten the column tuple(race, col) into a single header.
        # Add Race No to column names:
        if table_spec.is_no_display_cols:
            df_pivot.columns = [f"R{race}" for race, col in df_pivot.columns]
        else:
            df_pivot.columns = [
                f"R{race} {col}" for race, col in df_pivot.columns
            ]
        # logger.debug(f'df_pivot.columns \t= \n{df_pivot.columns}')
        # --------------------------------------------------------------
        # Merge with competitor metadata
        competitor_cols = [
            c for c in series.df_competitors.columns if c in all_cols
        ]
        df_meta = series.df_competitors.loc[:, list(competitor_cols)]
        df_display = df_meta.join(df_pivot,
                                  how="left")  # align by shared index ID
        # --------------------------------------------------------------
        # Add series summary columns
        #if not self.df_scores.empty:
        if "Rank" in df_scores.columns:
            df_display.insert(0, "Rank",
                              df_scores["Rank"])  # insert as first column
        if "Net Points" in df_scores.columns:
            df_display["Series Points"] = df_scores["Net Points"]

        # Sort by rank if available
        if "Rank" in df_display.columns:
            df_display = df_display.sort_values("Rank")
        # logger.debug(f'df_out.columns \t= \n{df_out.columns}')
        return df_display

    def build_display_frame_XXX(
        self,
        series: Series,
        table_spec: HtmlTableSpec,
        # display_cols: tuple[str,
        #                     ...] = ("Elapsed", "Discard", "Points", "Place"),
        # competitor_columns: tuple[str, ...] = ("Sail No", "Boat Name",
        #                                        "Skipper", "Crew"),
    ) -> pd.DataFrame:
        """Assemble full regatta-style DataFrame formatted table with metadata, race data, and summary columns.
        Still uses canonical names and no formatting.
        :param series: 
        :param fleet: FleetType.SCRATCH OR FleetType.HANDICAP
        :param display_cols: columns to display
        :param competitor_columns: columns to display
        :returns: 
        """
        fleet = table_spec.fleet
        col_specs = [
            resolve_column(c, table_spec.fleet) for c in table_spec.race_columns
        ]
        # competitor_columns: list[str] = [spec.display for spec in col_specs]

        scratch_scores, handicap_scores, df_races = series.score_series(
        )

        # scorer = series.scorer(fleet=fleet)
        # scores = scorer.compute_series_scores(series.df_races)
        # df_scores = scores.df_scores
        if fleet == FleetType.HANDICAP:
            df_scores = handicap_scores.df_scores
            df_races["Place"] = handicap_scores.format_placings(
                df_races)
        else:
            df_scores = scratch_scores.df_scores
            df_races["Place"] = scratch_scores.format_placings(
                df_races)
        with pd.option_context("display.max_rows", None, "display.max_columns", None, "display.width", 0, "display.max_colwidth", None, "display.precision", 3, "display.expand_frame_repr", False): # yapf: disable
            logger.debug(f'df_races_annotated \t= \n{df_races}')
        # --------------------------------------------------------------
        # Cleanup for display!
        for col in df_races.columns:
            if "Elapsed" in col:
                df_races[col] = df_races[col].apply(
                    seconds_to_hms)
        # --------------------------------------------------------------
        df_races = df_races.round(5)  # significant figures
        formatters = {
            "Pre-Race Handicap": "{:.3f}".format,
            "Post-Race Handicap": "{:.3f}".format,
            "Race Performance": "{:.3f}".format,
            "Performance Increase": "{:.4f}".format,
            # "Elapsed": "{:.0f}".format,
            "Corrected Elapsed": "{:.1f}".format,
        }
        # Formats columns that may have strings or floats or NaN. Blanks and NaN go to ""
        for col, func in formatters.items():
            if col in df_races.columns:
                df_races[col] = df_races[col].astype(
                    object).apply(lambda x: func(x) if isinstance(
                        x, (int, float)) else ("" if pd.isna(x) else x))
            # if col == "Elapsed":
            #     df[col] = df["Status"]
        # --------------------------------------------------------------
        # Identify per-race data columns (exclude index levels)
        all_cols = [spec.canonical for spec in col_specs]
        race_cols = [c for c in df_races.columns if c in all_cols]
        # logger.debug(f'race_cols \t= \n{race_cols}')
        # --------------------------------------------------------------
        # Pivot race data so that races appear side-by-side
        df_reset = df_races.reset_index(
        )  # Switch ID from index to column
        df_pivot = df_reset.pivot(index="ID",
                                  columns="Race No",
                                  values=race_cols)
        df_pivot = df_pivot.swaplevel(axis=1).sort_index(axis=1, level=0)
        with pd.option_context("display.max_rows", None, "display.max_columns", None, "display.width", 0, "display.max_colwidth", None, "display.precision", 3, "display.expand_frame_repr", False): # yapf: disable
            logger.debug(f'MESSED df_pivot \t= \n{df_pivot}')
        # --------------------------------------------------------------
        # After pivot, columns are messed up.
        # Reshuffle columns in preferred order:
        new_cols = []
        for race in sorted(
                df_pivot.columns.get_level_values(0).unique()):  # 1,2,3,4,5,6
            for col in race_cols:  # race_cols is in preferred order
                if (race, col) in df_pivot.columns:
                    new_cols.append((race, col))
        df_pivot = df_pivot[new_cols]
        with pd.option_context("display.max_rows", None, "display.max_columns", None, "display.width", 0, "display.max_colwidth", None, "display.precision", 3, "display.expand_frame_repr", False): # yapf: disable
            logger.debug(f'TIDY df_pivot \t= \n{df_pivot}')
        # --------------------------------------------------------------
        # Add Race No to column names:
        if table_spec.is_no_display_cols:
            df_pivot.columns = [f"R{race}" for race, col in df_pivot.columns]
        else:
            df_pivot.columns = [
                f"R{race} {col}" for race, col in df_pivot.columns
            ]
        # logger.debug(f'df_pivot.columns \t= \n{df_pivot.columns}')
        # --------------------------------------------------------------
        # Merge with competitor metadata
        competitor_cols = [
            c for c in series.df_competitors.columns if c in all_cols
        ]
        df_meta = series.df_competitors.loc[:, list(competitor_cols)]
        df_display = df_meta.join(df_pivot,
                                  how="left")  # align by shared index ID
        # --------------------------------------------------------------
        # Add series summary columns
        #if not self.df_scores.empty:
        if "Rank" in df_scores.columns:
            df_display.insert(0, "Rank",
                              df_scores["Rank"])  # insert as first column
        if "Net Points" in df_scores.columns:
            df_display["Series Points"] = df_scores["Net Points"]

        # Sort by rank if available
        if "Rank" in df_display.columns:
            df_display = df_display.sort_values("Rank")
        # logger.debug(f'df_out.columns \t= \n{df_out.columns}')
        return df_display

    def build_display_frame_OLD(
        self,
        series: Series,
        fleet: FleetType,
        display_cols: tuple[str,
                            ...] = ("Elapsed", "Discard", "Points", "Place"),
        competitor_columns: tuple[str, ...] = ("Sail No", "Boat Name",
                                               "Skipper", "Crew"),
    ) -> pd.DataFrame:
        """Assemble full regatta-style DataFrame formatted table with metadata, race data, and summary columns.
        :param series: 
        :param fleet: FleetType.SCRATCH OR FleetType.HANDICAP
        :param display_cols: columns to display
        :param competitor_columns: columns to display
        :returns: 
        """
        scratch_scores, handicap_scores, df_races = series.score_series(
        )

        # scorer = series.scorer(fleet=fleet)
        # scores = scorer.compute_series_scores(series.df_races)
        # df_scores = scores.df_scores
        if fleet == FleetType.HANDICAP:
            df_scores = handicap_scores.df_scores
            df_races["Place"] = handicap_scores.format_placings(
                df_races)
        else:
            df_scores = scratch_scores.df_scores
            df_races["Place"] = scratch_scores.format_placings(
                df_races)
        with pd.option_context("display.max_rows", None, "display.max_columns", None, "display.width", 0, "display.max_colwidth", None, "display.precision", 3, "display.expand_frame_repr", False): # yapf: disable
            logger.debug(f'df_races_annotated \t= \n{df_races}')
        # --------------------------------------------------------------
        # Cleanup for display!
        for col in df_races.columns:
            if "Elapsed" in col:
                df_races[col] = df_races[col].apply(
                    seconds_to_hms)
        # --------------------------------------------------------------
        df_races = df_races.round(5)  # significant figures
        formatters = {
            "Pre-Race Handicap": "{:.3f}".format,
            "Post-Race Handicap": "{:.3f}".format,
            "Race Performance": "{:.3f}".format,
            "Performance Increase": "{:.4f}".format,
            # "Elapsed": "{:.0f}".format,
            "Corrected Elapsed": "{:.1f}".format,
        }
        # Formats columns that may have strings or floats or NaN. Blanks and NaN go to ""
        for col, func in formatters.items():
            if col in df_races.columns:
                df_races[col] = df_races[col].astype(
                    object).apply(lambda x: func(x) if isinstance(
                        x, (int, float)) else ("" if pd.isna(x) else x))
            # if col == "Elapsed":
            #     df[col] = df["Status"]
        # --------------------------------------------------------------
        # Identify per-race data columns (exclude index levels)
        race_cols = [
            c for c in df_races.columns if c in display_cols
        ]
        # logger.debug(f'race_cols \t= \n{race_cols}')
        # --------------------------------------------------------------
        # Pivot race data so that races appear side-by-side
        df_reset = df_races.reset_index(
        )  # Switch ID from index to column
        df_pivot = df_reset.pivot(index="ID",
                                  columns="Race No",
                                  values=race_cols)
        df_pivot = df_pivot.swaplevel(axis=1).sort_index(axis=1, level=0)
        # --------------------------------------------------------------
        # After pivot, columns are messed up.
        # Reshuffle columns in preferred order:
        new_cols = []
        for race in sorted(
                df_pivot.columns.get_level_values(0).unique()):  # 1,2,3,4,5,6
            for col in race_cols:  # race_cols is in preferred order
                if (race, col) in df_pivot.columns:
                    new_cols.append((race, col))
        df_pivot = df_pivot[new_cols]
        # --------------------------------------------------------------
        # Add Race No to column names:
        df_pivot.columns = [f"R{race} {col}" for race, col in df_pivot.columns]
        # logger.debug(f'df_pivot.columns \t= \n{df_pivot.columns}')
        # --------------------------------------------------------------
        # Merge with competitor metadata
        df_meta = series.df_competitors.loc[:, list(competitor_columns)]
        df_display = df_meta.join(df_pivot,
                                  how="left")  # align by shared index ID
        # --------------------------------------------------------------
        # Add series summary columns
        #if not self.df_scores.empty:
        if "Rank" in df_scores.columns:
            df_display.insert(0, "Rank",
                              df_scores["Rank"])  # insert as first column
        if "Net Points" in df_scores.columns:
            df_display["Series Points"] = df_scores["Net Points"]

        # Sort by rank if available
        if "Rank" in df_display.columns:
            df_display = df_display.sort_values("Rank")
        # logger.debug(f'df_out.columns \t= \n{df_out.columns}')
        return df_display

    # def to_html_DEPRECATED(
    #     self,
    #     series: Series,
    #     fleet: FleetType,
    #     display_cols: tuple = ("Elapsed", "Discard", "Points", "Place"),
    #     competitor_columns: tuple = ("Sail No", "Boat Name", "Skipper",
    #                                  "Crew"),
    # ) -> Path:
    #     """Export the full results table to an HTML file.
    #     Alternative to Exporter"""
    #     if fleet == FleetType.SCRATCH:
    #         title: str = "Series Scratch Results"
    #         df_display = self.build_series_display_frame(
    #             series,
    #             fleet,
    #             display_cols=display_cols,
    #             competitor_columns=competitor_columns,
    #         )
    #     else:
    #         title: str = "Series Handicap Results"
    #         df_display = self.build_series_display_frame(
    #             series,
    #             fleet,
    #             display_cols=display_cols,
    #             competitor_columns=competitor_columns,
    #         )
    #     html_table = self.df_for_html(df_display).to_html(index=False,
    #                                                       border=1,
    #                                                       justify="center")
    #     html = f"""
    #     <html>
    #     <head>
    #         <meta charset="utf-8">
    #         <title>{title}</title>
    #         <style>
    #             body {{ font-family: Arial, sans-serif; margin: 2em; }}
    #             table {{ border-collapse: collapse; width: 100%; }}
    #             th, td {{ padding: 6px 10px; text-align: center; border: 1px solid #aaa; }}
    #             th {{ background-color: #eaeaea; }}
    #         </style>
    #     </head>
    #     <body>
    #         <h2>{title}</h2>
    #         {html_table}
    #     </body>
    #     </html>
    #     """
    #     path: Path = self._path(f"{series.name}_{self.filename}")
    #     path.write_text(html, encoding="utf-8")
    #     return path
