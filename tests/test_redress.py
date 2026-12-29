"""Tests for the elapsed time estimated for a boat given redress (RDG).

All data is invented or comes from the program's own template.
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
from fair_sail_racing.pipeline.race.race_placings import RacePlacings
from fair_sail_racing.racingcontext import RacingContext
from fair_sail_racing.schema import Code, Col, Val
from fair_sail_racing.series import Series

BOAT = "1234"
BOAT_ID = "IPJT1234"
TIMES = {"A": 100.0, "B": 110.0, "C": 130.0, "D": 160.0}


def make_race(redress=None, race_no=1, times=TIMES, unregistered=()):
    """Scratch results of one race, scored in order of time.
    :param redress: points adjustment by boat
    :param unregistered: these boats get penalty points
    """
    redress = redress or {}
    s_time = pd.Series(times)
    is_registered = ~s_time.index.isin(unregistered)
    s_points = (s_time[is_registered].rank(method="average")
                .reindex(s_time.index, fill_value=len(s_time) + 1.0))
    return pd.DataFrame({
        Col.RACE_NO:
        race_no,
        Col.ID:
        s_time.index,
        Col.REGISTERED:
        is_registered,
        Col.DIVISION_TYPE:
        Val.DIVISION_TYPE_FLEET,
        Col.DIVISION:
        Val.DIVISION_VALUE_ALL,
        Col.TIME_PLACING_SCRATCH:
        s_time.values,
        Col.POINTS_RACE_SCRATCH:
        s_points.values,
        Col.SCORING_CODE:
        pd.array([
            Code.REDRESS.value if boat in redress else pd.NA
            for boat in s_time.index
        ],
                 dtype="string"),
        Col.SCORING_ADJUSTMENT:
        pd.array([redress.get(boat, pd.NA) for boat in s_time.index],
                 dtype="Float64"),
        # Never below zero, as in ScoreCodeScoring.add_adjustment():
        Col.POINTS_RACE_SCRATCH_ADJUSTED: [
            max(0.0, points + redress.get(boat, 0.0))
            for boat, points in s_points.items()
        ],
    })


def redressed_times(*races):
    """Times by (race number, boat)."""
    df = pd.concat(races, ignore_index=True)
    result = RacePlacings.calc_time_yardstick_handicap_redress(
        df, df[[Col.RACE_NO, Col.ID]].copy())
    assert len(result) == len(df)
    return result.set_index([Col.RACE_NO,
                             Col.ID])[Col.TIME_YARDSTICK_HANDICAP_POST_REDRESS]


@pytest.mark.parametrize(
    "boat, adjustment, expected",
    [
        ("D", -1, 130.0),  # third place's time
        ("D", -2, 110.0),
        ("D", -1.5, 120.0),  # halfway between second and third
        ("D", -0.5, 130.0),  # last, so there is no valid time behind third
        ("C", -1.75, 102.5),
        ("B", -0.5, 107.5),  # 1.5 points, between first and third
        ("D", -3, 100.0),  # the winner's time
        ("D", -3.5, 100.0),  # can't be faster than the winner
        ("D", -9, 100.0),
        ("A", -1, 100.0),  # already first
    ])
def test_time_is_interpolated(boat, adjustment, expected):
    s_times = redressed_times(make_race({boat: adjustment}))
    assert s_times[(1, boat)] == pytest.approx(expected)
    # The other boats are unchanged:
    for other in TIMES.keys() - {boat}:
        assert s_times[(1, other)] == TIMES[other]


def test_only_compared_with_boats_in_the_same_race():
    slow = {boat: 10 * time for boat, time in TIMES.items()}
    s_times = redressed_times(make_race({"D": -2}, race_no=1),
                              make_race({"C": -1}, race_no=2, times=slow),
                              make_race(race_no=3, times=slow))
    assert s_times[(1, "D")] == pytest.approx(110.0)
    assert s_times[(2, "C")] == pytest.approx(1100.0)
    assert s_times[(3, "D")] == 1600.0


def test_unregistered_boats_have_no_time_and_are_not_compared_with():
    """E is slow, so it would change the estimate for D if it were used."""
    times = {**TIMES, "E": 900.0}
    s_times = redressed_times(
        make_race({"D": -0.5}, times=times, unregistered=["E"]))
    assert pd.isna(s_times[(1, "E")])
    assert s_times[(1, "D")] == pytest.approx(130.0)


def test_two_boats_with_redress():
    """Their original times aren't valid, so neither is used for the other."""
    s_times = redressed_times(
        make_race({
            "C": -1,
            "D": -1
        }, times={
            **TIMES, "E": 170.0
        }))
    assert s_times[(1, "C")] == pytest.approx(110.0)
    # 3 points, between second (110) and fifth (170):
    assert s_times[(1, "D")] == pytest.approx(130.0)


