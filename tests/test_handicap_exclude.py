"""Tests for the "Handicap Exclude" column in race sheets.

Workbooks come from the program's own template, so all data is invented.
"""
import logging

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
from fair_sail_racing.domain.handicap.ema_handicap import \
    ProgressiveEMAHandicap
from fair_sail_racing.racingcontext import RacingContext
from fair_sail_racing.schema import Col
from fair_sail_racing.series import Series
from fair_sail_racing.utils import SheetError

BOAT = "2872"  # High confidence
BOAT_ID = "HNTH2872"
SPECS = [EVENT, SCRATCH_SETTINGS, HANDICAP_SETTINGS, TEAM_SETTINGS,
         YARDSTICKS, COMPETITORS, RACE]


@pytest.fixture
def make_workbook(tmp_path, monkeypatch):
    """Returns a function that writes a workbook with results tagged.
    tags = {(race_no, boat_no or None for all): (tag, comment)}"""
    monkeypatch.chdir(tmp_path)  # outputs are written here

    def _make(tags=None, name="series.xlsx", heading=Col.HANDICAP_EXCLUDE.value):
        path = tmp_path / name
        WorkbookTemplateWriter.write_workbook(path, SPECS)
        wb = load_workbook(path)
        for race_no in range(1, 8):
            ws = wb[f"Race {race_no}"]
            headings = {str(c.value).lstrip("# "): c.column for c in ws[1]}
            col = headings[Col.HANDICAP_EXCLUDE]
            ws.cell(1, col).value = heading
            for (tag_race, boat), (tag, comment) in (tags or {}).items():
                for row in range(2, 10):
                    boat_no = ws.cell(row, headings[Col.BOAT_NO]).value
                    if tag_race == race_no and boat in (None, boat_no):
                        ws.cell(row, col).value = tag
                        ws.cell(row, headings[Col.COMMENT]).value = comment
        wb.save(path)
        return path

    return _make


def analyse(path) -> pd.DataFrame:
    series = Series(race_series_workbook=str(path), run_context=RacingContext())
    df = series.race_results.handicap.df_for_analysis
    return df.set_index([Col.RACE_NO, Col.ID]).sort_index()


def scored(path) -> pd.DataFrame:
    series = Series(race_series_workbook=str(path), run_context=RacingContext())
    df = series.race_results.handicap.df_for_series_scoring
    df = df[df[Col.DIVISION].eq("All")]
    return df.set_index([Col.RACE_NO, Col.ID]).sort_index()


def test_untagged_matches_missing_column(make_workbook):
    df_no = analyse(make_workbook())
    df_missing = analyse(make_workbook(heading="# Not used"))
    pd.testing.assert_series_equal(df_no[Col.HANDICAP_POST_RACE],
                                   df_missing[Col.HANDICAP_POST_RACE])


def test_excluded_result_leaves_handicaps_alone(make_workbook):
    df_base = analyse(make_workbook())
    df = analyse(make_workbook({(5, BOAT): ("Yes", "Broken tiller")}))
    row = df.loc[(5, BOAT_ID)]

    # This boat: handicap unchanged, but its performance is still shown.
    assert row[Col.HANDICAP_POST_RACE] == row[Col.HANDICAP_PRE_RACE]
    assert row[Col.BLEND_FACTOR] == 0
    assert row[Col.PERFORMANCE_INCREASE] == 0
    assert pd.notna(row[Col.PERFORMANCE_RACE_SCRATCH])
    assert df.loc[(6, BOAT_ID), Col.HANDICAP_PRE_RACE] == row[Col.HANDICAP_PRE_RACE]

    # Reference time is the harmonic mean of the other boats:
    times = df.loc[5, Col.TIME_PLACING_HANDICAP].drop(BOAT_ID).dropna()
    expected = len(times) / (1 / times).sum()
    assert row[Col.TIME_HANDICAP_HARMONIC_MEAN] == pytest.approx(expected)
    assert expected != pytest.approx(
        df_base.loc[(5, BOAT_ID), Col.TIME_HANDICAP_HARMONIC_MEAN])

    # Earlier races are unaffected and the race isn't counted as valid:
    pd.testing.assert_series_equal(df.loc[1:4, Col.HANDICAP_POST_RACE],
                                   df_base.loc[1:4, Col.HANDICAP_POST_RACE])
    assert (row[Col.VALID_COUNT]
            == df_base.loc[(5, BOAT_ID), Col.VALID_COUNT] - 1)


