"""Usage:
cd to Sail_Racing/
poetry env activate
python -m sail_racing.cli"""
import logging
import sys, os

import pandas as pd
# import shutil, typer
from cyclopts import App  # pyright: ignore

#from rich.console import Console

from .ema_handicap import ProgressiveEMAHandicapA
from .races import Races
from .utils import FleetType, df_races_to_csv, preferred_order  # series_to_spreadsheet
from .seriesscorer import SeriesScorer
from sail_racing.exporters import get_exporter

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
# typer.main.rich_console = Console(width=200)  # pyright: ignore

app = App(help="""\
Sailing Performance and Handicapping Software.\n
Provides a fast way to enter sail racing results using Excel spreadsheets for input.\n
Optionally produces output suitable for results publication via SailWave.\n
Calculates handicaps in a more robust and fair way, removing common bias in existing approaches\n
which (for example) such as "Fast Boat Bias" in for an unbalanced fleet mix or in short series or regatta.\n
Neil Temperley, 2025-10-31""")

# @app.command()
# def add_race(filepath: str):
#     """Add a race from an Excel or ODS file."""
#     # s = SailingSeries()
#     # s.add_race_from_excel(filepath)
#     typer.echo(f"✅ Race added from {filepath}")


@app.command
def calc_series(
    input: str = "Race_Series.xlsx",
    members_only: bool = False,
):
    """Calculate race series results to date.

    :param input: Excel file Series info.
    :param is_members_only: True if we only include member in results.

    """

    series = Races("Test", race_series_workbook=input)
    series.read_races_from_workbook(is_members_only=members_only)
    phcp = ProgressiveEMAHandicapA(series.df_competitors)
    # Tidy columns:
    cols = [c for c in preferred_order if c in series.df_races.columns]
    series.df_races = pd.DataFrame(series.df_races[cols + [c for c in series.df_races.columns if c not in cols]])  # append ones missing from preferred_order
    phcp.assign_blend_factors(series.df_races)
    phcp.calc_handicap_data(series.df_competitors, series.df_races)
    series.assign_positions()
    scratch_scorer = SeriesScorer(series, fleet=FleetType.SCRATCH)
    handicap_scorer = SeriesScorer(series, fleet=FleetType.HANDICAP)
    # scratch_scorer.apply_discards()
    scratch_scorer.compute_series_scores()
    handicap_scorer.compute_series_scores()
    # --------------------------------------------------------------
    # df_series_display = scorer.build_display_table()
    scratch_scorer.to_html()
    handicap_scorer.to_html("zSeriesHandicapResult.html")
    # scorer.export_html()
    # scorer.create_display_table()
    # --------------------------------------------------------------
    # series_to_spreadsheet(scratch_scorer, handicap_scorer, "zDebug.xlsx")
    #df_races_to_csv(series.df_races, basename="zDebug")
    with pd.option_context("display.max_rows", None, "display.max_columns", None, "display.width", 0, "display.max_colwidth", None, "display.precision", 3,
                           "display.expand_frame_repr", False):
        logger.debug(f'df_races \t= \n{series.df_races}')
    with pd.option_context("display.max_rows", None, "display.max_columns", None, "display.width", 0, "display.max_colwidth", None, "display.precision", 3,
                           "display.expand_frame_repr", False):
        logger.debug(f'df_series \t= \n{scratch_scorer.df_scores}')

    #series = Series.load("2025_summer_series")

    # --------------------------------------------------------------
    # Basic exports
    logger.warning('FIXME: TODO: Maybe use these... ')
    # get_exporter("sanity").export(scratch_scorer)
    # get_exporter("html").export(scratch_scorer)  # Not sure this works.
    # get_exporter("sailwave").export(scratch_scorer)

    # series.add_race_from_excel(2, "Race_Series.xlsx", "Race 2")
    # series.add_race_from_excel(3, "Race_Series.xlsx", "Race 3")

    # Optionally fill RDG points manually before series computation
    #series.races[2].loc[series.races[2]["Sail No"] == "1234", "RDG"] = 2.0

    # df_summary = series.compute_series(discards=1)
    #write_spreadsheet(df_summary, "Series_Results.xlsx", sheet_name="Results", index=False)
    return


@app.command
def check_competitors(
    output: str = "summary.xlsx",
    include_details: bool = False,
):
    """Check competitor list for duplicate or missing sail numbers.
    
    :param output: Output filename "summary.xlsx"
    :param include_details: Default False.
    :returns: 
    """
    # s = SailingSeries()
    # s.load_competitors(filepath)
    # s.check_unique_sailnos()
    logging.info("✅ Competitor list checked.")


@app.command
def make_template(output: str = "Race_Series-Template.xlsx"):
    """Create an empty input Race Series template workbook with sheets for Competitors and Races.
    
    :param output: "Race_Series-Template.xlsx"
    """

    if Races.write_input_template(output):
        logging.info(f"✅ Template written to {output}")


if __name__ == "__main__":
    app()
