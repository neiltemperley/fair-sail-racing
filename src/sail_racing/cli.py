"""Usage:
cd to Sail_Racing/
poetry env activate
python -m sail_racing.cli"""
import logging
import os
import sys
import warnings
from copy import deepcopy
from pathlib import Path

import pandas as pd
from cyclopts import App
from scipy.stats import cumfreq  # pyright: ignore

from sail_racing.exporters import get_exporter

from .ema_handicap import ProgressiveEMAHandicapA
from .excel.specs.competitors import COMPETITORS
from .excel.specs.discards import DISCARDS
from .excel.specs.event import EVENT
from .excel.specs.handicapping import HANDICAPPING
from .excel.specs.race import RACE
from .excel.writers.template import WorkbookTemplateWriter
from .series import Series
from .utils import FleetType, SheetError, SheetWarning, simple_showwarning
from .runcontext import RunContext  # config info

#from rich.console import Console

# ##############################################################
logger = logging.getLogger(__name__)
handler = logging.StreamHandler(sys.stdout)
formatter_str: str = '%(levelname)-8s:%(filename)-15s:%(lineno)4d: %(funcName)-12s: %(message)s'
formatter = logging.Formatter(formatter_str)
handler.setFormatter(formatter)
logger.addHandler(handler)
logger.setLevel(logging.DEBUG)  # DEBUG, INFO, WARNING, ERROR
# ##############################################################
#os.environ["COLUMNS"] = "200"
pd.set_option("future.no_silent_downcasting", True)
# ##############################################################
# permissive (default)
warnings.simplefilter("default", SheetWarning)
# strict
# warnings.simplefilter("error", SheetWarning)
warnings.showwarning = simple_showwarning
warnings.simplefilter("error", FutureWarning)  #force traceback

# ==============================================================
app = App(
    name="sail_racing",  #
    help="""\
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
# ==============================================================

SUPERUSER = os.getenv("SAILRACING_SUPERUSER"
                      ) == "1"  # if environment var == 1 set SUPERUSER mode.


@app.command
def calc_series(
    input: str = "Race_Series.xlsx",
    members_only: bool = False,
):
    """Calculate race series results to date.

    :param input: Excel file Series info.
    :param members_only: True if we only include member in results.

    """
    run_context = RunContext(
        # allow_invalid_columns=allow_invalid_columns,
        # special_blend_factor=special_blend_factor,
        # dump_intermediate=os.getenv("MYAPP_DUMP_INTERMEDIATE") == "1",
    )
    if run_context.is_override_active:
        logger.warning("Running with superuser overrides: %s", run_context)
    # if run_context.is_override_active:
    #     print(f"⚠ Running with superuser overrides: {run_context}")

    try:
        series = Series("Test",
                        race_series_workbook=input,
                        run_context=run_context)
        # series.read_races_from_workbook(is_members_only=members_only)
        phcp = ProgressiveEMAHandicapA(
            series.df_competitors,
            series.handicapping.df["Handicap Blending Balance"].iloc[0])
        phcp.assign_blend_factors(series.df_races)
        phcp.calc_handicap_data(series.df_competitors, series.df_races)
        # logger.debug(f'series.df_competitors \t= \n{series.df_competitors}')
        series.assign_positions()
        # --------------------------------------------------------------
        series.to_spreadsheet("zDebug.xlsx")  # for debugging
        #df_races_to_csv(series.df_races, basename="zDebug")
        # with pd.option_context("display.max_rows", None, "display.max_columns", None, "display.width", 0, "display.max_colwidth", None, "display.precision", 3,
        #                        "display.expand_frame_repr", False):
        #     logger.debug(f'df_races \t= \n{series.df_races}')
        #
        # --------------------------------------------------------------
        # with pd.option_context("display.max_rows", None, "display.max_columns", None, "display.width", 0, "display.max_colwidth", None, "display.precision", 3,
        #                        "display.expand_frame_repr", False):
        #     df_scores = series.scorer(fleet=FleetType.SCRATCH).compute_series_scores()
        #     logger.debug(f'fleet=FleetType.SCRATCH df_series \t= \n{df_scores}')
        # --------------------------------------------------------------
        #series = Series.load("2025_summer_series")

        # --------------------------------------------------------------
        # Basic exports
        get_exporter("sanity").export(series)
        get_exporter("html", filename="scratch_results.html").export(
            series, FleetType.SCRATCH, display_cols=("Place"))
        get_exporter("html", filename="handicap_results.html").export(
            series, FleetType.HANDICAP, display_cols=("Place"))
        get_exporter("sailwave").export(series)
    except SheetError as e:
        print(e)
        sys.exit(1)
    return True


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
def make_template(test_raw: bool = False,
                  output: str = "Race_Series-Template.xlsx"):
    """Create an empty input Race Series template workbook with sheets for Competitors and Races.
    
    :param output: "Race_Series-Template.xlsx"
    """
    # Move Sail No before Finish Time:
    race = deepcopy(RACE)
    race.columns.insert(2, race.columns.pop(0))

    WorkbookTemplateWriter.write_workbook(
        Path(output),
        [EVENT, DISCARDS, HANDICAPPING, COMPETITORS, race],
    )
    # logging.info(f"✅ Wrote template '{output}'.")
    print(f"✅ Wrote template '{output}'.")
    # if Series.write_input_template(output):
    #     logging.info(f"✅ Template written to {output}")


@app.command()  # hidden=True) later cyclopts option
def doctor(TDB: bool = False
           # dump_dataframe: bool = False,
           # trace_pipeline: bool = False,
           ):
    """Special hidden Super User options.
    
    :param TBD: not implemented yet.
    """

    if not SUPERUSER:
        # Hide existence unless explicitly invoked
        print(
            "❌ Internal diagnostics are disabled.\n"
            "Enable with:\n"
            f"  SAILRACING_SUPERUSER=1 {app.name} doctor\n"
            "Exiting...",
            file=sys.stderr)
        sys.exit(2)

    # if not SUPERUSER:
    #     # Hide existence unless explicitly invoked
    #     print("❌ Undocumented Super User command! Exiting...", file=sys.stderr)
    #     sys.exit(2)

    # if not SUPERUSER:
    #     raise RuntimeError("Superuser mode disabled. "
    #                        "Set SAILRACING_SUPERUSER=1")

    # if dump_dataframe:
    #     print("DUMMY Dumping intermediate DataFrames")

    # if trace_pipeline:
    #     print("DUMMY Tracing pipeline")


def build_run_context(cli, env):
    if os.getenv("MYAPP_SUPERUSER") != "1":
        return RunContext()

    return RunContext(
        allow_invalid_columns=cli.allow_invalid_columns,
        dump_intermediate=cli.dump_intermediate,
        # special_blend_factor=env.get("MYAPP_BLEND_FACTOR"),
    )


if __name__ == "__main__":
    app()
