"""Tests for the advice given when "Handicap Exclude" is "Check".

All data is invented or comes from the program's own template.
"""
import logging

import pandas as pd
import pytest
from openpyxl import load_workbook

from fair_sail_racing.adapters.excel import (COMPETITORS, EVENT,
                                             HANDICAP_SETTINGS, RACE,
                                             SCRATCH_SETTINGS, TEAM_SETTINGS,
                                             YARDSTICKS)
from fair_sail_racing.adapters.excel.normalisation import Normalisation
from fair_sail_racing.adapters.excel.writers.template import \
    WorkbookTemplateWriter
from fair_sail_racing.domain.handicap.outlier_check import (
    IS_OUTLIER, MINUTES_PER_HOUR_SLOWER, PERFORMANCE, STD_DEVNS,
    find_outliers, report_outliers)
from fair_sail_racing.racingcontext import RacingContext
from fair_sail_racing.schema import Col
from fair_sail_racing.series import Series

BOAT = "2872"
OTHERS = ["A1", "B2", "C3"]


def make_race(time, handicap=1.0, blend_factor=0.3, is_her=False,
              boat_class="Tasar", others=OTHERS):
    """One race where BOAT is checked.  The other boats sail to their handicaps
    in 100 so the expected time for BOAT is 100 / handicap."""
    performance = 100.0 / time
    rows = [{
        Col.SHEET: "Race 5",
        Col.RACE_NO: 5,
        Col.EXCEL_ROW_NO: row_no,
        Col.ID: boat,
        Col.BOAT_NO: boat,
        Col.CLASS: boat_class,
        Col.REGISTERED: True,
        Col.TIME_ELAPSED_RAW: time if boat == BOAT else 100.0,
        Col.TIME_YARDSTICK_HANDICAP_POST_REDRESS: time if boat == BOAT else 100.0,
        Col.TIME_PLACING_HANDICAP: time * handicap if boat == BOAT else 100.0,
        Col.HANDICAP_PRE_RACE: handicap if boat == BOAT else 1.0,
        Col.HANDICAP_POST_RACE:
        handicap + 0.3 * (performance - handicap) if boat == BOAT else 1.0,
        Col.NOMINAL_BLEND_FACTOR: blend_factor,
        Col.NOMINAL_HER: is_her,
        Col.HANDICAP_EXCLUDE: False,
        Col.HANDICAP_CHECK: boat == BOAT,
    } for row_no, boat in enumerate([BOAT, *others], start=2)]
    return pd.DataFrame(rows)


def check(time, **kwargs):
    df = find_outliers(make_race(time, **kwargs))
    assert len(df) == 1
    return df.iloc[0]


def table_cells(line):
    return [cell.strip() for cell in line.strip().strip("│").split("│")]


def issue_text(record):
    """The ISSUE column without wrapping."""
    lines = [table_cells(line) for line in record.getMessage().splitlines()
             if "│" in line]
    return " ".join(cells[lines[0].index("ISSUE")] for cells in lines[1:])


def report(caplog, *args, **kwargs):
    with caplog.at_level(logging.WARNING):
        report_outliers(make_race(*args, **kwargs), workbook_name="invented.xlsx")
    assert len(caplog.records) == 1
    return caplog.records[0].getMessage()


@pytest.mark.parametrize("time, expected, minutes", [
    (100.0, False, 0),
    (105.0, False, 3),
    (110.0, True, 6),  # slow
    (90.0, True, -6),  # fast
])
def test_unusual_results_are_outliers(time, expected, minutes):
    row = check(time)
    assert row[IS_OUTLIER] == expected
    assert row[MINUTES_PER_HOUR_SLOWER] == pytest.approx(minutes)


def test_judged_against_the_handicap():
    """A fast boat sailing to its handicap isn't an outlier."""
    row = check(100 / 1.2, handicap=1.2)
    assert row[PERFORMANCE] == pytest.approx(1.2)
    assert row[STD_DEVNS] == pytest.approx(0)
    assert check(100.0, handicap=1.2)[IS_OUTLIER]


def test_checked_result_is_not_in_the_reference_time():
    # Handicap performance would be nearer 1.0 if it was included:
    row = check(110.0)
    assert row[STD_DEVNS] == pytest.approx((100 / 110 - 1) / 0.035)


def test_excluded_results_are_not_in_the_reference_time():
    df = make_race(100.0)
    df.loc[1, Col.TIME_PLACING_HANDICAP] = 150.0
    df.loc[1, Col.HANDICAP_EXCLUDE] = True
    assert find_outliers(df).iloc[0][STD_DEVNS] == pytest.approx(0)


@pytest.mark.parametrize("kwargs, expected", [
    ({"others": []}, "no other boats in this race"),
    ({"blend_factor": 1.0}, "first result for a boat with Zero confidence"),
])
def test_cannot_be_judged(caplog, kwargs, expected):
    message = report(caplog, 110.0, **kwargs)
    assert "Can't be checked" in message
    assert "Not checked" in message
    assert expected in issue_text(caplog.records[0])


