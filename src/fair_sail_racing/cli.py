# Copyright (c) 2025-2026 Neil Temperley
# SPDX-License-Identifier: MIT
# See the LICENSE file in the project root for full license text.
# https://github.com/neiltemperley/fair-sail-racing
"""Usage:
cd to FairSailRacing/
poetry env activate
python -m fair_sail_racing.cli calc-series FILE.xlsx
OR
In Emacs: realgud:pdb THEN poetry run python -m pdb -m fair_sail_racing.cli calc-series z1Race_Series-Template.xlsx
And turn on compilation minor mode in realgud buffer.
OR python -m pdb -m fair_sail_racing.cli calc-series z1Race_Series-Template.xlsx ; if poetry active.
OR Best Method: M-x dape
with register e = "calc-series filename.xlsx"
and directory in (setq my-fair-sail-racing-test-dir '"/<full-path>/FairSailRacing/")

Note: This file is an entry point so we need absolute paths for every module.
"""
import logging
import os
import sys
import warnings
from copy import deepcopy
from pathlib import Path
from typing import Annotated

import pandas as pd
from cyclopts import App, Parameter

from fair_sail_racing.adapters.excel import (COMPETITORS, EVENT,
                                             HANDICAP_SETTINGS, RACE,
                                             SCRATCH_SETTINGS, TEAM_SETTINGS,
                                             YARDSTICKS, CompetitorsSheet,
                                             WorkbookTemplateWriter)
from fair_sail_racing.adapters.presentation import (ExporterKind, Tbl,
                                                    get_exporter)
from fair_sail_racing.schema import COLUMN_SPECS, check_duplicates
from fair_sail_racing.racingcontext import RacingContext  # config info
from fair_sail_racing.series import Series
from fair_sail_racing.logging_setup import setup_logging
from fair_sail_racing.utils import SheetError, WorkBookError, simple_showwarning

#from rich.console import Console
# sys.path.append(str(Path(__file__).resolve().parents[1]))
# ##############################################################
logger = logging.getLogger(__name__)
# ##############################################################
# pd.set_option("future.no_silent_downcasting", True)
# Pandas special warnings raise an error
warnings.filterwarnings("error", category=pd.errors.ChainedAssignmentError)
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


def _export_race_admin(series: Series, workbook_stem: str) -> None:
    """Write the sheets that only need competitors, not race results."""
    get_exporter(ExporterKind.SIGN_ON_OFF,
        series=series,
        filename_stem=workbook_stem).export(table_key=Tbl.SIGN_ON_OFF_SHEET)
    get_exporter(ExporterKind.COMPETITOR_INFO,
        series=series,
        filename_stem=workbook_stem).export(table_key=Tbl.COMPETITOR_INFO)


def _report_files(series: Series) -> None:
    """Tell the user which files were written, and which are out of date."""
    outdated = series.results_folder.outdated_files()
    if outdated:
        logger.warning(
            "These files are from an earlier run and may be out of date.  "
            "Delete them if you don't need them:\n%s",
            "\n".join(f'  "{path}"' for path in outdated))

    logger.info(f'✅ {len(series.results_folder.written_files())} files written to '
                f'"{series.results_folder.path}".')


