"""Usage:
cd to Sail_Racing/
poetry env activate
python -m sail_racing.cli
OR
In Emacs: realgud:pdb THEN poetry run python -m pdb -m sail_racing.cli calc-series z1Race_Series-Template.xlsx
And turn on compilation minor mode in realgud buffer.
"""
import logging
import os
import sys
import warnings
from copy import deepcopy
from pathlib import Path
import traceback

import pandas as pd
from cyclopts import App

from sail_racing.exporters import get_exporter

from .ema_handicap import ProgressiveEMAHandicap
from .excel.models.competitors import CompetitorsSheet
from .excel.specs.competitors import COMPETITORS
from .excel.specs.event import EVENT
from .excel.specs.race import RACE
from .excel.specs.settings import HANDICAP_SETTINGS, SCRATCH_SETTINGS
from .excel.writers.template import WorkbookTemplateWriter
from .runcontext import RunContext  # config info
from .series import Series
from .utils import SheetError, SheetWarning, simple_showwarning
from .columns.canonical import Col
from dataclasses import dataclass, FrozenInstanceError, replace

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
pd.set_option("mode.chained_assignment",
              "raise")  # pandas special warnings raise an error
# ##############################################################
# permissive (default):
warnings.simplefilter("default", SheetWarning)  # warning message only.
# strict:
# warnings.simplefilter("error", SheetWarning)  # throw error with full stack trace yapf: disable
# warnings.simplefilter("error", SheetError)  # throw error with full stack trace yapf: disable
warnings.showwarning = simple_showwarning # my function.
#
warnings.simplefilter("error", FutureWarning)  # force exit with traceback

# ==============================================================
app = App(
    name="sail_racing",  #
    help="""\
Sailing Performance and Handicapping Software.\n
Provides a fast way to enter sail racing results using Excel spreadsheets for input.
Optionally produces output suitable for results publication via SailWave.
Calculates handicaps in a more robust and fair way, removing common bias in existing approaches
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
    input: str,  # = "Race_Series.xlsx",
    # members_only: bool = False,
    write_back: bool = False,
):
    """Calculate race series results to date.

    :param input: Excel input file of Race Series.  Use option "create-template" to make an example to copy and edit.
    :param write_back: Set True to write final handicap results back to Competitors sheet.

    """
    #     :param members_only: True if we only include member in results.
    workbook_stem = Path(input).stem

    run_context = RunContext(
        # allow_invalid_columns=allow_invalid_columns,
        # special_blend_factor=special_blend_factor,
        # dump_intermediate=os.getenv("MYAPP_DUMP_INTERMEDIATE") == "1",
    )
    if run_context.is_override_active:
        logger.warning("Running with superuser overrides: %s", run_context)
    # if run_context.is_override_active:
    #     print(f"⚠ Running with superuser overrides: {run_context}")

    # try:
    series = Series(race_series_workbook=input, run_context=run_context)
    series.calc_races_with_handicap(
        ProgressiveEMAHandicap(
            series.df_competitors,
            series.handicap_settings.df["Handicap Blending Balance"].iloc[0]))
    series.score_series()
    # --------------------------------------------------------------
    # Basic exports
    get_exporter(
        "sanity",
        filename=f"{workbook_stem}--Internals_Check.xlsx").export(series)
    get_exporter("html",
                 filename=f"{workbook_stem}-Scratch_Results.html").export(
                     series, table_key="scratch_points")
    get_exporter(
        "html",
        filename=f"{workbook_stem}-Scratch_Results-Minimal.html").export(
            series, table_key="scratch_minimal")
    get_exporter(
        "html",
        filename=f"{workbook_stem}-Handicap_Results-Minimal.html").export(
            series, table_key="handicap_minimal")
    get_exporter(
        "html",
        filename=f"{workbook_stem}-Handicap_Results-Detailed.html").export(
            series, table_key="handicap_points")
    # get_exporter("sailwave",
    #              filename=f"{workbook_stem}-SailWave.csv").export(series)
    CompetitorsSheet.update_workbook(series, write_back=write_back)

    # except SheetError as e:
    #     print(e)
    # traceback.print_exc()
    # sys.exit(1)
    return True


# @app.command
# def check_competitors(
#     output: str = "summary.xlsx",
#     include_details: bool = False,
# ):
#     """Check competitor list for duplicate or missing sail numbers.

#     :param output: Output filename "summary.xlsx"
#     :param include_details: Default False.
#     :returns:
#     """
#     # s = SailingSeries()
#     # s.load_competitors(filepath)
#     # s.check_unique_sailnos()
#     logging.info("✅ Competitor list checked.")


@app.command
def make_template(test_raw: bool = False,
                  output: str = "Race_Series-Template.xlsx"):
    """Create an empty input Race Series template workbook with sheets for Competitors and Races.
    
    :param output: "Race_Series-Template.xlsx"
    """
    # Move Sail No before Finish Time on Race sheets:
    race_sheet = deepcopy(RACE)
    value = race_sheet.columns.pop(Col.SAIL_NO)
    items = list(race_sheet.columns.items())
    items.insert(2, (Col.SAIL_NO, value))
    new_race_sheet = replace(race_sheet, columns=dict(items))

    WorkbookTemplateWriter.write_workbook(
        Path(output),
        [EVENT, SCRATCH_SETTINGS, HANDICAP_SETTINGS, COMPETITORS, new_race_sheet],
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
        #dump_intermediate=cli.dump_intermediate,
        # special_blend_factor=env.get("MYAPP_BLEND_FACTOR"),
    )


if __name__ == "__main__":
    app()