def test_place_and_points_kept(make_workbook):
    cols = [Col.PLACE_RACE_HANDICAP, Col.POINTS_RACE_HANDICAP_ADJUSTED]
    df_base = scored(make_workbook())
    df = scored(make_workbook({(5, BOAT): ("Yes", "Broken tiller")}))
    pd.testing.assert_frame_equal(df.loc[5, cols], df_base.loc[5, cols])
    assert pd.notna(df.loc[(5, BOAT_ID), Col.PLACE_RACE_HANDICAP])


def test_excluded_during_establishment(make_workbook):
    """Uses up a Handicap Establishment Race: scores maximum points without a
    place, but the boat doesn't need an extra one.  Confidence doesn't build."""
    pts = Col.POINTS_RACE_HANDICAP_ADJUSTED
    df_base = scored(make_workbook())
    assert df_base.loc[(1, BOAT_ID), Col.NOMINAL_HER]
    df = scored(make_workbook({(1, BOAT): ("Yes", "Broken tiller")}))

    pd.testing.assert_series_equal(df[Col.NOMINAL_HER], df_base[Col.NOMINAL_HER])
    assert pd.isna(df.loc[(1, BOAT_ID), Col.PLACE_RACE_HANDICAP])
    assert df.loc[(1, BOAT_ID), pts] == df.loc[(1, BOAT_ID), Col.PENALTY_BASIS]
    assert pd.notna(df.loc[(4, BOAT_ID), Col.PLACE_RACE_HANDICAP])
    # Nobody's race 1 results change:
    cols = [Col.PLACE_RACE_HANDICAP, pts]
    pd.testing.assert_frame_equal(df.loc[1, cols], df_base.loc[1, cols])


# The template has 3 Handicap Establishment Races.
@pytest.mark.parametrize("start, n_excluded, expected", [
    ("Zero", 1, None),  # reaches Medium
    ("Zero", 2, "Low"),
    ("Zero", 3, "Zero"),
    ("Low", 2, None),
    ("Low", 3, "Low"),
    ("Medium", 3, None),
    ("High", 3, None),
])
def test_low_confidence_warning(make_workbook, caplog, start, n_excluded,
                                expected):
    path = make_workbook({(n, BOAT): ("Yes", "Broken tiller")
                          for n in range(1, n_excluded + 1)})
    wb = load_workbook(path)
    ws = wb["Competitors"]
    headings = {str(c.value).lstrip("# "): c.column for c in ws[1]}
    rows = [r for r in range(2, ws.max_row + 1)
            if ws.cell(r, headings[Col.ID]).value == BOAT_ID]
    assert len(rows) == 1
    ws.cell(rows[0], headings[Col.HANDICAP_CONFIDENCE_PRE_SERIES]).value = start
    if start == "Zero":  # the only handicap allowed
        ws.cell(rows[0], headings[Col.HANDICAP_PRE_SERIES]).value = 1.0
    wb.save(path)

    with caplog.at_level(logging.WARNING):
        analyse(path)
    messages = [r.getMessage() for r in caplog.records
                if "confidence in its handicap" in r.getMessage()]
    if expected is None:
        assert not messages
    else:
        assert len(messages) == 1
        assert f'Boat "{BOAT}"' in messages[0]
        assert "after Race 3" in messages[0]
        assert f"only {expected} confidence" in messages[0]


