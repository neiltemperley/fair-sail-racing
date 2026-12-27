"""Tests for the debugging files written to exports/debug.

Workbooks come from the program's own template, so all data is invented.
"""
import pytest
from openpyxl import load_workbook

from fair_sail_racing.cli import calc_series, make_template

CROSS_CHECK = "series-Handicap_Cross_Check.xlsx"


@pytest.fixture
def workbook(tmp_path, monkeypatch):
    """A series with teams, so that every kind of table is written."""
    monkeypatch.chdir(tmp_path)  # outputs are written here
    path = tmp_path / "series.xlsx"
    make_template(output=str(path))
    wb = load_workbook(path)
    cells = [c for c in wb["Competitors"][1] if c.value == "# Team Name"]
    assert len(cells) == 1
    cells[0].value = "Team Name"
    wb.save(path)
    return path


def names(folder, pattern):
    return {path.stem for path in folder.glob(pattern)}


def test_no_debugging_files_by_default(workbook, tmp_path):
    calc_series(str(workbook))
    exports = tmp_path / "exports"
    assert names(exports, "*.html")
    assert not (exports / "debug").exists()
    assert names(exports, "*.xlsx") == {"series-Internals_Check"}
    assert names(tmp_path, "*.xlsx") == {"series"}


def test_debug_tables_copies_every_html_table(workbook, tmp_path):
    calc_series(str(workbook), debug_tables=True)
    exports = tmp_path / "exports"
    tables = names(exports, "*.html")
    assert any("Team" in name for name in tables)
    assert names(exports / "debug", "*") == tables
    for path in (exports / "debug").iterdir():
        assert load_workbook(path).active.max_row > 1


def test_cross_check_details_are_a_debugging_file(workbook, tmp_path):
    calc_series(str(workbook), cross_check=True)
    debug = tmp_path / "exports" / "debug"
    assert [path.name for path in debug.iterdir()] == [CROSS_CHECK]
    assert names(tmp_path, "*.xlsx") == {"series"}