@pytest.mark.parametrize("boat_class, is_guide", [("Tasar", False),
                                                  ("MG", True)])
def test_table(caplog, boat_class, is_guide):
    message = report(caplog, 110.0, boat_class=boat_class)
    row = next(line for line in message.splitlines() if BOAT in line)
    # Points to the sheet and row, then performance and change in handicap:
    assert table_cells(row)[:5] == ["Race 5", "2", BOAT, "0.909", "1.000 → 0.973"]
    assert "Unusual: about 6 minutes slower" in message
    assert "invented.xlsx" in message
    assert ("only a guide" in message) == is_guide
    assert "less certain" not in message


def test_table_before_handicap_is_established(caplog):
    report(caplog, 110.0, is_her=True)
    assert "less certain" in issue_text(caplog.records[0])


def test_performance_keeps_three_decimals(caplog):
    assert " 1.000 " in report(caplog, 100.0, handicap=1.05)


def test_nothing_marked_shows_nothing(caplog):
    df = make_race(110.0)
    df[Col.HANDICAP_CHECK] = False
    report_outliers(df, workbook_name="invented.xlsx")
    assert not caplog.records


# --------------------------------------------------------------
# Whole program:


@pytest.fixture
def calc_with(tmp_path, monkeypatch):
    """Returns a function that calculates a series with one cell changed."""
    monkeypatch.chdir(tmp_path)

    def _calc(value, boat=BOAT, race="Race 5", heading=Col.HANDICAP_EXCLUDE.value,
              listed=True):
        path = tmp_path / "series.xlsx"
        WorkbookTemplateWriter.write_workbook(path, [
            EVENT, SCRATCH_SETTINGS, HANDICAP_SETTINGS, TEAM_SETTINGS,
            YARDSTICKS, COMPETITORS, RACE])
        wb = load_workbook(path)
        ws = wb[race]
        cols = {str(c.value): c.column for c in ws[1]}
        rows = [r for r in range(2, ws.max_row + 1)
                if ws.cell(r, cols[Col.BOAT_NO]).value == boat]
        assert len(rows) == 1
        ws.cell(rows[0], cols[Col.HANDICAP_EXCLUDE]).value = value
        ws.cell(1, cols[Col.HANDICAP_EXCLUDE]).value = heading
        if not listed:
            ws = wb[COMPETITORS.name]
            cols = {str(c.value): c.column for c in ws[1]}
            rows = [r for r in range(2, ws.max_row + 1)
                    if ws.cell(r, cols[Col.DISPLAY_NO]).value == boat]
            assert len(rows) == 1
            ws.delete_rows(rows[0])
        wb.save(path)
        series = Series(race_series_workbook=str(path),
                        run_context=RacingContext())
        return series.race_results.handicap

    return _calc


@pytest.mark.parametrize("value", ["Check", "check", " CHECK "])
def test_check_is_recognised(value):
    assert Normalisation.is_handicap_check(value)
    assert Normalisation.handicap_exclude_value(value) is False


def test_check_only_advises(calc_with, caplog):
    results_no = calc_with("No")
    assert "outlier_check" not in {r.module for r in caplog.records}
    with caplog.at_level(logging.WARNING):
        results = calc_with("Check")
    records = [r for r in caplog.records if r.module == "outlier_check"]
    assert len(records) == 1  # once, not once for each progressive score
    row = next(line for line in records[0].getMessage().splitlines()
               if f" {BOAT} " in line)
    assert "Race 5" in row
    # No result changes:
    pd.testing.assert_frame_equal(results.df_for_series_scoring,
                                  results_no.df_for_series_scoring)
    pd.testing.assert_series_equal(
        results.df_for_analysis[Col.HANDICAP_POST_RACE],
        results_no.df_for_analysis[Col.HANDICAP_POST_RACE])


def test_check_of_a_boat_that_is_not_registered(calc_with, caplog):
    with caplog.at_level(logging.WARNING):
        calc_with("Check", boat="USA 1984", listed=False)
    records = [r for r in caplog.records if r.module == "outlier_check"]
    assert len(records) == 1
    assert "aren't used for handicapping" in issue_text(records[0])


def test_check_without_a_usable_time(calc_with, caplog):
    with caplog.at_level(logging.WARNING):
        calc_with("Check", boat="5678", race="Race 1")  # DSQ
    assert "has no effect here" in " ".join(caplog.text.split())
    assert "outlier_check" not in {r.module for r in caplog.records}


def test_check_in_switched_off_column(calc_with, caplog):
    heading = f"# {Col.HANDICAP_EXCLUDE}"
    with caplog.at_level(logging.WARNING):
        calc_with("Check", heading=heading)
    assert f'has no effect in column "{heading}"' in caplog.text
