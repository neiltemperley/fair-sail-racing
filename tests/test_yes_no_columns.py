"""Tests for matching in the Yes/No columns.

Workbooks come from the program's own template, so all data is invented.
"""
import logging

import numpy as np
import pandas as pd
import pytest
from openpyxl import load_workbook

from fair_sail_racing.adapters.excel import (COMPETITORS, EVENT,
                                             HANDICAP_SETTINGS, RACE,
                                             SCRATCH_SETTINGS, TEAM_SETTINGS,
                                             YARDSTICKS)
from fair_sail_racing.adapters.excel.normalisation import Normalisation
from fair_sail_racing.adapters.excel.validation.rules import (
    handicap_exclude_rule, yes_no_rule)
from fair_sail_racing.adapters.excel.writers.template import \
    WorkbookTemplateWriter
from fair_sail_racing.racingcontext import RacingContext
from fair_sail_racing.schema import Col
from fair_sail_racing.series import Series
from fair_sail_racing.utils import SheetError

YES = ["Yes", "yes", " YES ", "Y", "y", True, np.bool_(True)]
NO = ["No", "no", " NO ", "N", "n", False, np.bool_(False)]
BAD = ["Yep", "Nope", "Yes - gear", "Not sure", "Maybe", "x", 1, 0, 1.0, "1"]
RULES = [
    yes_no_rule(Col.IGNORE, [Col.IGNORE]),
    yes_no_rule(Col.REGISTERED, [Col.REGISTERED]),
    handicap_exclude_rule(),
]
BOAT = "2872"
BOAT_ID = "HNTH2872"


@pytest.mark.parametrize("value, expected",
                         [(v, True) for v in YES] + [(v, False) for v in NO])
def test_accepted_values(value, expected):
    assert Normalisation.is_yes_no(value)
    assert Normalisation.yes_no_value(value) is expected


@pytest.mark.parametrize("rule", RULES, ids=lambda rule: rule.id)
def test_rules_report_only_unrecognised(rule):
    col = rule.report_cols[-1]
    values = YES + NO + [None, pd.NA, np.nan] + BAD
    df = pd.DataFrame({col: pd.Series(values, dtype=object)})
    n_good = len(values) - len(BAD)
    assert rule.error_mask(df).tolist() == [False] * n_good + [True] * len(BAD)


@pytest.fixture
def read_with(tmp_path, monkeypatch):
    """Returns a function that reads a series with one Yes/No cell changed."""
    monkeypatch.chdir(tmp_path)

    def _read(sheet, col, value, heading=None, **others):
        path = tmp_path / "series.xlsx"
        WorkbookTemplateWriter.write_workbook(path, [
            EVENT, SCRATCH_SETTINGS, HANDICAP_SETTINGS, TEAM_SETTINGS,
            YARDSTICKS, COMPETITORS, RACE])
        wb = load_workbook(path)
        ws = wb[sheet]
        headings = {str(c.value).lstrip("# "): c.column for c in ws[1]}
        ws.cell(1, headings[col]).value = heading or col
        key = Col.BOAT_NO if sheet.startswith("Race") else Col.ID
        boat = BOAT if key == Col.BOAT_NO else BOAT_ID
        rows = [r for r in range(2, ws.max_row + 1)
                if ws.cell(r, headings[key]).value == boat]
        assert len(rows) == 1
        ws.cell(rows[0], headings[col]).value = value
        for other, other_value in others.items():
            ws.cell(rows[0], headings[Col[other]]).value = other_value
        wb.save(path)
        return Series(race_series_workbook=str(path),
                      run_context=RacingContext())

    return _read


def test_ignore_yes_removes_result(read_with):
    df = read_with("Race 5", Col.IGNORE, "y").races_raw.df_races
    row = df[df[Col.RACE_NO].eq(5) & df[Col.ID].eq(BOAT_ID)]
    assert row.empty or row[Col.ADDED_AUTOMATICALLY].all()


@pytest.mark.parametrize("value", ["No", None])
def test_ignore_no_or_empty_keeps_result(read_with, value):
    df = read_with("Race 5", Col.IGNORE, value).races_raw.df_races
    row = df[df[Col.RACE_NO].eq(5) & df[Col.ID].eq(BOAT_ID)]
    assert len(row) == 1 and not row[Col.ADDED_AUTOMATICALLY].any()


def test_ignore_unrecognised_is_an_error(read_with):
    """Only the Ignore value is reported, not other bad data in that row."""
    with pytest.raises(SheetError, match='Unrecognised "Ignore"') as exc:
        read_with("Race 5", Col.IGNORE, "x", SCORING_CODE="rubbish")
    assert str(exc.value).count("Error") == 1


def test_registered_accepts_y(read_with):
    df = read_with("Competitors", Col.REGISTERED, " y ").competitors.df_validated
    assert df.loc[df[Col.ID].eq(BOAT_ID), Col.REGISTERED].item()


@pytest.mark.parametrize("value, message", [
    ("Maybe", 'Unrecognised "Registered"'),
    (None, '"Registered" value missing'),
])
def test_registered_errors(read_with, value, message):
    with pytest.raises(SheetError, match=message):
        read_with("Competitors", Col.REGISTERED, value)


@pytest.mark.parametrize("sheet, col", [
    ("Race 5", Col.IGNORE),
    ("Race 5", Col.HANDICAP_EXCLUDE),
    ("Competitors", Col.REGISTERED),
])
def test_bad_input_never_reaches_normalisation(read_with, caplog, sheet, col):
    with caplog.at_level(logging.ERROR), pytest.raises(SheetError):
        read_with(sheet, col, "Maybe")
    assert not [r for r in caplog.records if r.module == "normalisation"]


@pytest.mark.parametrize("col", [Col.IGNORE, Col.HANDICAP_EXCLUDE])
@pytest.mark.parametrize("value, is_warned", [("Yes", True), ("No", False)])
def test_yes_in_switched_off_column_is_warned(read_with, caplog, col, value,
                                              is_warned):
    with caplog.at_level(logging.WARNING):
        read_with("Race 5", col, value, heading=f"# {col}")
    assert (f'has no effect in column "# {col}"' in caplog.text) == is_warned


def test_template_columns_are_switched_on(tmp_path):
    path = tmp_path / "series.xlsx"
    WorkbookTemplateWriter.write_workbook(path, [RACE])
    headings = [c.value for c in load_workbook(path)["Race 1"][1]]
    assert Col.IGNORE in headings and Col.HANDICAP_EXCLUDE in headings


def test_raw_errors_are_reported_together(read_with):
    with pytest.raises(SheetError) as exc:
        read_with("Race 5", Col.HANDICAP_EXCLUDE, "Maybe",
                  SCORING_CODE="rubbish")
    message = " ".join(str(exc.value).split())
    assert 'Unrecognised "Handicap Exclude"' in message
    assert message.count("Error") == 2
