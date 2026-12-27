"""Tests for where the output files are written.

Workbooks come from the program's own template, so all data is invented.
"""
import logging

import pytest
from openpyxl import load_workbook

from fair_sail_racing.cli import calc_series, make_template
from fair_sail_racing.results_folder import Folder, ResultsFolder

TOP = "."


@pytest.fixture
def workbook(tmp_path, monkeypatch):
    """A series with teams and divisions, so that every table is written."""
    (tmp_path / "elsewhere").mkdir()
    monkeypatch.chdir(tmp_path / "elsewhere")  # not the workbook's folder
    path = tmp_path / "series.xlsx"
    make_template(output=str(path))
    wb = load_workbook(path)
    ws = wb["Competitors"]
    cells = [c for c in ws[1] if c.value == "# Team Name"]
    assert len(cells) == 1
    cells[0].value = "Team Name"
    column = ws.max_column + 1
    ws.cell(1, column, "Division: Age")
    for row in range(2, ws.max_row + 1):
        ws.cell(row, column, "Masters" if row % 2 else "Open")
    wb.save(path)
    return path


def files(workbook):
    """Map each subfolder of the results to its filenames."""
    top = workbook.parent / "Results"
    found = {}
    for path in top.rglob("*"):
        if path.is_file():
            folder = str(path.parent.relative_to(top))
            found.setdefault(folder, set()).add(path.name)
    return found


def test_files_are_sorted_into_folders(workbook, tmp_path):
    calc_series(str(workbook))
    found = files(workbook)
    assert set(found) == {
        TOP, "Divisions", "Teams", "Performance", "Race_Admin", "Data"
    }
    # The whole fleet is an easy find:
    assert all(name.startswith("Fleet_All-") for name in found[TOP])
    assert all("_Results-" in name for name in found[TOP])
    # Each division has the same tables:
    for division in ("Age_Masters", "Age_Open"):
        tables = {
            name.replace(division, "Fleet_All")
            for name in found["Divisions"] if name.startswith(division)
        }
        assert tables == found[TOP]
    assert not any("Fleet_All" in name for name in found["Divisions"])
    assert all("Team_" in name for name in found["Teams"])
    assert found["Race_Admin"] == {
        "series-Sign_On_Off.html", "series-Competitor_Info.html"
    }
    assert found["Data"] == {
        "series-SailWave_Input.csv", "series-Internals_Check.xlsx"
    }
    # Names are safe to use on a website and identify the series:
    names = set().union(*found.values())
    assert all("series" in name and " " not in name for name in names)
    # Nothing is written to the current folder:
    assert not list((tmp_path / "elsewhere").glob("*.*"))
    assert not (tmp_path / "elsewhere" / "Results").exists()


def test_one_line_says_how_many_files_were_written(workbook, caplog):
    with caplog.at_level(logging.INFO, logger="fair_sail_racing"):
        calc_series(str(workbook))
    messages = [
        r.getMessage() for r in caplog.records if "written to" in r.getMessage()
    ]
    n_files = sum(len(names) for names in files(workbook).values())
    top = workbook.parent / "Results"
    assert messages == [f'✅ {n_files} files written to "{top}".']


def test_debug_tables_copies_every_html_table(workbook):
    calc_series(str(workbook), debug_tables=True)
    found = files(workbook)
    copies = found.pop("Debug")
    tables = {
        name.replace(".html", ".xlsx")
        for name in set().union(*found.values()) if name.endswith(".html")
    }
    assert copies == tables


def test_cross_check_details_are_a_debugging_file(workbook):
    calc_series(str(workbook), cross_check=True)
    assert files(workbook)["Debug"] == {"series-Handicap_Cross_Check.xlsx"}


def test_outdated_files_are_mentioned_but_kept(workbook, caplog):
    folder = workbook.parent / "Results" / "Teams"
    folder.mkdir(parents=True)
    old = folder / "series-Old_Table.html"
    old.write_text("old")
    notes = folder / "notes.txt"  # not one of ours
    notes.write_text("keep")
    with caplog.at_level(logging.WARNING):
        calc_series(str(workbook))
    messages = [
        r.getMessage() for r in caplog.records
        if "earlier run" in r.getMessage()
    ]
    assert len(messages) == 1
    assert str(old) in messages[0]
    assert messages[0].count("\n") == 1  # only that file
    assert old.read_text() == "old"


def test_workbooks_can_share_a_folder(tmp_path):
    """Only a workbook's own old files are reported as outdated."""
    stems = ["Spring", "Spring-Juniors", "Club-Spring"]
    for stem in stems:
        (tmp_path / f"{stem}.xlsx").touch()
        results = ResultsFolder(tmp_path / f"{stem}.xlsx")
        results.file(f"Fleet_All-{stem}-Scratch_Results.html").touch()
        results.file(f"{stem}-Sign_On_Off.html", Folder.RACE_ADMIN).touch()
        assert results.outdated_files() == []  # just written
    (tmp_path / "Results" / "my notes.html").touch()  # not one of ours
    for stem in stems:
        results = ResultsFolder(tmp_path / f"{stem}.xlsx")
        assert {path.name
                for path in results.outdated_files()} == {
                    f"Fleet_All-{stem}-Scratch_Results.html",
                    f"{stem}-Sign_On_Off.html",
                }