def test_original_time_does_not_affect_the_estimate():
    """C is third either way."""
    results = [
        redressed_times(make_race({"C": -1.5}, times={
            **TIMES, "C": time
        })) for time in (120.0, 150.0)
    ]
    assert results[0][(1, "C")] == results[1][(1, "C")] == pytest.approx(105.0)


def test_never_slower_than_the_original_time():
    """The next boat is a long way behind."""
    s_times = redressed_times(
        make_race({"C": -0.5}, times={
            **TIMES, "D": 900.0
        }))
    assert s_times[(1, "C")] == 130.0


def test_tied_boats():
    """B and C tie for second, with 2.5 points each."""
    s_times = redressed_times(
        make_race({"D": -1.5}, times={
            **TIMES, "C": 110.0
        }))
    assert s_times[(1, "D")] == pytest.approx(110.0)


def test_no_other_finishers(caplog):
    s_times = redressed_times(make_race({"A": -1}, times={"A": 100.0}))
    assert s_times[(1, "A")] == 100.0
    assert "no other times to compare with" in caplog.text


def test_boat_without_a_time():
    s_times = redressed_times(make_race({"C": -1}, times={**TIMES, "D": None}))
    assert s_times[(1, "C")] == pytest.approx(110.0)
    assert pd.isna(s_times[(1, "D")])


@pytest.fixture
def race_5(tmp_path, monkeypatch):
    """Returns a function that scores the template with redress in Race 5."""
    monkeypatch.chdir(tmp_path)

    def _score(adjustment=None):
        path = tmp_path / "series.xlsx"
        WorkbookTemplateWriter.write_workbook(path, [
            EVENT, SCRATCH_SETTINGS, HANDICAP_SETTINGS, TEAM_SETTINGS,
            YARDSTICKS, COMPETITORS, RACE
        ])
        if adjustment is not None:
            wb = load_workbook(path)
            ws = wb["Race 5"]
            headings = {str(c.value): c.column for c in ws[1]}
            rows = [
                r for r in range(2, ws.max_row + 1)
                if ws.cell(r, headings[Col.BOAT_NO]).value == BOAT
            ]
            assert len(rows) == 1
            ws.cell(rows[0],
                    headings[Col.SCORING_CODE]).value = Code.REDRESS.value
            ws.cell(rows[0],
                    headings[Col.SCORING_ADJUSTMENT]).value = adjustment
            wb.save(path)
        series = Series(race_series_workbook=str(path),
                        run_context=RacingContext())
        df = series.race_results.handicap.df_for_analysis
        return df[df[Col.RACE_NO].eq(5)].set_index(Col.ID)

    return _score


def test_redress_improves_the_handicap_result(race_5):
    """The boat was third on scratch and gets the winner's time."""
    df_before = race_5()
    df_after = race_5(-2)
    time_col = Col.TIME_YARDSTICK_HANDICAP_POST_REDRESS
    assert df_after.loc[BOAT_ID,
                        time_col] == pytest.approx(df_before[time_col].min())
    for col in (Col.PERFORMANCE_RACE_SCRATCH, Col.HANDICAP_POST_RACE):
        assert df_after.loc[BOAT_ID, col] > df_before.loc[BOAT_ID, col]
    s_place_before = df_before[Col.TIME_PLACING_HANDICAP].rank()
    s_place_after = df_after[Col.TIME_PLACING_HANDICAP].rank()
    assert s_place_after[BOAT_ID] < s_place_before[BOAT_ID]
    pd.testing.assert_series_equal(df_after[time_col].drop(BOAT_ID),
                                   df_before[time_col].drop(BOAT_ID))
