# Copyright (c) 2025-2026 Neil Temperley
# SPDX-License-Identifier: MIT
# See the LICENSE file in the project root for full license text.
# https://github.com/neiltemperley/fair-sail-racing

import logging
from typing import TYPE_CHECKING

import pandas as pd
from fair_sail_racing.schema import Col
from fair_sail_racing.utils import SheetError

from .rules import FixRule, ValidationRule
from .validation_issues import Severity

if TYPE_CHECKING:  # prevent circular reference
    from ..models.sheet import Sheet

# ##############################################################
logger = logging.getLogger(__name__)
# ##############################################################


def run_validation(sheet: "Sheet",
                   df: pd.DataFrame,
                   rules: list[ValidationRule],
                   fixes: list[FixRule] | None = None,
                   strict: bool = False,
                   classifier: dict | None = None) -> pd.DataFrame:
    """Apply the rules and report to the user on
    data input problems for a worksheet.

    :param sheet: worksheet
    :param df: Usually df_raw or df_normalised. A fix may be applied.
    :param rules: list of rules to apply
    :param fixes: list of data fixes to apply to df.
    :param strict: if True halt the program.
    :returns: dataframe with any fixes applied.

    """

    df = df.copy()
    # logger.debug('df \t= \n%s', df.to_string(max_rows=25, float_format=lambda x: f"{x:.3f}")) # yapf: disable
    # --------------------------------------------------------------
    # Apply fixes
    if fixes:
        for fix in fixes:
            error_mask = fix.mask(df)
            if error_mask.any():
                fix.apply(df, error_mask)
                if fix.message:
                    logger.warning(fix.message)

    # ==============================================================
    # Seperate sheet from row issues and
    # ensure we have all relevant columns for display in table
    # for row issues:
    sheet_issue_rules = []
    for rule in rules:
        error_mask = rule.error_mask(df)
        # logger.debug(f'error_mask \t= \n{error_mask}') # yapf: disable
        # For a sheet mask is a single bool:
        if isinstance(error_mask, bool):
            if error_mask:
                sheet_issue_rules.append(rule)
            continue
        # For rows, error_mask is a pd.Series:
        if not error_mask.any():
            continue
        # Keep row issues that have a mask match:
        # Capture which data the rule was applied to, and rule for reporting:
        report_cols = rule.report_cols + (
            [Col.EXCEL_ROW_NO] if Col.EXCEL_ROW_NO not in rule.report_cols else [])
        df_issue = df.loc[error_mask][report_cols]
        df_issue["Rule"] = [rule] * len(df_issue)
        #
        sheet.issues.add_issue(df_issue)

    # ==============================================================
    # Report sheet-level issues:
    warning_messages = [
        rule.issue for rule in sheet_issue_rules
        if rule.severity == Severity.WARNING
    ]
    error_messages = [
        rule.issue for rule in sheet_issue_rules
        if rule.severity == Severity.ERROR
    ]
    if warning_messages:
        msg = "\n".join(f"⚠️ {m}" for m in warning_messages)
        logger.warning(
            f"Warnings:\n{msg}\n"
            f"  See sheet '{sheet.sheet_name}' in workbook '{sheet.workbook_name}'."
        )

    if error_messages:
        msg = "\n".join(f"{m}" for m in error_messages)
        raise SheetError(
            msg,
            workbook_name=sheet.workbook_name,
            sheet_name=sheet.sheet_name,
        )

    # ==============================================================
    # # Row-level issues:
    # error_dfs = []
    # warning_dfs = []
    # # Always use raw user input data for reporting:
    # # Ensure masks will work equally well on df_raw:
    # df_raw = sheet.df_raw.loc[df.index]

    # for rule in row_issue_rules:
    #     # Sheet-level mask?
    #     error_mask = rule.error_mask(df)
    #     if isinstance(error_mask, bool):
    #         continue
    #     # mask = rule_mask(rule, df, classifier)  #rule.mask(df)
    #     if not error_mask.any():
    #         continue
    #     logger.debug(f'rule.id     \t= {rule.id}')
    #     logger.debug(f'unique_cols \t= \n{unique_cols}')
    #     logger.debug(f'error_mask  \t= \n{error_mask}')

    #     cols = [c for c in unique_cols if c in df_raw.columns]
    #     df_issue = df_raw.loc[error_mask, cols].copy()
    #     # df_issue = sheet.df_raw.loc[mask, unique_cols].copy()
    #     # Set same for all rows:
    #     df_issue["error_id"] = rule.id
    #     df_issue[Col.ISSUE] = rule.issue
    #     logger.debug('df_issue \t= \n%s', df_issue.to_string(max_rows=14, float_format=lambda x: f"{x:.3f}")) # yapf: disable

    #     if rule.severity == Severity.ERROR or strict:
    #         error_dfs.append(df_issue)
    #     else:
    #         warning_dfs.append(df_issue)

    # ==============================================================
    # Handle row warnings
    # if warning_dfs:
    #     df_warn = pd.concat(warning_dfs, ignore_index=True)
    #     ordered_cols = [col for col in df.columns if col in df_warn.columns]
    #     if Col.ISSUE in df_warn.columns:
    #         ordered_cols.append(Col.ISSUE)
    #     df_warn = df_warn[ordered_cols]
    #     table_str, _ = issue_table(df_warn)
    #     logger.warning(
    #         "Warnings found:\n" + table_str +
    #         f'\n  See sheet \'{sheet.sheet_name}\' in workbook \'{sheet.workbook_name}\'.'
    #     )

    # ==============================================================
    # Handle row errors
    # if error_dfs:
    #     df_errors = pd.concat(error_dfs, ignore_index=True)
    #     ordered_cols = [col for col in df.columns if col in df_errors.columns]
    #     if Col.ISSUE in df_errors.columns:
    #         ordered_cols.append(Col.ISSUE)
    #     df_errors = df_errors[ordered_cols]
    #     table_str, _ = issue_table(df_errors)
    #     raise SheetError(
    #         "Probable incorrect or conflicting entry data:\n"
    #         "  Please fix and try again.\n" + table_str,
    #         workbook_name=sheet.workbook_name,
    #         sheet_name=sheet.sheet_name,
    #     )
    return df
