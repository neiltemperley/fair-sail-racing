"""Usage:
cd to FairSailRacing/
poetry env activate
python -m fair_sail_racing.cli calc-series FILE.xlsx
OR
In Emacs: realgud:pdb THEN poetry run python -m pdb -m fair_sail_racing.cli calc-series z1Race_Series-Template.xlsx
OR python -m pdb -m fair_sail_racing.cli calc-series z1Race_Series-Template.xlsx ; if poetry active.
And turn on compilation minor mode in realgud buffer.
Note: This is an entry point so we need absolute paths for every module.
"""
import logging
import os
import sys
import warnings
from copy import deepcopy
from pathlib import Path

import cyclopts as co
import pandas as pd
from cyclopts import App

# Need absolute path for the entry module!
from fair_sail_racing.columns.canonical import Col
from fair_sail_racing.models.ema_handicap import ProgressiveEMAHandicap
from fair_sail_racing.excel.models.competitors import CompetitorsSheet
from fair_sail_racing.excel.specs.competitors import COMPETITORS
from fair_sail_racing.excel.specs.event import EVENT
from fair_sail_racing.excel.specs.race import RACE
from fair_sail_racing.excel.specs.settings import (HANDICAP_SETTINGS,
                                                   SCRATCH_SETTINGS)
from fair_sail_racing.excel.specs.yardsticks import YARDSTICKS
from fair_sail_racing.excel.writers.template import WorkbookTemplateWriter
from fair_sail_racing.presentation.exporters.factory import ExporterKind, get_exporter
from fair_sail_racing.runcontext import RunContext  # config info
from fair_sail_racing.series import Series
from fair_sail_racing.utils import SheetWarning, simple_showwarning
from fair_sail_racing.columns.column_spec import check_duplicates, COLUMN_SPECS

