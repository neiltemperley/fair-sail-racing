"""Printouts for race admin list boats in order of "Display Number".

Workbooks come from the program's own template, so all data is invented.
"""
import re

from openpyxl import load_workbook

from fair_sail_racing.adapters.excel import COMPETITORS
from fair_sail_racing.adapters.presentation.views.series_view import \
    display_number_key
from fair_sail_racing.cli import calc_series, make_template


def test_digits_sort_as_numbers():
    expected = [
        "3", "98", "1234", "1234/2", "1234/10", "2872", "2872a", "AUS 98",
        "aus 1885", "AUS1886", "USA 5", None
    ]
    assert sorted(reversed(expected), key=display_number_key) == expected


def test_both_sheets_are_in_order(tmp_path):
    path = tmp_path / "series.xlsx"
    make_template(output=str(path))
    wb = load_workbook(path)
    ws = wb[COMPETITORS.name]
    cols = {cell.value: cell.column for cell in ws[1]}
    names = {}
    numbers = ["2995", "AUS 1885", "3", "AUS 98", "1234", "20", "2996", "100"]
    for row, number in enumerate(numbers, start=2):
        assert ws.cell(row, cols["Registered"]).value == "Yes"
        ws.cell(row, cols["Display Number"]).value = number
        names[number] = ws.cell(row, cols["Boat Name"]).value
    assert ws.cell(len(numbers) + 2, cols["Competitor ID"]).value is None
    wb.save(path)
    calc_series(str(path))

    expected = [
        "3", "20", "100", "1234", "2995", "2996", "AUS 98", "AUS 1885"
    ]
    for name in ("Sign_On_Off", "Competitor_Info"):
        file = tmp_path / "Results" / "Race_Admin" / f"series-{name}.html"
        html = file.read_text(encoding="utf-8")
        body = html[html.index("<tbody"):html.index("</tbody>")]
        rows = [[
            re.sub("<.*?>", "", cell).strip()
            for cell in re.findall(r"<td.*?</td>", row, re.S)
        ] for row in re.findall(r"<tr>(.*?)</tr>", body, re.S)]
        assert [row[0] for row in rows] == expected
        # The rest of the row moves with its number:
        assert [row[1] for row in rows] == [names[n] for n in expected]
