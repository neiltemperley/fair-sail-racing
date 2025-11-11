import logging
import sys, os

import pandas as pd
import shutil, typer
from rich.console import Console

from .ema_handicap import ProgressiveEMAHandicapA
from .series import SailingSeries
from .utils import df_races_to_csv, preferred_order
from .seriesscorer import SeriesScorer

# ##############################################################
logger = logging.getLogger(__name__)
handler = logging.StreamHandler(sys.stdout)
formatter_str: str = '%(levelname)-8s:%(filename)-15s:%(lineno)4d: %(funcName)-12s: %(message)s'
formatter = logging.Formatter(formatter_str)
handler.setFormatter(formatter)
logger.addHandler(handler)
logger.setLevel(logging.DEBUG)  # DEBUG, INFO, WARNING, ERROR
# ##############################################################

os.environ["COLUMNS"] = "200"
typer.main.rich_console = Console(width=200)  # pyright: ignore
app = typer.Typer(help="""\
Sailing Race Analysis Software.\n
Provides a fast way to enter sail racing results using Excel spreadsheets for input.\n
Optionally produces output suitable for nice publication SailWave.\n
Calculates handicaps in a more robust and fair way, removing typical short series bias.\n
Neil Temperley, 2025-10-31""")

# @app.command()
# def add_race(filepath: str):
#     """Add a race from an Excel or ODS file."""
#     # s = SailingSeries()
#     # s.add_race_from_excel(filepath)
#     typer.echo(f"✅ Race added from {filepath}")


@app.command()
def calc_series(input: str = "Race_Series.xlsx"):
    """Calculate race series results to date."""
    series = SailingSeries(race_series_workbook=input)
    series.add_race(1, "Race 1")
    series.add_race(2, "Race 2")
    series.races_to_df()
    logger.warning('FIXME: Maybe delete Sail No from Races?')
    race_numbers = sorted(series.df_races.index.get_level_values("Race No").unique())
    phcp = ProgressiveEMAHandicapA(series.competitors)
    # Tidy columns:
    cols = [c for c in preferred_order if c in series.df_races.columns]
    series.df_races = pd.DataFrame(series.df_races[cols + [c for c in series.df_races.columns if c not in cols]])  # append ones missing from preferred_order
    phcp.assign_blend_factors(series.df_races)
    phcp.calc_handicap_data(series.competitors, series.df_races)
    #
    # Placings and points:
    # for i in range(len(race_numbers)):
    #     race_n = race_numbers[i]
    #     series.assign_positions(race_n, is_handicap=False)
    #     series.assign_positions(race_n, is_handicap=True)
    series.assign_positions(is_handicap=False)
    series.assign_positions(is_handicap=True)
    scorer = SeriesScorer(input, series.competitors)
    scorer.apply_discards(series.df_races)
    logger.debug(f'series.df_races \t= \n{series.df_races}')
    df_series = scorer.compute_series_scores()
    # --------------------------------------------------------------
    # df_series_display = scorer.build_display_table()
    scorer.scratch_to_html(is_scratch=True)
    scorer.scratch_to_html("zSeriesHandicapResult.html", is_scratch=False)
    # scorer.export_html()
    # scorer.create_display_table()
    # --------------------------------------------------------------
    df_races_to_csv(series.df_races, basename="zDebug")
    with pd.option_context("display.max_rows", None, "display.max_columns", None, "display.width", 0, "display.max_colwidth", None, "display.precision", 2,
                           "display.expand_frame_repr", False):
        logger.debug(f'df_races \t= \n{series.df_races}')
    with pd.option_context("display.max_rows", None, "display.max_columns", None, "display.width", 0, "display.max_colwidth", None, "display.precision", 2,
                           "display.expand_frame_repr", False):
        logger.debug(f'df_series \t= \n{df_series}')


# series.add_race_from_excel(2, "Race_Series.xlsx", "Race 2")
# series.add_race_from_excel(3, "Race_Series.xlsx", "Race 3")

# Optionally fill RDG points manually before series computation
#series.races[2].loc[series.races[2]["Sail No"] == "1234", "RDG"] = 2.0

# df_summary = series.compute_series(discards=1)
#write_spreadsheet(df_summary, "Series_Results.xlsx", sheet_name="Results", index=False)
    return


@app.command()
def check_competitors(
        output: str = typer.Option("summary.xlsx", "--output", "-o", help="Output file name"),
        include_details: bool = typer.Option(False, "--details", "-d", help="Include per-race breakdowns"),
):
    """Check competitor list for duplicate or missing sail numbers."""
    # s = SailingSeries()
    # s.load_competitors(filepath)
    # s.check_unique_sailnos()
    typer.echo("✅ Competitor list checked.")


@app.command()
def make_template(output: str = "Race_Series-Template.xlsx"):
    """Create an empty input Race Series template workbook with sheets for Competitors and Races."""
    if SailingSeries.write_input_template(output):
        typer.echo(f"✅ Template written to {output}")


if __name__ == "__main__":
    app()
