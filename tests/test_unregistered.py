"""Boats that aren't registered never affect anyone's handicap.

All data comes from the program's own template.
"""
import pandas as pd
import pytest
from openpyxl import load_workbook

from fair_sail_racing.adapters.excel import (COMPETITORS, EVENT,
                                             HANDICAP_SETTINGS, RACE,
                                             SCRATCH_SETTINGS, TEAM_SETTINGS,
                                             YARDSTICKS)
from fair_sail_racing.adapters.excel.writers.template import \
    WorkbookTemplateWriter
from fair_sail_racing.cli import calc_series
from fair_sail_racing.racingcontext import RacingContext
from fair_sail_racing.schema import Col
from fair_sail_racing.series import Series

BOAT = "UK 2000"
BOAT_ID = "WWBSUK2000"


def calculate(path, listed):
    """Handicap results when BOAT isn't registered.
    :param listed: True if BOAT is in the Competitors sheet, with
    "Registered" = No
    """
    WorkbookTemplateWriter.write_workbook(path, [
        EVENT, SCRATCH_SETTINGS, HANDICAP_SETTINGS, TEAM_SETTINGS, YARDSTICKS,
        COMPETITORS, RACE
    ])
    wb = load_workbook(path)
    ws = wb[COMPETITORS.name]
    cols = {str(cell.value): cell.column for cell in ws[1]}
    rows = [
        row for row in range(2, ws.max_row + 1)
        if ws.cell(row, cols[Col.ID.value]).value == BOAT_ID
    ]
    assert len(rows) == 1
    if listed:
        ws.cell(rows[0], cols[Col.REGISTERED.value]).value = "No"
    else:
        ws.delete_rows(rows[0])
    wb.save(path)
    return Series(str(path), RacingContext()).race_results.handicap


@pytest.fixture(scope="module")
def results(tmp_path_factory):
    folder = tmp_path_factory.mktemp("unregistered")
    return (calculate(folder / "listed.xlsx", listed=True),
            calculate(folder / "unlisted.xlsx", listed=False))


def others(df, cols):
    """Results of the other boats."""
    df = df[~df[Col.ID].isin([BOAT, BOAT_ID])]
    keys = [
        col for col in (Col.RACE_NO, Col.ID, Col.DIVISION_TYPE, Col.DIVISION)
        if col in df.columns
    ]
    return df.set_index(keys)[cols].sort_index()


def test_same_handicaps_as_when_not_listed(results):
    cols = [
        Col.HANDICAP_PRE_RACE, Col.HANDICAP_POST_RACE,
        Col.TIME_HANDICAP_HARMONIC_MEAN
    ]
    listed, unlisted = (others(r.df_for_analysis, cols) for r in results)
    pd.testing.assert_frame_equal(listed, unlisted)


def test_same_points_as_when_not_listed(results):
    cols = [Col.POINTS_RACE_HANDICAP_ADJUSTED]
    listed, unlisted = (others(r.df_for_series_scoring, cols) for r in results)
    pd.testing.assert_frame_equal(listed, unlisted)


def test_own_handicap_is_unchanged(results):
    df = results[0].df_for_analysis
    df = df[df[Col.ID].eq(BOAT_ID)]
    assert len(df) == 7
    assert df[Col.TIME_PLACING_HANDICAP].isna().all()
    assert df[Col.HANDICAP_POST_RACE].eq(1.03).all()


def test_write_back_fills_every_row(tmp_path):
    """So the whole column can be copied for the next series."""
    path = tmp_path / "series.xlsx"
    calculate(path, listed=True)
    wb = load_workbook(path)
    ws = wb[COMPETITORS.name]
    cols = {str(cell.value): cell.column for cell in ws[1]}
    row = ws.max_row + 1  # not registered and not in any race
    for col, value in {
            Col.CLASS: "Tasar",
            Col.ID: "ABSENT99",
            Col.ALIASES: "99",
            Col.DISPLAY_NO: "99",
            Col.HANDICAP_PRE_SERIES: 1.04,
            Col.HANDICAP_CONFIDENCE_PRE_SERIES: "High",
            Col.REGISTERED: "No",
    }.items():
        ws.cell(row, cols[col.value]).value = value
    wb.save(path)

    calc_series(str(path), write_back=True)

    header, *rows = load_workbook(path)[COMPETITORS.name].values
    i_id = header.index(Col.ID.value)
    i_post, i_count = (next(
        i for i, name in enumerate(header) if str(name).startswith(prefix))
                       for prefix in ("# Post-Series Handicap",
                                      "# Valid Race Count"))
    found = {r[i_id]: (r[i_post], r[i_count]) for r in rows if r[i_id]}
    assert len(found) == 9
    assert all(None not in values for values in found.values())
    assert found["ABSENT99"] == (1.04, 0)
    assert found[BOAT_ID] == (1.03, 0)
