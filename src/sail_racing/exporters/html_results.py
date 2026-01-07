import logging
import sys
from dataclasses import dataclass, field
from pathlib import Path

import pandas as pd
from jinja2 import Environment, FileSystemLoader, Template

from ..series import Series
from ..utils import FleetType, seconds_to_hms
from ..scoring.engine import ScratchScorer, HandicapScorer, SeriesScorer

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
        fleet: FleetType,
        display_cols: tuple = ("Elapsed", "Discard", "Points", "Place"),
        competitor_columns: tuple = ("Sail No", "Boat Name", "Skipper",
                                     "Crew"),
    ) -> Path:
        """Render series results to HTML and return the output path.
        :param series: 
        :param fleet: FleetType.SCRATCH OR FleetType.HANDICAP
        :param display_cols: ("Elapsed", "Discard", "Points", "Place")
        :param competitor_columns: ("Sail No", "Boat Name", "Skipper", "Crew")
        :returns: path to output file
        """
        # series = series.copy()
        df_series = self.build_display_frame(series, fleet, display_cols,
                                             competitor_columns)
        df_series = self.df_for_html(df_series)  # this alters original!
        # logger.debug(f'series.df_series \t= \n{df_series}')
        # data = df_series.reset_index().to_dict(orient="records")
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

    def build_display_frame(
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
        scratch_scores, handicap_scores, df_races_annotated = series.score_series(
        )

        scorer = series.scorer(fleet=fleet)
        scores = scorer.compute_series_scores(series.df_races)
        df_scores = scores.df_scores
        if fleet == FleetType.HANDICAP:
            df_races_annotated["Place"] = handicap_scores.format_placings(
                df_races_annotated)
        else:
            df_races_annotated["Place"] = scratch_scores.format_placings(
                df_races_annotated)
        # with pd.option_context("display.max_rows", None, "display.max_columns", None, "display.width", 0, "display.max_colwidth", None, "display.precision", 3,
        #                        "display.expand_frame_repr", False):
        #     logger.debug(f'df \t= \n{df}')
        # --------------------------------------------------------------
        # Cleanup for display!
        for col in df_races_annotated.columns:
            if "Elapsed" in col:
                df_races_annotated[col] = df_races_annotated[col].apply(
                    seconds_to_hms)
        # --------------------------------------------------------------
        df_races_annotated = df_races_annotated.round(5)  # significant figures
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
            if col in df_races_annotated.columns:
                df_races_annotated[col] = df_races_annotated[col].astype(
                    object).apply(lambda x: func(x) if isinstance(
                        x, (int, float)) else ("" if pd.isna(x) else x))
            # if col == "Elapsed":
            #     df[col] = df["Status"]
        # --------------------------------------------------------------
        # Identify per-race data columns (exclude index levels)
        race_cols = [
            c for c in df_races_annotated.columns if c in display_cols
        ]
        # logger.debug(f'race_cols \t= \n{race_cols}')
        # --------------------------------------------------------------
        # Pivot race data so that races appear side-by-side
        df_reset = df_races_annotated.reset_index(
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

    def to_html_DEPRECATED(
        self,
        series: Series,
        fleet: FleetType,
        display_cols: tuple = ("Elapsed", "Discard", "Points", "Place"),
        competitor_columns: tuple = ("Sail No", "Boat Name", "Skipper",
                                     "Crew"),
    ) -> Path:
        """Export the full results table to an HTML file.
        Alternative to Exporter"""
        if fleet == FleetType.SCRATCH:
            title: str = "Series Scratch Results"
            df_display = self.build_display_frame(
                series,
                fleet,
                display_cols=display_cols,
                competitor_columns=competitor_columns,
            )
        else:
            title: str = "Series Handicap Results"
            df_display = self.build_display_frame(
                series,
                fleet,
                display_cols=display_cols,
                competitor_columns=competitor_columns,
            )
        html_table = self.df_for_html(df_display).to_html(index=False,
                                                          border=1,
                                                          justify="center")
        html = f"""
        <html>
        <head>
            <meta charset="utf-8">
            <title>{title}</title>
            <style>
                body {{ font-family: Arial, sans-serif; margin: 2em; }}
                table {{ border-collapse: collapse; width: 100%; }}
                th, td {{ padding: 6px 10px; text-align: center; border: 1px solid #aaa; }}
                th {{ background-color: #eaeaea; }}
            </style>
        </head>
        <body>
            <h2>{title}</h2>
            {html_table}
        </body>
        </html>
        """
        path: Path = self._path(f"{series.name}_{self.filename}")
        path.write_text(html, encoding="utf-8")
        return path
