# Copyright (c) 2025-2026 Neil Temperley
# SPDX-License-Identifier: MIT
# See the LICENSE file in the project root for full license text.
# https://github.com/neiltemperley/fair-sail-racing

import logging
from dataclasses import dataclass, field
from enum import StrEnum

import pandas as pd
from fair_sail_racing.schema import Col
from fair_sail_racing.utils import SheetError, issue_table  # , SheetWarning

# ##############################################################
logger = logging.getLogger(__name__)
# ##############################################################


class Severity(StrEnum):
    WARNING = "⚠️ Warning"
    ERROR = "❌ Error"
    FATAL = "✖️ Fatal"


@dataclass
class ValidationIssues:
    # Has relevant columns of raw invalid data, a Col.ISSUE and Col.SEVERITY
    # Each row reports a data issue for a sheet.
    workbook_name: str
    sheet_name: str
    df_raw: pd.DataFrame
    map_raw_to_normalised: dict
    # map_normalised_to_raw: dict = field(init=False)
    df_invalid: pd.DataFrame = field(default_factory=pd.DataFrame)

    # def __post_init__(self):
    #     self.map_normalised_to_raw: dict = {
    #         normalised: raw
    #         for raw, normalised in self.map_raw_to_normalised.items()
    #     }

    def report(self) -> None:
        """Report any column data issues.
        :returns: N/A
        """
        if self.df_invalid.empty:
            return
        df_invalid = self.df_invalid.copy()
        # --------------------------------------------------------------
        # Fix column order of df_invalid to match df_raw:
        report_cols = list(
            dict.fromkeys(col for rule in df_invalid["Rule"]
                          for col in rule.report_cols))

        # Get raw column names for display:
        display_raw_cols = [
            col for col in self.df_raw.columns
            if self.map_raw_to_normalised[col] in report_cols
        ]
        display_raw_cols.append(Col.EXCEL_ROW_NO)

        # Used to indicate raw column names and normalised canonical if they differ:
        rename_display_raw_cols = {}
        for col in display_raw_cols:
            norm_col = self.map_raw_to_normalised[col]
            rename_display_raw_cols[col] = (col if col == norm_col else
                                            f"{col}\n({norm_col})")

        # from pprint import pformat
        # logger.debug(f'rename_display_raw_cols \t= \n{pformat(rename_display_raw_cols, width=140, sort_dicts=False)}') # yapf: disable
        # logger.debug(f'display_raw_cols \t= \n{pformat(display_raw_cols, width=140, sort_dicts=False)}') # yapf: disable
        # logger.debug(f'report_cols \t= \n{pformat(report_cols, width=140, sort_dicts=False)}') # yapf: disable
        # logger.debug('self.df_raw \t= \n%s', self.df_raw.to_string(max_rows=14, float_format=lambda x: f"{x:.3f}")) # yapf: disable
        # logger.debug('df_invalid \t= \n%s', df_invalid.to_string(max_rows=14, float_format=lambda x: f"{x:.3f}")) # yapf: disable
        # --------------------------------------------------------------
        # Add columns for display
        # Rename normalised columns:
        df_invalid = df_invalid.rename(
            columns={col: f"_Normalised_{col}"
                     for col in report_cols})

        # Add relevant columns from df_raw:
        df_invalid = df_invalid.merge(
            self.df_raw[display_raw_cols],
            on=Col.EXCEL_ROW_NO,
            how="left",
            validate="many_to_one",
        )
        # Expand key values to display:
        df_invalid[Col.ISSUE] = df_invalid["Rule"].map(lambda rule: rule.issue)
        df_invalid[Col.SEVERITY] = df_invalid["Rule"].map(
            lambda rule: rule.severity)
        # --------------------------------------------------------------
        # Make sure we display these:
        display_raw_cols.extend([
            col for col in (Col.ISSUE, Col.SEVERITY)
            if col in df_invalid.columns
        ])
        # Reduced and ordered DataFrame for display:
        df_invalid = df_invalid[display_raw_cols]
        # Rename if raw doesn't match normalised canonical names:
        df_invalid = df_invalid.rename(
            columns=rename_display_raw_cols)  # type: ignore

        # --------------------------------------------------------------
        # Tidy:
        # Move Col.EXCEL_ROW_NO to LHS:
        df_invalid.insert(0, Col.EXCEL_ROW_NO,
                          df_invalid.pop(Col.EXCEL_ROW_NO))
        df_invalid = df_invalid.sort_values([Col.EXCEL_ROW_NO, Col.ISSUE])  # pyright: ignore yapf: disable

        table_str, _ = issue_table(df_invalid)  # type: ignore
        mask_fatal = df_invalid[Col.SEVERITY].eq(Severity.ERROR)
        if bool(mask_fatal.any()):
            logger.debug('Error trace: ', stack_info=True)
            raise SheetError(
                "Probable incorrect or conflicting entry data:\n"
                "  Please fix and try again.\n" + table_str,
                workbook_name=self.workbook_name,
                sheet_name=self.sheet_name,
            )
        else:
            logger.debug('Warning trace: ', stack_info=True)
            logger.warning(
                "Issues!\n" + table_str +
                f'\n  See sheet \'{self.sheet_name}\' in workbook \'{self.workbook_name}\'.'
            )

    def report_if_errors(self) -> None:
        """Report everything found so far, but only if there are errors.
        Warnings alone are left for the final report().
        :returns: N/A
        """
        if self.df_invalid.empty:
            return
        if any(rule.severity == Severity.ERROR
               for rule in self.df_invalid["Rule"]):
            self.report()

    def add_issue(self, df_issue: pd.DataFrame) -> None:
        """Appends issue DataFrame to self.df_invalid
        :param df_issue: issue concerning data in a row
        :returns: None
        """
        # logger.debug('df_issue \t= \n%s', df_issue.to_string(max_rows=14, float_format=lambda x: f"{x:.3f}")) # yapf: disable
        self.df_invalid = pd.concat([self.df_invalid, df_issue],
                                    ignore_index=True)
        # logger.debug('self.df_invalid \t= \n%s', self.df_invalid.to_string(max_rows=14, float_format=lambda x: f"{x:.3f}")) # yapf: disable
        return
