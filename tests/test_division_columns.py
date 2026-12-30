"""Any number of division columns but only one team column.

Workbooks come from the program's own template, so all data is invented.
"""
import warnings

import pandas as pd
import pytest
from openpyxl import load_workbook

from fair_sail_racing.cli import calc_series, make_template
from fair_sail_racing.racingcontext import RacingContext
from fair_sail_racing.schema import Col
from fair_sail_racing.series import Series

AGE = ["Masters", "Open"] * 4
JUNIOR = ["Junior", None, "Junior", None, None, None, None, None]
LADY = [None, None, "Lady", None, None, "Lady", "Lady", None]
TEAMS = ["Red", "Blue"] * 4


def write(folder, columns):
    """Workbook with extra columns in the Competitors sheet.
    :param columns: list of (heading, values)
    """
    path = folder / "series.xlsx"
    path.unlink(missing_ok=True)
    make_template(output=str(path))
    wb = load_workbook(path)
    ws = wb["Competitors"]
    first = ws.max_column + 1
    for column, (heading, values) in enumerate(columns, start=first):
        ws.cell(1, column).value = heading
        for row, value in enumerate(values, start=2):
            ws.cell(row, column).value = value
    wb.save(path)
    return path


def read(folder, columns):
    return Series(str(write(folder, columns)), RacingContext())


def divisions(series):
    df = series.competitor_data.df_group_counts
    df = df[df[Col.GROUP_META_TYPE].eq(Col.DIVISION)
            & df[Col.DIVISION_TYPE].ne(Col.DIVISION_TYPE_FLEET)]
    return set(zip(df[Col.DIVISION_TYPE], df[Col.DIVISION]))


@pytest.mark.parametrize("order", [(0, 1, 2), (1, 2, 0), (2, 0, 1)])
def test_any_number_in_any_order(tmp_path, order):
    columns = [("Division: Age", AGE), ("Division: Junior Helm", JUNIOR),
               ("Division: Lady Helm", LADY)]
    assert divisions(read(tmp_path, [columns[i] for i in order])) == {
        ("Division: Age", "Masters"),
        ("Division: Age", "Open"),
        ("Division: Junior Helm", "Junior"),
        ("Division: Lady Helm", "Lady"),
    }


@pytest.mark.parametrize("heading, name", [
    ("Division: Junior Helm", "Division: Junior Helm"),
    ("Division Junior Helm", "Division: Junior Helm"),
    ("Div: Junior Helm", "Division: Junior Helm"),
    ("Division", "Division"),
])
def test_single_division_keeps_its_name(tmp_path, heading, name):
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        series = read(tmp_path, [(heading, JUNIOR)])
    assert divisions(series) == {(name, "Junior")}
    text = " ".join(str(w.message) for w in caught)
    assert "ignored are" not in text and "is meant by" not in text


@pytest.mark.parametrize("division, name", [
    ("Division: Age", "Division: Age"),
    (" Division: Age", "Division: Age"),  # only the "#" was removed
    ("Division: Junior Helm", "Division: Junior Helm"),
])
def test_template_examples_work_without_the_hash(tmp_path, division, name):
    path = write(tmp_path, [])
    wb = load_workbook(path)
    headings = {cell.value: cell for cell in wb["Competitors"][1]}
    headings["# Division: Age"].value = division
    headings["# Team Name"].value = " Team Name"
    wb.save(path)
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        series = Series(str(path), RacingContext())
    assert divisions(series) == {(name, "Apprentice"), (name, "Masters")}
    assert set(series.competitor_data.df_teams[Col.TEAM_NAME]) == {"Red", "Blue"}
    assert not any("is meant by" in str(w.message) for w in caught)


def test_duplicate_division_is_named_in_the_error(tmp_path):
    with pytest.raises(Exception, match='column names: "Division: Age"'):
        read(tmp_path, [("Division: Age", AGE), ("Division Age", JUNIOR)])


def test_only_one_team_column(tmp_path):
    with pytest.raises(Exception, match='found "Team Name", "Team 2"'):
        read(tmp_path, [("Team Name", TEAMS), ("Team 2", TEAMS)])


def test_ignored_team_column_is_allowed(tmp_path):
    series = read(tmp_path, [("Team Name", TEAMS), ("# Team 2", TEAMS)])
    assert set(series.competitor_data.df_teams[Col.TEAM_NAME]) == {"Red", "Blue"}


def test_divisions_do_not_change_team_results(tmp_path):
    team = ("Team Name", TEAMS)
    expected = read(tmp_path, [team]).team_series_results
    results = read(tmp_path, [team, ("Division: Lady Helm", LADY),
                              ("Division: Age", AGE)]).team_series_results
    for fleet in ("scratch", "handicap"):
        pd.testing.assert_frame_equal(
            getattr(results, fleet).final.df_series_scores,
            getattr(expected, fleet).final.df_series_scores)
        pd.testing.assert_frame_equal(
            getattr(results, f"df_{fleet}_eos"),
            getattr(expected, f"df_{fleet}_eos"))


def test_all_results_are_written_for_teams_with_divisions(tmp_path):
    path = write(tmp_path, [("Team Name", TEAMS), ("Division: Age", AGE)])
    calc_series(str(path))
    assert len(list((tmp_path / "Results" / "Teams").glob("*.html"))) == 2
