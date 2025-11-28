import logging
import sys
from dataclasses import dataclass, field
from pathlib import Path

import pandas as pd

from .discards import Discards
from .utils import seconds_to_hms
from .series import RaceSeries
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
class SeriesScorer:
    series: RaceSeries
    discards: Discards = field(init=False)
    meta_cols: tuple = field(default=("Sail No", "Boat Name", "Skipper", "Crew"))

    def __post_init__(self):
        self.discards = Discards.from_excel(Path(self.series.race_series_workbook))

    def apply_discards(self):
        self.series.df_races = self.discards.apply_in_place(self.series.df_races, is_handicap=False)
        self.series.df_races = self.discards.apply_in_place(self.series.df_races, is_handicap=True)

    def compute_series_scores(self):
        df_scratch = self._compute_series_scores(is_handicap=False)
        # logger.debug(f'self.series.df_races \t= \n{self.series.df_races}')
        df_handicap = self._compute_series_scores(is_handicap=True)
        self.series.df_series = pd.merge(df_scratch, df_handicap, left_index=True, right_index=True)
        return self.series.df_series

    def _compute_series_scores(
        self,
        is_handicap: bool = False,
    ):
        """Calcs final scores factoring in discards."""
        result_prefix = "Handicap " if is_handicap else ""
        results = []
        for boat_id, df_boat in self.series.df_races.groupby(level="ID", sort=False):
            total = df_boat[f"{result_prefix}Points"].sum(min_count=1)
            net = df_boat.loc[~df_boat[f"{result_prefix}Discard"], f"{result_prefix}Points"].sum(min_count=1)
            results.append((boat_id, total, net))

        df_series = pd.DataFrame(results, columns=pd.Series(["ID", f"{result_prefix}Total Points", f"{result_prefix}Net Points"]))
        # Int64 handles NA properly:
        df_series[f"{result_prefix}Rank"] = df_series[f"{result_prefix}Net Points"].rank(method="min").astype("Int64")
        df_series.sort_values(f"{result_prefix}Rank", inplace=True)
        df_series.set_index("ID", inplace=True)
        self.series.df_series = df_series
        return df_series

    # def compute_series_scoresALT(
    #     self,
    #     result_prefix: str,
    #     is_handicap: bool = False,
    # ):  # -> pd.DataFrame:
    #     # time_col = "Corrected Elapsed" if is_handicap else "Elapsed"
    #     result_prefix = "Handicap " if is_handicap else ""
    #     pts_col = f"{result_prefix}Points"
    #     df_series = (self.series.df_races.groupby("ID")[pts_col].sum().reset_index(
    #         name=f"{result_prefix}Total Points").sort_values(f"{result_prefix}Total Points").reset_index(drop=True))

    def format_placings(self) -> pd.Series:
        return pd.Series(self.series.df_races.apply(lambda row: f"({int(row['Points'])})" if row["Discard"] else f"{int(row['Points'])}", axis=1))

    def export_html(self, output_filename: str | Path = "zSeriesResults.html") -> Path:
        """Export races + series summary to an HTML file."""
        if self.series.df_series.empty:
            self.compute_series_scores()

        df_races_display = self.series.df_races.copy()
        df_races_display["Place Display"] = self.format_placings()

        html = ("<h2>Race Results</h2>" + df_races_display.to_html(classes="races", border=1) + "<h2>Series Summary</h2>" +
                self.series.df_series.to_html(classes="series", border=1))

        output_filename = Path(output_filename)
        output_filename.write_text(html, encoding="utf-8")
        return output_filename

    def create_display_table02(self) -> pd.DataFrame:
        """
        Create a table suitable for display:
        - One row per boat
        - For each race, side-by-side columns (Elapsed, Place, Discard, etc.)
        - Far-right column: series Net Points
        """
        # Reset index for easier pivot
        df = self.series.df_races.reset_index()

        # Identify data columns to include per race
        #data_cols = [c for c in df.columns if c not in ["Race No", "ID", "Skipper", "Crew", "Club"]]
        data_cols = [c for c in df.columns if c in ["Sail No", "Boat Name", "Elapsed", "Status", "Placing"]]

        # Create a MultiIndex for columns: (Race No, data_col)
        df_pivot = df.pivot(index="ID", columns="Race No", values=data_cols)

        # The pivot creates a MultiIndex on columns: (value_col, Race No)
        # Reorder so that race numbers are the *first* level, to group by race
        df_pivot = df_pivot.swaplevel(axis=1).sort_index(axis=1, level=0)

        # Flatten column MultiIndex: e.g. ("1", "Elapsed") → "R1_Elapsed"
        df_pivot.columns = [f"R{race}_{col}" for race, col in df_pivot.columns]

        # Add series points from df_series
        if "Net Points" in self.series.df_series.columns:
            df_pivot["Series Points"] = self.series.df_series["Net Points"]

        # Optionally sort boats by rank
        if "Rank" in self.series.df_series.columns:
            df_pivot = df_pivot.reindex(self.series.df_series.sort_values("Rank").index)
        logger.debug(f'df_pivot \t= \n{df_pivot}')
        return df_pivot

    def create_display_tableJUNK(self, df_races: pd.DataFrame, df_series: pd.DataFrame) -> pd.DataFrame:
        """
        Create a regatta-style results table:
        - One row per boat (ID)
        - Each race has its own side-by-side columns (Elapsed, Place, Discard, etc.)
        - Final column is Series Points (and optionally Rank)
        """

        # Reset index for easier manipulation
        df = df_races.reset_index()

        # Identify the value columns (excluding index levels)
        value_cols = [c for c in df.columns if c not in ["Race No", "ID"]]

        # Pivot so that Race No becomes a top-level column index
        df_pivot = df.pivot(index="ID", columns="Race No", values=value_cols)

        # The pivot creates a MultiIndex on columns: (value_col, Race No)
        # Reorder so that race numbers are the *first* level, to group by race
        df_pivot = df_pivot.swaplevel(axis=1).sort_index(axis=1, level=0)

        # Flatten column MultiIndex: e.g. ("1", "Elapsed") → "R1_Elapsed"
        df_pivot.columns = [f"R{race}_{col}" for race, col in df_pivot.columns]

        # Add series-level columns
        if not df_series.empty:
            if "Net Points" in df_series.columns:
                df_pivot["Series Points"] = df_series["Net Points"]
            if "Rank" in df_series.columns:
                df_pivot.insert(0, "Rank", df_series["Rank"])

        # Sort by rank if available
        if "Rank" in df_series.columns:
            df_pivot = df_pivot.reindex(df_series.sort_values("Rank").index)

        return df_pivot

    def build_scratch_display_table(self, display_cols=("Elapsed", "Discard", "Points")) -> pd.DataFrame:
        """Assemble full regatta-style table with metadata, race data, and summary columns."""
        # display_cols = ("Elapsed", "Discard", "Points")
        df = self.series.df_races.reset_index()
        # --------------------------------------------------------------
        # Cleanup for display!
        for col in df.columns:
            if "Elapsed" in col:
                df[col] = df[col].apply(seconds_to_hms)
        # --------------------------------------------------------------
        df = df.round(5)  # significant figures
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
            if col in df.columns:
                df[col] = df[col].astype(object).apply(lambda x: func(x) if isinstance(x, (int, float)) else ("" if pd.isna(x) else x))
            # if col == "Elapsed":
            #     df[col] = df["Status"]
        # --------------------------------------------------------------
        # with pd.option_context("display.max_rows", None, "display.max_columns", None, "display.width", 0, "display.max_colwidth", None, "display.precision", 2,
        #                        "display.expand_frame_repr", False):
        #     logger.debug(f'df \t= \n{df}')

        # Identify per-race data columns (exclude index levels)
        # race_cols = [c for c in df.columns if c not in ["Race No", "ID"]]
        race_cols = [c for c in df.columns if c in display_cols]

        # Pivot race data so that races appear side-by-side
        df_pivot = df.pivot(index="ID", columns="Race No", values=race_cols)
        df_pivot = df_pivot.swaplevel(axis=1).sort_index(axis=1, level=0)
        df_pivot.columns = [f"R{race} {col}" for race, col in df_pivot.columns]

        # Merge with competitor metadata
        df_meta = self.series.df_competitors.loc[:, list(self.meta_cols)]
        df_out = df_meta.join(df_pivot, how="left")  # align by shared index ID

        # Add series summary columns
        if not self.series.df_series.empty:
            if "Rank" in self.series.df_series.columns:
                df_out.insert(0, "Rank", self.series.df_series["Rank"])
            if "Net Points" in self.series.df_series.columns:
                df_out["Series Points"] = self.series.df_series["Net Points"]

        # Sort by rank if available
        if "Rank" in df_out.columns:
            df_out = df_out.sort_values("Rank")

        # Bracket discarded placings
        logger.warning('FIXME: Check this')
        for col in df_out.columns:
            if "_Place" in col:
                discard_col = col.replace("_Place", "_Discard")
                if discard_col in df_out.columns:
                    df_out[col] = df_out.apply(lambda row: f"({int(row[col])})" if row.get(discard_col) else row[col], axis=1)

        return df_out

    # === Public interface ===

    def scratch_to_html(self, filepath: str | Path = "zSeriesScratchResult.html", is_scratch: bool = True) -> Path:
        """Export the full results table to an HTML file."""
        logger.warning('FIXME: TODO: Handicap points and placings not done yet.')
        if is_scratch:
            title: str = "Series Scratch Results"
            df_display = self.build_scratch_display_table()
        else:
            title: str = "Series Handicap Results"
            df_display = self.build_scratch_display_table(display_cols=("Corrected Elapsed", "Status", "Pre-Race Handicap", "Blend Factor",
                                                                        "Post-Race Handicap"))

        # html_table = (df_display.style.format({
        #     "Pre-Race Handicap": "{:.3f}",
        #     "Post-Race Handicap": "{:.3f}",
        # }).to_html(index=False, border=1, justify="center"))

        html_table = df_display.to_html(index=False, border=1, justify="center")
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
        path = Path(filepath)
        path.write_text(html)
        return path

    def to_pdf(self, filepath: str | Path, title: str = "Series Results") -> Path:
        """Export results table to PDF (requires weasyprint)."""
        from weasyprint import HTML
        html_path = Path(filepath).with_suffix(".html")
        self.scratch_to_html(html_path, title)
        HTML(str(html_path)).write_pdf(str(filepath))
        return Path(filepath)
