"""A division column without any entries is ignored.

Workbooks come from the program's own template, so all data is invented.
"""
from openpyxl import load_workbook

from fair_sail_racing.cli import calc_series, make_template


def results(folder, blank_column):
    """Names of the results files."""
    folder.mkdir()
    path = folder / "series.xlsx"
    make_template(output=str(path))
    wb = load_workbook(path)
    ws = wb["Competitors"]
    column = ws.max_column + 1
    ws.cell(1, column).value = "Division: Age"
    for row in range(2, ws.max_row + 1):
        ws.cell(row, column).value = "Masters" if row % 2 else "Open"
    if blank_column:
        ws.cell(1, column + 1).value = "Division: Lady Helm"
    wb.save(path)
    calc_series(str(path))
    top = folder / "Results"
    return {str(p.relative_to(top)) for p in top.rglob("*") if p.is_file()}


def test_blank_division_column_is_ignored(tmp_path):
    expected = results(tmp_path / "without", blank_column=False)
    assert any("Age_Masters" in name for name in expected)
    assert results(tmp_path / "with", blank_column=True) == expected