def test_early_disqualification_keeps_penalty(make_workbook):
    """DSQ scores penalty points whether or not it is excluded."""
    pts = Col.POINTS_RACE_HANDICAP_ADJUSTED
    df_base = scored(make_workbook())
    df = scored(make_workbook({(1, "5678"): ("Yes", "Broke rule 42.")}))
    dsq = df_base.loc[1][df_base.loc[1, Col.SCORING_CODE].eq("DSQ")].index
    assert len(dsq) == 1
    assert df.loc[(1, dsq[0]), pts] == df_base.loc[(1, dsq[0]), pts]
    assert df.loc[(1, dsq[0]), pts] > df.loc[(1, dsq[0]), Col.PENALTY_BASIS]


def test_whole_race_excluded(make_workbook, caplog):
    path = make_workbook({(5, None): ("Yes", "Course shortened twice")})
    with caplog.at_level(logging.WARNING):
        df = analyse(path)
    race = df.loc[5]
    pd.testing.assert_series_equal(race[Col.HANDICAP_POST_RACE],
                                   race[Col.HANDICAP_PRE_RACE],
                                   check_names=False)
    assert df.loc[7, Col.HANDICAP_POST_RACE].notna().all()
    assert "no reference time" in caplog.text
    assert calc_series(str(path))  # exports still work


def test_statistics_ignore_excluded(make_workbook):
    path = make_workbook({(5, BOAT): ("Yes", "Broken tiller")})
    series = Series(race_series_workbook=str(path), run_context=RacingContext())
    stats = series.division_series_results.df_event_stats_by_competitor
    perf = analyse(path).xs(BOAT_ID, level=Col.ID)[Col.PERFORMANCE_RACE_SCRATCH]
    assert stats.loc[BOAT_ID, Col.PERFORMANCE_RACE_SCRATCH_MEAN] == pytest.approx(
        perf.drop(5).mean())


def test_cross_check_passes(make_workbook, caplog):
    df = analyse(make_workbook({(5, BOAT): ("Yes", "Broken tiller")}))
    with caplog.at_level(logging.ERROR):
        ProgressiveEMAHandicap.validate_calculations(df.reset_index())
    assert "large calculation errors" not in caplog.text


def test_cross_check_finds_handicap_not_matching_time(make_workbook, caplog):
    """The pre-race handicap must agree with the time it was applied to."""
    df = analyse(make_workbook())
    df.loc[(5, BOAT_ID), Col.TIME_YARDSTICK_HANDICAP_POST_REDRESS] *= 1.01
    with caplog.at_level(logging.ERROR):
        ProgressiveEMAHandicap.validate_calculations(df.reset_index())
    assert "Found 1 rows with large calculation errors" in caplog.text


def test_unrecognised_value_is_an_error(make_workbook):
    with pytest.raises(SheetError, match="Unrecognised"):
        analyse(make_workbook({(5, BOAT): ("Maybe", "Broken tiller")}))


@pytest.mark.parametrize("tags, expected", [
    ({(5, BOAT): ("Yes", None)}, "Give the reason"),
    ({(1, "5678"): ("Yes", "Broke rule 42.")}, "has no effect"),  # DSQ
])
def test_warnings(make_workbook, caplog, tags, expected):
    with caplog.at_level(logging.WARNING):
        analyse(make_workbook(tags))
    assert expected in " ".join(caplog.text.split())


def test_marked_in_handicap_tables_only(make_workbook, tmp_path):
    path = make_workbook({(5, BOAT): ("Yes", "Broken tiller")})
    assert calc_series(str(path), cross_check=True)
    files = list((tmp_path / "Results").glob("*/Fleet_All*Results*.html"))
    assert files
    for file in files:
        html = file.read_text()
        assert ("HCX: Excluded" in html) == ("Handicap_Results" in file.name)
        assert ("<br>HCX</td>" in html) == ("Handicap_Results" in file.name)

    # Handicaps are shown here but results aren't marked, so no explanation:
    files = list((tmp_path / "Results").glob("*/Performance/*Competitor_Performance_By_Race*"))
    assert files
    assert all("HCX" not in file.read_text() for file in files
               if file.suffix == ".html")
