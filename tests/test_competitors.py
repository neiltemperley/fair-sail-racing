"""Tests for the Competitors sheet.

Workbooks come from the program's own template, so all data is invented.
"""
import pandas as pd
from openpyxl import load_workbook

from fair_sail_racing.adapters.excel import (COMPETITORS, EVENT,
                                             HANDICAP_SETTINGS, RACE,
                                             SCRATCH_SETTINGS, TEAM_SETTINGS,
                                             YARDSTICKS)
from fair_sail_racing.adapters.excel.writers.template import \
    WorkbookTemplateWriter
from fair_sail_racing.racingcontext import RacingContext
from fair_sail_racing.schema import Col, Confidence
from fair_sail_racing.series import Series


def test_blank_handicap_with_zero_confidence_is_one(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)

    def read(value) -> Series:
        """Read a series with this handicap for all Zero confidence boats."""
        path = tmp_path / "series.xlsx"
        WorkbookTemplateWriter.write_workbook(path, [
            EVENT, SCRATCH_SETTINGS, HANDICAP_SETTINGS, TEAM_SETTINGS,
            YARDSTICKS, COMPETITORS, RACE])
        wb = load_workbook(path)
        ws = wb[COMPETITORS.name]
        cols = {c.value: c.column for c in ws[1]}
        rows = [r for r in range(2, ws.max_row + 1)
                if ws.cell(r, cols[Col.HANDICAP_CONFIDENCE_PRE_SERIES]).value
                == Confidence.ZERO]
        assert rows
        for row in rows:
            ws.cell(row, cols[Col.HANDICAP_PRE_SERIES]).value = value
        wb.save(path)
        return Series(race_series_workbook=str(path),
                      run_context=RacingContext())

    blank, one = read(None), read(1.0)
    df = blank.competitors.df_validated
    is_zero = df[Col.HANDICAP_CONFIDENCE_PRE_SERIES].eq(Confidence.ZERO)
    assert df.loc[is_zero, Col.HANDICAP_PRE_SERIES].eq(1.0).all()

    cols = [Col.ID, Col.RACE_NO, Col.HANDICAP_POST_RACE]
    pd.testing.assert_frame_equal(
        blank.race_results.handicap.df_for_analysis[cols],
        one.race_results.handicap.df_for_analysis[cols])
    cols = [Col.ID, Col.RACE_NO, Col.PLACE_RACE_HANDICAP,
            Col.POINTS_RACE_HANDICAP_ADJUSTED]
    pd.testing.assert_frame_equal(
        blank.race_results.handicap.df_for_series_scoring[cols],
        one.race_results.handicap.df_for_series_scoring[cols])
