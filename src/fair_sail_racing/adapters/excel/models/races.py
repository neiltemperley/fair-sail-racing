# Copyright (c) 2025-2026 Neil Temperley
# SPDX-License-Identifier: MIT
# See the LICENSE file in the project root for full license text.
# https://github.com/neiltemperley/fair-sail-racing

from __future__ import annotations

import logging
import warnings
from dataclasses import dataclass, field

import numpy as np
import pandas as pd
from fair_sail_racing.domain.competitors.competitor_data import CompetitorData
from fair_sail_racing.pipeline import scoring_codes_selection
from fair_sail_racing.schema import (YARDSTICK_REFERENCE, Code, Col,
                                     CompetitorStatus)
from fair_sail_racing.utils import SheetWarning, format_list_wrap, issue_table

from ..validation.validation_issues import Severity
from ..workbook import ExcelWorkbook
from .competitors import CompetitorsSheet
from .race import RaceSheet

# ##############################################################
logger = logging.getLogger(__name__)
# ##############################################################
LIST_DISPLAY_COLUMN_WIDTH = 15  # issue display


@dataclass
class RaceSheets:
    # All races in long format:
    df_races: pd.DataFrame
    competitors: CompetitorsSheet
    workbook_name: str = field(default="")

    def __post_init__(self):
        if self.df_races.empty:
            return  # no races sailed yet
        self.detect_and_report_data_entry_issues()

    @classmethod
    def from_workbook(
        cls,
        wb: ExcelWorkbook,
        competitors: CompetitorsSheet,
        competitor_data: CompetitorData,
    ) -> RaceSheets:
        races_data = wb.get_race_sheets()
        df_races = []
        sheets_without_results = []

        for _, sheet_name, df in races_data:
            rs = RaceSheet.from_df(
                df,
                len(df_races) + 1,  # as if sheets without results were deleted
                competitors,
                competitor_data,
                wb.name,
                sheet_name=sheet_name,
            )

            if not rs.has_results:
                sheets_without_results.append(sheet_name)
                continue
            df_races.append(rs.df_validated)

        if not df_races:
            return cls(pd.DataFrame(), competitors, wb.name)

        if sheets_without_results:
            names = ", ".join(f'"{name}"' for name in sheets_without_results)
            logger.warning(f"No results in {names}, so left out of the series.\n"
                           f"  See workbook '{wb.name}'.")

        df_races_long: pd.DataFrame = pd.concat(df_races, ignore_index=True)
        return cls(
            df_races_long,
            competitors,
            wb.name,
        )

    def detect_and_report_data_entry_issues(self) -> None:
        """Examines competitors across all races to determine
        likely data errors.
        :returns: None
        """
        df_races = self.df_races
        n_races = df_races[Col.RACE_NO].nunique()
        mask_unknown = df_races[Col.COMPETITOR_STATUS].eq(
            CompetitorStatus.UNKNOWN)
        df_races_unknown = df_races.loc[mask_unknown].copy()
        df_races_unknown[Col.FEW_RACES_FOUND] = (
            (n_races == 1)
            | (df_races_unknown.groupby(
                Col.ID)[Col.RACE_NO].transform("nunique") <= n_races / 2))

        # --------------------------------------------------------------
        # Note: df_1X and df_summary2X have same shapes.
        df_1a = self.detect_unexpected_unknown_possible_typos(df_races_unknown)

        df_summary2a = self.detect_expected_missing(df_races)
        df_summary2b = self.detect_unexpected_unknown_possible_visitors(
            df_races_unknown)
        assert df_summary2a.columns.equals(df_summary2b.columns), (
            "Report DataFrames have different columns or column order")
        df_summary2 = pd.concat([df_summary2a, df_summary2b],
                                ignore_index=True)

        df_1b = self.detect_unexpected_known(df_races)
        # --------------------------------------------------------------
        # Report:
        df_issues = [df_1a, df_summary2, df_1b]
        for df_issues in df_issues:
            if df_issues.empty:
                continue
            table_str, _ = issue_table(df_issues)
            if df_issues[Col.SEVERITY].eq(  # type: ignore
                    Severity.ERROR).any():
                logger.error(
                    f'Race data issues:\n{table_str}')
                # raise SheetError(f"Race data issues:\n"
                #                  f"{table_str}",
                #                  workbook_name=self.workbook_name,
                #                  sheet_name=None)
            else:
                logger.debug('Race data issue!')
                warnings.warn(SheetWarning(
                    f"Race data issues:\n"
                    f"{table_str}",
                    workbook_name=self.workbook_name,
                    sheet_name=None),
                              stacklevel=2)
        return

    def detect_expected_missing(self, df_races: pd.DataFrame) -> pd.DataFrame:
        """Detect registered competitors that are missing from race(s).
        This is a summary report, because a detailed report per race is too long.
        Note: Since the boat is missing there is little to report.
        :param df_expected: contains a MISSING column.
        :returns: None
        """
        df_expected_missing_new = df_races.loc[df_races[Col.ADDED_AUTOMATICALLY]] # yapf: disable
        df = pd.DataFrame(df_expected_missing_new.drop_duplicates()  #
                          .groupby(Col.ID, as_index=False).agg(
                              **{
                                  Col.BOAT_NO: (Col.BOAT_NO, "first"),
                                  Col.RACES_LIST: (Col.RACE_NO, list),
                                  Col.SHEETS_LIST: (Col.SHEET, list),
                              }))

        #logger.debug('df \t= \n%s', df.to_string(max_rows=14, float_format=lambda x: f"{x:.3f}")) # yapf: disable

        # --------------------------------------------------------------
        df[Col.ISSUE] = (f"Registered competitor missing from race(s) listed. "
                         "Check for recording or data entry errors.\n"
                         "To silence this warning, add this competitor to the race(s) listed.\n"
                         # " with the appropriate \"{Col.SCORING_CODE}\".\n"
                         f"This competitor is awarded \"{Code.DID_NOT_COMPETE}\" in race(s) shown. "
                         # "- First check for recording or data entry errors.\n"
                         # "- Then consider adding this competitor to race(s) listed to silence this warning!\n"
                         )
        df[Col.SEVERITY] = Severity.WARNING
        error_cols = [
            Col.BOAT_NO,
            Col.RACES_LIST,
            Col.SHEETS_LIST,
            Col.ISSUE,
            Col.SEVERITY,
        ]
        cols = [Col.RACES_LIST, Col.SHEETS_LIST]
        df[cols] = df[cols].map(lambda x: format_list_wrap(x, width=LIST_DISPLAY_COLUMN_WIDTH))
        df = df[error_cols].sort_values(by=[Col.BOAT_NO]) # type: ignore yapf: disable
        #logger.debug('df \t= \n%s', df.to_string(max_rows=14, float_format=lambda x: f"{x:.3f}")) # yapf: disable
        return df

    def detect_unexpected_known(self, df_races: pd.DataFrame) -> pd.DataFrame:
        """Detect unexpected (unregistered) but known competitors.
        There is a good chance they should have been marked as "Registered".
        We provide a race-by-race listing of were they occur.
        :param df_races: 
        :returns: 

        """
        df = df_races[df_races[Col.COMPETITOR_STATUS].eq(CompetitorStatus.UNREGISTERED_KNOWN)].copy()
        df[Col.ISSUE] = (
            f"Unexpected, unregistered known competitor!\n"
            f"To silence this warning, set column \"{Col.REGISTERED}\" = Yes in the \"{self.competitors.sheet_name}\" sheet."
            # f"Check the \"{Col.REGISTERED}\" column in \"{self.competitors.sheet_name}\" sheet is correct for this competitor."
            # f"To silence this warning, set column \"{Col.SCORING_CODE}\" = {Code.DID_NOT_REGISTER} ({USER_CODE_SPECS[Code.DID_NOT_REGISTER].full_name}) "
            # f"OR set column \"{Col.REGISTERED}\" = Yes in \"{self.competitors.sheet_name}\" sheet.\n"
            # f"To silence this warning, set column \"{Col.REGISTERED}\" = Yes in \"{self.competitors.sheet_name}\" sheet "
            # f"OR set column \"{Col.SCORING_CODE}\" = {Code.DID_NOT_REGISTER} ({USER_CODE_SPECS[Code.DID_NOT_REGISTER].full_name})."
        )
        df[Col.SEVERITY] = Severity.WARNING
        error_cols = [
            Col.SHEET,
            Col.RACE_NO,
            Col.RACE_NAME,
            Col.EXCEL_ROW_NO,
            Col.BOAT_NO,
            Col.ISSUE,
            Col.SEVERITY,
        ]
        df = df[error_cols].sort_values(by=[Col.BOAT_NO, Col.RACE_NO]) # type: ignore yapf: disable
        #logger.debug('df \t= \n%s', df.to_string(max_rows=14, float_format=lambda x: f"{x:.3f}")) # yapf: disable
        return df

    def detect_unexpected_unknown_possible_typos(self, df_races_unknown: pd.DataFrame) -> pd.DataFrame:
        """Detect unexpected (unregistered) unknown competitors which appear in 50% or
        less of all races. These are high likelihood typo candidates.
        Note: That boats that appear in more than 50% of races may be unknown visitors.
        Unknown means no match in the Competitors sheet against ID.
        :param df_unexpected_unknown: 
        :returns: None
        """
        df: pd.DataFrame = df_races_unknown.loc[df_races_unknown[Col.FEW_RACES_FOUND].eq(True)].copy()
        df[Col.ISSUE] = (f"Unrecognised \"{Col.BOAT_NO}\"!\n"
                         "Possible race recording or typing error.\n"
                         "If there is no data error silence this error by creating a competitor entry and "
                         f"registering this competitor in the sheet \"{self.competitors.sheet_name}\" OR "
                         "ignore this result in the race sheet by cut-and-paste of this race data into the same row but into empty columns."
                         # f"If there is no data error silence this error by setting column \"{Col.SCORING_CODE}\" = {Code.DID_NOT_REGISTER} ({USER_CODE_SPECS[Code.DID_NOT_REGISTER].full_name}) "
                         # f"OR register this competitor in sheet \"{self.competitors.sheet_name}\".\n"
                         )
        df[Col.SEVERITY] = Severity.ERROR
        error_cols = [
            Col.SHEET,
            Col.RACE_NO,
            Col.RACE_NAME,
            Col.EXCEL_ROW_NO,
            Col.BOAT_NO,
            Col.ISSUE,
            Col.SEVERITY,
        ]
        df = df[error_cols].sort_values(by=[Col.BOAT_NO, Col.RACE_NO]) # type: ignore yapf: disable
        #logger.debug('df \t= \n%s', df.to_string(max_rows=14, float_format=lambda x: f"{x:.3f}")) # yapf: disable
        return df

    def detect_unexpected_unknown_possible_visitors(self, df_races_unknown: pd.DataFrame) -> pd.DataFrame:
        """Detect unexpected (unregistered) unknown competitors which appear in more than 50% of all races.
        Unknown means no match in the Competitors sheet against ID.
        These are most likely visitors than consistent data errors.
        :param df_unexpected_unknown: 
        :returns: None
        """
        df: pd.DataFrame = df_races_unknown.loc[df_races_unknown[Col.FEW_RACES_FOUND].eq(False)].copy()

        # Add summary column:
        df = (df.groupby(Col.ID, as_index=False)
              .agg(
                  **{
                      Col.BOAT_NO: (Col.BOAT_NO, "first"),
                      Col.RACES_LIST: (Col.RACE_NO, list),
                      Col.SHEETS_LIST: (Col.SHEET, list),
                  }))

        df[Col.ISSUE] = (f"Unrecognised competitor in race(s) listed!\n"
                         "Possible visitor, but could be a repeated race recording or typing error.\n"
                         f"To silence this warning, register this competitor in sheet \"{self.competitors.sheet_name}\"."
                         # f"To silence this warning, set racing sheet column \"{Col.SCORING_CODE}\" = {Code.DID_NOT_REGISTER} ({USER_CODE_SPECS[Code.DID_NOT_REGISTER].full_name}) "
                         # f"OR register this competitor in sheet \"{self.competitors.sheet_name}\".\n"
                         )
        df[Col.SEVERITY] = Severity.WARNING
        error_cols = [
            Col.BOAT_NO,
            Col.RACES_LIST,
            Col.SHEETS_LIST,
            Col.ISSUE,
            Col.SEVERITY,
        ]
        cols = [Col.RACES_LIST, Col.SHEETS_LIST]
        df[cols] = df[cols].map(lambda x: format_list_wrap(x, width=LIST_DISPLAY_COLUMN_WIDTH))
        df = df[error_cols].sort_values(by=[Col.BOAT_NO]) # type: ignore yapf: disable
        # logger.debug('df \t= \n%s', df.to_string(max_rows=14, float_format=lambda x: f"{x:.3f}")) # yapf: disable
        return df

    def calc_yardstick_times(self, df_races: pd.DataFrame,
                             df_competitors: pd.DataFrame) -> pd.DataFrame:
        """Calc Col.TIME_YARDSTICK
        If no yardsticks where provided all yardsticks = YARDSTICK_REFERENCE so
        Col.RACE_YARDSTICK_CORRECTED_ELAPSED = Col.TIME_ELAPSED
        Final processing specific to race sheet ready for calculating, placings and performance etc.
            """
        df = df_races.copy()

        assert Col.YARDSTICK not in df.columns, "Yardstick already in DataFrame!"
        # Copy across class and yardsticks:
        df = df.merge(
            df_competitors[[Col.ID, Col.REGISTERED, Col.CLASS, Col.YARDSTICK]],
            on=Col.ID,
            how="left",
            validate="many_to_one",
        )
        # logger.debug('df \t= \n%s', df.to_string(max_rows=14, float_format=lambda x: f"{x:.3f}")) # yapf: disable

        df[Col.TIME_YARDSTICK_SCRATCH] = df[Col.TIME_ELAPSED_RAW] * YARDSTICK_REFERENCE / df[Col.YARDSTICK]

        # --------------------------------------------------------------
        # Time used for initial scratch placing before any points correction, e.g. redress.
        # This = np.nan in rare case of not valid, e.g. with DSQ:
        df[Col.TIME_PLACING_SCRATCH] = np.nan  # 0.0
        mask_elapsed_valid = (
            df[Col.TIME_YARDSTICK_SCRATCH].notna() &
            (df[Col.SCORING_CODE].isin(
                scoring_codes_selection(is_points_adjustment=True))
             | df[Col.SCORING_CODE].isna()))
        df.loc[mask_elapsed_valid, Col.TIME_PLACING_SCRATCH] = (
            df.loc[mask_elapsed_valid, Col.TIME_YARDSTICK_SCRATCH])

        return df
