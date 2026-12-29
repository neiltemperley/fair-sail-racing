"""Teams and divisions in the Competitor Info printout.

Workbooks come from the program's own template, so all data is invented.
"""
import pytest
from openpyxl import load_workbook

from fair_sail_racing.adapters.excel import COMPETITORS
from fair_sail_racing.adapters.presentation.specs.html_tables import (
    HTML_TABLES, Tbl)
from fair_sail_racing.adapters.presentation.views.series_view import SeriesView
from fair_sail_racing.cli import make_template
from fair_sail_racing.racingcontext import RacingContext
from fair_sail_racing.series import Series


def competitor_info(tmp_path, changes=None):
    """Styler for the printout, after changing the Competitors sheet.
    :param changes: function(ws, cols) that edits the sheet, where cols maps
    column names to numbers
    """
    path = tmp_path / "series.xlsx"
    make_template(output=str(path))
    wb = load_workbook(path)
    ws = wb[COMPETITORS.name]
    if changes:
        changes(ws, {cell.value: cell.column for cell in ws[1]})
    wb.save(path)
    series = Series(str(path), RacingContext())
    spec = HTML_TABLES[Tbl.COMPETITOR_INFO]
    view = SeriesView(series, None, None, table_spec=spec)
    return view.competitor_info_event(series, table_spec=spec)


@pytest.fixture(scope="module")
def styler(tmp_path_factory):

    def changes(ws, cols):
        for name in ("# Team Name", "# Division: Age"):
            ws.cell(1, cols[name]).value = name.removeprefix("# ")
        new = ws.max_column + 1
        ws.cell(1, new).value = "Division: Junior Helm"
        ws.cell(3, new).value = "Junior"
        # Only an unregistered boat has an entry:
        ws.cell(1, new + 1).value = "Division: Unused"
        ws.cell(4, new + 1).value = "Unused"
        ws.cell(4, cols["Registered"]).value = "No"

    return competitor_info(tmp_path_factory.mktemp("info"), changes)


def test_shows_team_and_each_division(styler):
    df = styler.df
    assert [col for col in df.columns if col[0] != "Competitor"] == [
        ("Team", "Team Name"),
        ("Division", "Age"),
        ("Division", "Junior Helm"),
    ]
    assert set(df["Team", "Team Name"].dropna()) >= {"Red", "Blue"}
    assert set(df["Division", "Age"].dropna()) >= {"Masters", "Apprentice"}


def test_blank_entries_are_empty_cells(styler):
    assert styler.df["Division", "Junior Helm"].isna().sum() == 6
    html = styler.competitor_info_event().to_html()
    assert "Junior" in html
    assert "nan" not in html and "NA&gt;" not in html and "<NA>" not in html


def test_no_extra_columns_without_teams_or_divisions(tmp_path):
    df = competitor_info(tmp_path).df
    assert {col[0] for col in df.columns} == {"Competitor"}