@app.command
def calc_series(
    input: str,
    write_back: bool = False,
    cross_check: bool = False,
    debug_tables: bool = False,
):
    # NOTE: Carefully formatted for cyclopts help:..
    """Calculate series results (use with --help for options).
    
    :param input: Excel input file of Race Series.  Use command "make-template" to make an example to copy and edit.
    :param write_back: Set True to write final handicap results back to Competitors sheet.
    :param cross_check: Set True to cross check handicap calculations, with details in the results "Debug" folder.
    :param debug_tables: Set True to write an Excel copy of every HTML table to the results "Debug" folder.
    
    """
    #     :param members_only: True if we only include member in results.
    workbook_stem = Path(input).stem

    run_context = RacingContext(
        # allow_invalid_columns=allow_invalid_columns,
        # special_blend_factor=special_blend_factor,
        # dump_intermediate=os.getenv("MYAPP_DUMP_INTERMEDIATE") == "1",
        is_calc_cross_check=cross_check,
        is_debug_tables=debug_tables,
    )
    if run_context.is_override_active:
        logger.warning("Running with superuser overrides: %s", run_context)
    # if run_context.is_override_active:
    #     print(f"⚠ Running with superuser overrides: {run_context}")

    # Code safety check:
    check_duplicates(COLUMN_SPECS)
    # --------------------------------------------------------------

    series = Series(race_series_workbook=input, run_context=run_context)

    if not series.has_races:
        logger.info("No race results yet, so only the sign on/off sheet and "
                    "competitor list are written.")
        _export_race_admin(series, workbook_stem)
        _report_files(series)
        if write_back:
            logger.warning("There are no handicaps to write back yet.")
        return True


    # ##############################################################
    # TEST CODE - DELETE OR COMMENT OUT!
    # --------------------------------------------------------------
    # get_exporter(ExporterKind.HTML_RACE_RESULTS,
    #     series=series,
    #     filename_stem=workbook_stem).export(table_key=Tbl.HANDICAP_TEST)
    # exit(1)

    # --------------------------------------------------------------
    # (find-file "./presentation/specs/html_tables.py")
    # ##############################################################
    get_exporter(ExporterKind.SANITY,
        series=series,
        filename_stem=workbook_stem).export(
            filename_core="Internals_Check", filename_ext=".xlsx")
    # ##############################################################
    # TEST:
    # get_exporter(ExporterKind.HTML_TEAM_RACE_RESULTS,
    #              series=series,
    #              filename_stem=workbook_stem).export(table_key=Tbl.TEAM_HANDICAP_MIN_DETAIL)
    get_exporter(ExporterKind.HTML_TEAM_END_OF_SERIES_RESULTS,
                 series=series,
                 filename_stem=workbook_stem).export(table_key=Tbl.TEAM_EOS_SCRATCH_MIN_DETAIL)
    get_exporter(ExporterKind.HTML_TEAM_RACE_RESULTS,
                 series=series,
                 filename_stem=workbook_stem).export(table_key=Tbl.TEAM_PLACING_SCRATCH_MIN_DETAIL)
    # get_exporter(ExporterKind.HTML_RACE_RESULTS,
    #              series=series,
    #              filename_stem=workbook_stem).export(table_key=Tbl.SCRATCH_MAX_DETAIL)
    # exit()

    # ==============================================================
    # SCRATCH:
    get_exporter(ExporterKind.HTML_RACE_RESULTS,
                 series=series,
                 filename_stem=workbook_stem).export(table_key=Tbl.SCRATCH_MAX_DETAIL)
    get_exporter(ExporterKind.HTML_RACE_RESULTS,
                 series=series,
                 filename_stem=workbook_stem).export(table_key=Tbl.SCRATCH_MED_DETAIL)

    get_exporter(ExporterKind.HTML_RACE_RESULTS,
        series=series,
        filename_stem=workbook_stem).export(table_key=Tbl.SCRATCH_MIN_DETAIL)

    # --------------------------------------------------------------
    get_exporter(ExporterKind.HTML_RACE_RESULTS,
                 series=series,
                 filename_stem=workbook_stem).export(table_key=Tbl.PERFORMANCE_MED_DETAIL)

    # ==============================================================
    # HANDICAP:
    get_exporter(ExporterKind.HTML_RACE_RESULTS,
        series=series,
        filename_stem=workbook_stem).export(table_key=Tbl.HANDICAP_MAX_DETAIL)
    get_exporter(ExporterKind.HTML_RACE_RESULTS,
        series=series,
        filename_stem=workbook_stem).export(table_key=Tbl.HANDICAP_MED_DETAIL_CLUB)
    get_exporter(ExporterKind.HTML_RACE_RESULTS,
        series=series,
        filename_stem=workbook_stem).export(table_key=Tbl.HANDICAP_MED_DETAIL)

    get_exporter(ExporterKind.HTML_RACE_RESULTS,
        series=series,
        filename_stem=workbook_stem).export(table_key=Tbl.HANDICAP_MIN_DETAIL_CLUB)

    get_exporter(ExporterKind.HTML_RACE_RESULTS,
        series=series,
        filename_stem=workbook_stem).export(table_key=Tbl.HANDICAP_MIN_DETAIL)

    # exit(1)
    # --------------------------------------------------------------
    # Summary and Analysis results:
    get_exporter(
        ExporterKind.HTML_COMPETITOR_METRICS_EVENT,
        series=series,
        filename_stem=workbook_stem).export(
            table_key=Tbl.COMPETITOR_METRICS_EVENT)


    get_exporter(
        ExporterKind.HTML_FLEET_METRICS_EVENT,
        series=series,
        filename_stem=workbook_stem,
        ).export(table_key=Tbl.FLEET_METRICS_EVENT)

    get_exporter(
        ExporterKind.HTML_FLEET_METRICS_BY_RACE,
        series=series,
        filename_stem=workbook_stem,
        ).export(table_key=Tbl.FLEET_METRICS_BY_RACE)

    # exit(1)

    # ==============================================================
    # Extras:
    # --------------------------------------------------------------
    _export_race_admin(series, workbook_stem)

    get_exporter(ExporterKind.SAILWAVE,
                 series=series,
                 filename_stem=workbook_stem).export(table_key=Tbl.SAILWAVE_INPUT_FILE)

    # ==============================================================
    _report_files(series)

    # ==============================================================
    CompetitorsSheet.update_workbook(series, write_back=write_back)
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
    
    An existing file is never replaced.

    :param output: "Race_Series-Template.xlsx"
    """
    if Path(output).exists():
        print(
            f"❌ '{output}' already exists, so no template was written.\n"
            "   Choose another name with --output, or rename or delete the "
            "existing file first.",
            file=sys.stderr)
        sys.exit(1)
    race_sheet = deepcopy(RACE)
    WorkbookTemplateWriter.write_workbook(
        Path(output),
        [EVENT, SCRATCH_SETTINGS, HANDICAP_SETTINGS, TEAM_SETTINGS, YARDSTICKS, COMPETITORS, race_sheet],
    )
    print(f"✅ Wrote template '{output}'.")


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


def user_error_message(exc: Exception) -> str:
    """Describe an error for a regular user, without a traceback.

    :param exc: the error that stopped the program
    :returns: message to print
    """
    if isinstance(exc, (SheetError, WorkBookError)):
        return str(exc)  # already written for the user
    if isinstance(exc, PermissionError) and exc.filename:
        return (f"\n❌ Cannot open or write '{exc.filename}' (permission denied).\n"
                "  If it is open in another program, close it and try again.")
    return (f"\n❌ Unexpected problem: {type(exc).__name__}: {exc}\n"
            "  This may be a fault in the program rather than in your workbook.\n"
            "  To see the full details for a bug report, run it again with "
            "--verbose before the command name.")


@app.meta.default
def launcher(
    *tokens: Annotated[str, Parameter(show=False, allow_leading_hyphen=True)],
    verbose: Annotated[bool, Parameter(negative=())] = False,
    quiet: Annotated[bool, Parameter(negative=())] = False,
):
    """Global options, given before the command.

    :param verbose: Show debug messages, and full details of any error.
    :param quiet: Only show warnings and errors.
    """
    level = (logging.DEBUG if verbose
             else logging.WARNING if quiet
             else logging.INFO)
    dev_config = setup_logging(level)
    try:
        return app(tokens)
    except Exception as exc:
        if verbose or dev_config:
            raise  # developers get the full traceback
        print(user_error_message(exc), file=sys.stderr)
        sys.exit(1)


def main():
    """Entry point: parse global options, set up logging, run the command."""
    app.meta()


if __name__ == "__main__":
    main()
