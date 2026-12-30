"""Teams with more members than "Team Size".

Workbooks come from the program's own template, so all data is invented.
"""
import re
import warnings

import pytest
from openpyxl import load_workbook

from fair_sail_racing.cli import calc_series, make_template
from fair_sail_racing.racingcontext import RacingContext
from fair_sail_racing.schema import Col
from fair_sail_racing.series import Series

TEAMS = ["Red", "Blue", "Red", "Red", "Blue", "Red", None, None]


def write(folder, team_size, unregistered=()):
    """Workbook with 4 boats in Red and 2 in Blue.
    :param unregistered: Excel rows of unregistered boats
    """
    path = folder / "series.xlsx"
    make_template(output=str(path))
    wb = load_workbook(path)
    ws = wb["Competitors"]
    cols = {cell.value: cell.column for cell in ws[1]}
    ws.cell(1, cols["# Team Name"]).value = "Team Name"
    for row, team in enumerate(TEAMS, start=2):
        ws.cell(row, cols["# Team Name"]).value = team
    for row in unregistered:
        ws.cell(row, cols["Registered"]).value = "No"
    ws = wb["Team Settings"]
    cols = {cell.value: cell.column for cell in ws[1]}
    ws.cell(2, cols["Team Size"]).value = team_size
    wb.save(path)
    return path


def table(path, name):
    """Cells of a team results table as {team: [list of values]}."""
    found = list(path.parent.rglob(f"*{name}*.html"))
    assert len(found) == 1
    html = found[0].read_text(encoding="utf-8")
    html = html[html.index("<tbody"):html.index("</tbody>")]
    rows = {}
    for row in re.findall(r"<tr>(.*?)</tr>", html, re.S):
        cells = [
            re.sub("<.*?>", "", cell).strip()
            for cell in re.findall(r"<td.*?</td>", row, re.S)
        ]
        rows[cells[1]] = cells
    return rows, found[0].read_text(encoding="utf-8")


def members(text):
    return text.strip("[]").split(",")


def as_number(text):
    return float(text.strip("()"))


@pytest.mark.filterwarnings("ignore")
@pytest.mark.parametrize("name", ["Team_End_Of_Series", "Team_Placing"])
def test_best_scores_count_and_the_rest_are_in_brackets(tmp_path, name):
    path = write(tmp_path, team_size=3)
    calc_series(str(path))
    rows, html = table(path, name)
    assert len(members(rows["Red"][2])) == 4  # everyone is listed
    lists = [c for c in rows["Red"][7:] if c.startswith("[")]
    assert lists
    for scores in map(members, lists):
        assert len(scores) == 4
        dropped = [s for s in scores if s.startswith("(")]
        assert len(dropped) == 1
        assert as_number(dropped[0]) == max(map(as_number, scores))
    # Blue has 2 boats and a missing member:
    blue = members(next(c for c in rows["Blue"][7:] if c.startswith("[")))
    assert len(blue) == 3 and not any("(" in score for score in blue)
    assert "Only the best 3 scores" in html


def test_end_of_series_total_is_the_best_scores(tmp_path):
    with pytest.warns(match='"Red" has 4'):
        series = Series(str(write(tmp_path, team_size=3)), RacingContext())
    df = series.team_series_results.df_scratch_eos.set_index(Col.TEAM_NAME)
    boats = series.division_series_results.scratch.final.df_series_scores
    boats = boats[boats[Col.DIVISION_TYPE].eq(Col.DIVISION_TYPE_FLEET)]
    points = boats.set_index(Col.ID)[Col.POINTS_SERIES_SCRATCH_NET]
    teams = series.competitor_data.df_teams.set_index(Col.TEAM_NAME)
    expected = points[teams.at["Red", Col.IDS_TEAM]].nsmallest(3).sum()
    assert df.at["Red", Col.POINTS_SERIES_TEAM_EOS_SCRATCH_NET] == expected


@pytest.mark.filterwarnings("ignore")
def test_race_scores_match_the_order_of_the_boats(tmp_path):
    path = write(tmp_path, team_size=4)
    series = Series(str(path), RacingContext())
    df = series.race_results.scratch.df_for_series_scoring
    df = df[df[Col.DIVISION_TYPE].eq(Col.DIVISION_TYPE_FLEET)
            & df[Col.RACE_NO].eq(1)]
    points = df.set_index(Col.ID)[Col.POINTS_RACE_SCRATCH_ADJUSTED]
    calc_series(str(path))
    rows, _ = table(path, "Team_Placing")
    teams = series.competitor_data.df_teams.set_index(Col.TEAM_NAME)
    for team in ("Red", "Blue"):
        ids = teams.at[team, Col.IDS_TEAM]
        shown = members(next(c for c in rows[team][7:] if c.startswith("[")))
        assert [float(s) for s in shown[:len(ids)]] == list(points[ids])


def test_no_warning_or_brackets_for_normal_teams(tmp_path):
    path = write(tmp_path, team_size=4)
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        calc_series(str(path))
    assert not any("more members" in str(w.message) for w in caught)
    rows, _ = table(path, "Team_End_Of_Series")
    for cells in rows.values():
        assert not any("(" in cell for cell in cells)


@pytest.mark.filterwarnings("ignore")
def test_unregistered_boats_are_not_team_members(tmp_path):
    path = write(tmp_path, team_size=3, unregistered=[2])
    calc_series(str(path))
    rows, _ = table(path, "Team_End_Of_Series")
    assert len(members(rows["Red"][2])) == 3
