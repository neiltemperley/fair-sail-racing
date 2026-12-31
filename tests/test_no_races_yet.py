"""Race sheets without results, e.g. to print a sign on sheet before a series.

Workbooks come from the program's own template, so all data is invented.
"""
import logging

import pytest
from openpyxl import load_workbook

from fair_sail_racing.cli import calc_series, make_template
from fair_sail_racing.racingcontext import RacingContext
from fair_sail_racing.schema import Col
from fair_sail_racing.series import Series
from fair_sail_racing.utils import SheetError, WorkBookWarning

RESULT_COLS = [
    Col.BOAT_NO, Col.TIME_FINISH_HMS, Col.TIME_ELAPSED_HMS, Col.SCORING_CODE,
    Col.SCORING_ADJUSTMENT
]


def clear(ws, columns=None):
    """Empty some columns of a sheet, or everything below the headings."""
    for cells in ws.iter_cols():
        if columns is None or cells[0].value in [c.value for c in columns]:
            for cell in cells[1:]:
                cell.value = None


def write(folder, edit):
    """Template workbook after edit(wb)."""
    path = folder / "series.xlsx"
    make_template(output=str(path))
    wb = load_workbook(path)
    edit(wb)
    wb.save(path)
    return path


def race_sheets(wb):
    return [ws for ws in wb if ws.title.startswith("Race ")]


def clear_all(columns):

    def edit(wb):
        for ws in race_sheets(wb):
            clear(ws, columns)

    return edit


def use_teams(wb):
    clear_all(RESULT_COLS)(wb)
    for cell in wb["Competitors"][1]:
        if cell.value == "# Team Name":
            cell.value = "Team Name"


def results(path):
    return sorted(p.name for p in (path.parent / "Results").rglob("*.*"))


@pytest.mark.parametrize(
    "edit", [clear_all(RESULT_COLS), clear_all(None), use_teams],
    ids=["start time only", "headings only", "teams"])
def test_only_admin_sheets_before_any_race(tmp_path, edit):
    path = write(tmp_path, edit)
    before = path.read_bytes()
    calc_series(str(path), write_back=True)
    assert results(path) == [
        "series-Competitor_Info.html", "series-Sign_On_Off.html"
    ]
    for file in (path.parent / "Results").rglob("*.html"):
        assert "1234" in file.read_text(encoding="utf-8")
    assert path.read_bytes() == before  # nothing to write back


def test_no_race_sheets_warns_and_writes_admin_sheets(tmp_path):

    def delete_races(wb):
        for ws in race_sheets(wb):
            wb.remove(ws)

    path = write(tmp_path, delete_races)
    with pytest.warns(WorkBookWarning, match="Missing race sheet"):
        calc_series(str(path))
    assert results(path) == [
        "series-Competitor_Info.html", "series-Sign_On_Off.html"
    ]


def test_race_without_results_is_the_same_as_no_sheet(tmp_path, caplog):
    scores = []
    for name, edit in (("empty", lambda wb: clear(wb["Race 2"], RESULT_COLS)),
                       ("deleted", lambda wb: wb.remove(wb["Race 2"]))):
        folder = tmp_path / name
        folder.mkdir()
        with caplog.at_level(logging.WARNING):
            caplog.clear()
            series = Series(str(write(folder, edit)), RacingContext())
        assert ('No results in "Race 2"' in caplog.text) == (name == "empty")
        df = series.race_results.handicap.df_for_series_scoring
        keys = [Col.RACE_NO, Col.ID, Col.DIVISION_TYPE, Col.DIVISION]
        scores.append(
            df.set_index(keys)[Col.POINTS_RACE_HANDICAP_ADJUSTED].sort_index())
    assert not scores[0].empty
    assert scores[0].equals(scores[1])


def test_times_without_boat_numbers_are_still_an_error(tmp_path):
    path = write(tmp_path, clear_all([Col.BOAT_NO]))
    with pytest.raises(SheetError, match="Boat Number"):
        Series(str(path), RacingContext())