#from rich.console import Console
# sys.path.append(str(Path(__file__).resolve().parents[1]))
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
# My warnings:
#warnings.simplefilter("default", SheetWarning)  # PRODUCTION warning message only.
# warnings.simplefilter("error", SheetWarning)  # DEVELPOMENT throw error with full stack trace yapf: disable
warnings.showwarning = simple_showwarning # DEVELPOMENT my function.
#
# Future warnings from pandas/python:
warnings.simplefilter("error", FutureWarning)  # DEVELPOMENT. force exit with traceback
# warnings.simplefilter("default", FutureWarning) # PRODUCTION just print and continue
# ==============================================================
app = App(
    name="FairSailRacing",  #
    help="""\
Sailing Performance and Handicapping Software.\n
Processes scratch and handicap results and provides boat performance analysis.\n    
Provides a fast way to enter sail racing results using Excel spreadsheets for input.\n  
Calculates handicaps in a more robust and fair way than existing approaches particularly\nfor typical short regatta series:\n
  * By avoiding common bias in existing approaches, such as "Fast Boat Bias" when the
    fleet mix is unbalanced or when the series or regatta is short.
  * By avoiding random results due to overly aggressive handicap corrections.
    
Neil Temperley, 2026-02-01""")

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
    input: str,
    write_back: bool = False,
):
    # NOTE: Carefully formatted for cyclopts help:..

    """Calculate series results (use with --help for options).
    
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

    # Code safety check:
    check_duplicates(COLUMN_SPECS)
    logger.warning('FIXME: Check behaviour when excel file is missing. 2026-03-25 10:31')
    logger.warning('FIXME: Check scratch sheet Discards.  Names.')

    # try:
    series = Series(race_series_workbook=input, run_context=run_context)
    # series.calc_races_with_handicap(
    #     ProgressiveEMAHandicap(
    #         series.df_competitors,
    #         series.handicap_settings.df_validated[Col.HANDICAP_BLENDING_BALANCE].iloc[0]))

    # ==============================================================
    # TEST CODE
    # --------------------------------------------------------------
    # get_exporter(
    #     ExporterKind.HTML_RACE_RESULTS,
    #     filename=f"{workbook_stem}-Handicap_Results-Max_Detail.html").export(
    #         series, table_key="handicap_max_detail")
    #  get_exporter(
    #      ExporterKind.HTML_RACE_ANALYTICS,
    #      filename=f"{workbook_stem}-Race_Analytics-Med_Detail.html").export(
    #          series, table_key="race_analytics_med_detail", is_copy_to_excel=True)

    # --------------------------------------------------------------
    # (find-file "./presentation/exporters/html_tables.py")
    get_exporter(
        ExporterKind.HTML_COMPETITOR_METRICS_EVENT,
        filename=f"{workbook_stem}-Competitor_Metrics.html").export(
            series, table_key="competitor_metrics_event", is_copy_to_excel=True)

    # get_exporter(
    #     ExporterKind.HTML_FLEET_METRICS_EVENT,
    #     filename=f"{workbook_stem}-Event_Metrics.html").export(
    #         series, table_key="event_metrics_med_detail", is_copy_to_excel=True)

    # get_exporter(
    #     ExporterKind.HTML_FLEET_METRICS_BY_RACE,
    #     filename=f"{workbook_stem}-Fleet_Metrics-Med_Detail.html").export(
    #         series, table_key="fleet_metrics_med_detail", is_copy_to_excel=True)

    # get_exporter(
    #     ExporterKind.HTML_RACE_RESULTS,
    #     filename=f"{workbook_stem}-Handicap_Results-Max_Detail.html").export(
    #         series, table_key="handicap_max_detail")

    exit(1)
    # ==============================================================
    # Extras:
    # --------------------------------------------------------------
    get_exporter(
        ExporterKind.SIGN_ON_OFF,
        filename=f"{workbook_stem}-Sign_On_Off_Sheet.html").export(series)
    # # --------------------------------------------------------------
    get_exporter(
        ExporterKind.SANITY,
        filename=f"{workbook_stem}--Internals_Check.xlsx").export(series)
    # --------------------------------------------------------------

    # get_exporter(
    #     ExporterKind.HTML_RACE_RESULTS,
    #     filename=f"{workbook_stem}-Handicap_Results-Min_Detail.html").export(
    #         series, table_key="handicap_min_detail")


    # logger.warning('FIXME: Remove PDB!')
    # import pdb; pdb.set_trace()  #### FIXME PDB #### yapf: disable


    # ==============================================================
    # Scratch:
    get_exporter(ExporterKind.HTML_RACE_RESULTS,
                 filename=f"{workbook_stem}-Scratch_Results-Med_Detail.html").export(
                     series, table_key="scratch_med_detail")


    get_exporter(
        ExporterKind.HTML_RACE_RESULTS,
        filename=f"{workbook_stem}-Scratch_Results-Min_Detail.html").export(
            series, table_key="scratch_min_detail")



    # # --------------------------------------------------------------
    # get_exporter(
    #     ExporterKind.HTML_RACE_RESULTS,
    #     filename=f"{workbook_stem}-Performance_Results-Med_Detail.html").export(
    #         series, table_key="performance_med_detail", is_copy_to_excel=True)
    # # --------------------------------------------------------------
    # Handicap:
    get_exporter(
        ExporterKind.HTML_RACE_RESULTS,
        filename=f"{workbook_stem}-Handicap_Results-Min_Detail.html").export(
            series, table_key="handicap_min_detail")
    get_exporter(
        ExporterKind.HTML_RACE_RESULTS,
        filename=f"{workbook_stem}-Handicap_Results-Club-Med_Detail.html").export(
            series, table_key="handicap_club_med_detail", is_copy_to_excel=True)
    get_exporter(
        ExporterKind.HTML_RACE_RESULTS,
        filename=f"{workbook_stem}-Handicap_Results-Med_Detail.html").export(
            series, table_key="handicap_med_detail")
    get_exporter(
        ExporterKind.HTML_RACE_RESULTS,
        filename=f"{workbook_stem}-Handicap_Results-Max_Detail.html").export(
            series, table_key="handicap_max_detail")
    # --------------------------------------------------------------
    get_exporter(ExporterKind.SAILWAVE,
                 filename=f"{workbook_stem}-SailWave.csv").export(series)
    # --------------------------------------------------------------
    CompetitorsSheet.update_workbook(series, write_back=write_back)
    # --------------------------------------------------------------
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
    # value = race_sheet.columns.pop(Col.SAIL_NO)
    # items = list(race_sheet.columns.items())
    # items.insert(2, (Col.SAIL_NO, value))
    # new_race_sheet = replace(race_sheet, columns=dict(items))

    WorkbookTemplateWriter.write_workbook(
        Path(output),
        [EVENT, SCRATCH_SETTINGS, HANDICAP_SETTINGS, YARDSTICKS, COMPETITORS, race_sheet],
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
