"""A result with no time and no scoring code scores the same as a DNC.

All data comes from the program's own template.
"""
import pytest
from openpyxl import load_workbook

from fair_sail_racing.adapters.excel import (COMPETITORS, EVENT,
                                             HANDICAP_SETTINGS, RACE,
                                             SCRATCH_SETTINGS, TEAM_SETTINGS,
                                             YARDSTICKS)
from fair_sail_racing.adapters.excel.writers.template import \
    WorkbookTemplateWriter
from fair_sail_racing.racingcontext import RacingContext
from fair_sail_racing.schema import Col
from fair_sail_racing.series import Series

BOAT = "1234"
BOAT_ID = "IPJT1234"
POINTS_COLS = [
    Col.POINTS_RACE_SCRATCH_ADJUSTED, Col.POINTS_RACE_HANDICAP_ADJUSTED
]


def points(path, code, race=3, boat=BOAT, adjustment=None):
    """Race points of every boat, after removing times from one race.
    :param code: scoring code to enter instead of the time
    :param boat: boat to change, or None for every boat in the race
    """
    WorkbookTemplateWriter.write_workbook(path, [
        EVENT, SCRATCH_SETTINGS, HANDICAP_SETTINGS, TEAM_SETTINGS, YARDSTICKS,
        COMPETITORS, RACE
    ])
    wb = load_workbook(path)
    ws = wb[f"Race {race}"]
    cols = {cell.value: cell.column for cell in ws[1]}
    n_changed = 0
    for row in range(2, ws.max_row + 1):
        boat_no = ws.cell(row, cols[Col.BOAT_NO.value]).value
        if boat_no is None or (boat and str(boat_no) != boat):
            continue
        for col in (Col.TIME_FINISH_HMS, Col.TIME_ELAPSED_HMS):
            if col.value in cols:
                ws.cell(row, cols[col.value]).value = None
        ws.cell(row, cols[Col.SCORING_CODE.value]).value = code
        ws.cell(row, cols[Col.SCORING_ADJUSTMENT.value]).value = adjustment
        n_changed += 1
    assert n_changed
    wb.save(path)

    results = Series(str(path), RacingContext()).race_results
    keys = [Col.RACE_NO, Col.ID, Col.DIVISION_TYPE, Col.DIVISION]
    return [
        df.set_index(keys)[col].astype(float).sort_index()
        for df, col in zip((results.scratch.df_for_series_scoring,
                            results.handicap.df_for_series_scoring),
                           POINTS_COLS)
    ]


@pytest.mark.parametrize("race, boat", [(1, BOAT), (3, BOAT), (1, None),
                                        (3, None)])
def test_blank_result_scores_like_dnc(tmp_path, race, boat):
    blank = points(tmp_path / "blank.xlsx", None, race, boat)
    dnc = points(tmp_path / "dnc.xlsx", "DNC", race, boat)
    for s_blank, s_dnc in zip(blank, dnc):
        assert s_blank.notna().all()
        assert s_blank.equals(s_dnc)


def test_redress_without_a_time_scores_like_dnc(tmp_path):
    redress = points(tmp_path / "rdg.xlsx", "RDG", adjustment=-1)
    dnc = points(tmp_path / "dnc.xlsx", "DNC")
    for s_redress, s_dnc in zip(redress, dnc):
        assert s_redress.equals(s_dnc)
