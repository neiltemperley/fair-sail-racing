"""Only registered boats need their own numbers.

The Competitors sheet is also a database of past competitors, so the same
number can be in several entries.

All data comes from the program's own template.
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
from fair_sail_racing.racingcontext import RacingContext
from fair_sail_racing.schema import Col
from fair_sail_racing.series import Series

BOAT_ID = "WWBSUK2000"
NUMBER = "UK 2000"


def entry(id_, alias=NUMBER, display_no=NUMBER, registered="No"):
    return {
        Col.CLASS: "Tasar",
        Col.ID: id_,
        Col.ALIASES: alias,
        Col.DISPLAY_NO: display_no,
        Col.BOAT_NAME: "Millennium Bug",
        Col.HANDICAP_PRE_SERIES: 0.9,
        Col.HANDICAP_CONFIDENCE_PRE_SERIES: "High",
        Col.REGISTERED: registered,
    }


def read(path, entries=(), first=False, changes=None):
    """Read the template series with extra entries in the Competitors sheet.
    :param first: True to put the extra entries above the others
    :param changes: new values for BOAT_ID
    """
    WorkbookTemplateWriter.write_workbook(path, [
        EVENT, SCRATCH_SETTINGS, HANDICAP_SETTINGS, TEAM_SETTINGS, YARDSTICKS,
        COMPETITORS, RACE
    ])
    wb = load_workbook(path)
    ws = wb[COMPETITORS.name]
    cols = {str(cell.value): cell.column for cell in ws[1]}
    boat_row = next(row for row in range(2, ws.max_row + 1)
                    if ws.cell(row, cols[Col.ID.value]).value == BOAT_ID)
    for col, value in (changes or {}).items():
        ws.cell(boat_row, cols[col.value]).value = value
    for values in entries:
        if first:
            ws.insert_rows(2)
        row = 2 if first else ws.max_row + 1
        for col, value in values.items():
            ws.cell(row, cols[col.value]).value = value
    wb.save(path)
    return Series(str(path), RacingContext())


def handicaps(series):
    cols = [Col.ID, Col.RACE_NO, Col.HANDICAP_POST_RACE]
    df = series.race_results.handicap.df_for_analysis[cols]
    return df.sort_values(cols[:2]).reset_index(drop=True)


@pytest.mark.parametrize("first", [True, False])
def test_registered_boat_keeps_its_results(tmp_path, first):
    """Whichever entry comes first in the sheet."""
    expected = handicaps(read(tmp_path / "expected.xlsx"))
    assert BOAT_ID in set(expected[Col.ID])
    shared = read(tmp_path / "shared.xlsx",
                  [entry("PAST1"), entry("PAST2")], first=first)
    pd.testing.assert_frame_equal(handicaps(shared), expected)


@pytest.mark.parametrize("extra, issue", [
    (entry("OTHER1", display_no="99", registered="Yes"),
     f'Duplicate "{Col.ALIASES}"'),
    (entry("OTHER1", alias="99", registered="Yes"),
     f'duplicate "{Col.DISPLAY_NO}"'),
])
def test_registered_boats_cannot_share(tmp_path, extra, issue):
    with pytest.raises(Exception) as error:
        read(tmp_path / "series.xlsx", [extra])
    assert issue in " ".join(str(error.value).split())


def test_blank_display_number_is_reported(tmp_path):
    with pytest.raises(Exception) as error:
        read(tmp_path / "series.xlsx", changes={Col.DISPLAY_NO: None})
    assert f'Missing "{Col.DISPLAY_NO}"' in " ".join(str(error.value).split())
