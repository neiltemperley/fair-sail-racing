# validation/engine.py
import logging
import sys
from typing import TYPE_CHECKING

import pandas as pd

from ...columns.canonical import Col
from ...utils import SheetError, SheetWarning, issue_table
from .rules import CrossRule, FixRule, Severity, ValidationRule

if TYPE_CHECKING:  # prevent circular reference
    from ..models.base import Sheet

# ##############################################################
logger = logging.getLogger(__name__)
handler = logging.StreamHandler(sys.stdout)
formatter_str: str = '%(levelname)-8s:%(pathname)-15s:%(lineno)4d: %(funcName)-12s: %(message)s'
formatter = logging.Formatter(formatter_str)
handler.setFormatter(formatter)
logger.addHandler(handler)
logger.setLevel(logging.DEBUG)  # DEBUG, INFO, WARNING, ERROR
# ##############################################################


def mask_numeric_pre_normalisation(df: pd.DataFrame, numeric_cols: list[Col],
                                   scoring_codes: list[str]) -> pd.DataFrame:
    """
    Does basic validation tests on a numeric column before proper normalisation
    that might trash information.
    :param cols: columns that should be timedelta
    :returns: Returns a DataFrame of same shape as df[cols] with reason codes:
      - 'SCORING_CODE'   : matches a scoring code
      - 'INVALID_STRING' : string that cannot convert to timedelta
      - 'VALID'          : ok (NaN or valid time string)
    Pre-normalisation only — no conversion is done.
    Usage:
    mask_wrong_column = (
      (df_mask[Col.SCORING_PENALTY_OR_REDRESS] == "SCORING_CODE"))
    """
    # Aligned to original dataframe:
    df_mask = pd.DataFrame(index=df.index,
                           columns=numeric_cols)  # type: ignore

    # Normalise scoring codes once
    scoring_codes_upper = {c.upper() for c in scoring_codes}

    for col in numeric_cols:
        s = df[col]

        # Normalize for scoring code detection
        s_str = s.astype(str).str.strip().str.upper()
        # Mask scoring codes
        mask_scoring = s_str.isin(scoring_codes_upper)

        # Mask for strings that are not scoring codes and cannot convert to numeric
        mask_string = (~mask_scoring) & s.map(type).eq(str)
        s_to_test = s[mask_string]
        mask_invalid_str = pd.to_numeric(
            s_to_test, errors='coerce').isna()  # type: ignore

        # Fill reason codes
        df_mask[col] = "VALID"
        df_mask.loc[mask_scoring, col] = "SCORING_CODE"
        df_mask.loc[
            mask_invalid_str.index[mask_invalid_str],  # type: ignore 
            col] = "INVALID_STRING"

    return df_mask


def mask_timedeltas_pre_normalisation(
        df: pd.DataFrame, timedelta_cols: list[Col],
        scoring_codes: list[str]) -> pd.DataFrame:
    """
    Does basic validation tests on a timedelta column before proper normalisation
    that might trash information.
    Note: pandas excel has a bug where timedeltas may be interpreted as datetime.
    This makes pd.to_timedelta() fail; we can only apply it safely to strings!
    
    :param cols: columns that should be timedelta
    :returns: Returns a DataFrame of same shape as df[cols] with reason codes:
      - 'SCORING_CODE'   : matches a scoring code
      - 'INVALID_STRING' : string that cannot convert to timedelta
      - 'VALID'          : ok (NaN or valid time string)
    Pre-normalisation only — no conversion is done.
    Usage:
    mask_wrong_column = (
      (df_mask[Col.FINISH_TIME] == "SCORING_CODE") |
      (df_mask[Col.ELAPSED_TIME] == "SCORING_CODE"))
    """
    # Aligned to original dataframe:
    df_mask = pd.DataFrame(index=df.index,
                           columns=timedelta_cols)  # type: ignore

    # Normalise scoring codes once
    scoring_codes_upper = {c.upper() for c in scoring_codes}

    for col in timedelta_cols:
        s = df[col]
        # Normalize for scoring code detection
        s_str = s.astype(str).str.strip().str.upper()
        # Mask scoring codes
        mask_scoring = s_str.isin(scoring_codes_upper)

        # Mask for strings that are not scoring codes and cannot convert to timedelta
        # These strings are candidates for being timedeltas:
        mask_string = (~mask_scoring) & s.map(type).eq(str)
        s_to_test = s[mask_string]
        # Only these strings are coerced to timedelta for validity check
        mask_invalid_str = pd.to_timedelta(
            s_to_test, errors='coerce').isna()  # type: ignore

        # Fill reason codes
        df_mask[col] = "VALID"
        df_mask.loc[mask_scoring, col] = "SCORING_CODE"
        df_mask.loc[mask_invalid_str.index[mask_invalid_str],
                    col] = "INVALID_STRING"
    return df_mask


# def classify_column(series, scoring_codes: list[str]) -> dict:
#     """Classify data types found in series.
#     Used to test Race columns before normalisation to check
#     for data in the wrong column, e.g. scoring codes.
#     :param series:
#     :param codes:
#     :returns: dictionary of masks

#     """
#     s = series.astype(str).str.strip()

#     return {
#         "is_code": s.str.upper().isin(scoring_codes),
#         "is_empty": series.isna() | (s == ""),
#         "is_time":
#         pd.to_timedelta(series, errors="coerce").notna(),  # pyright: ignore
#         "is_number":
#         pd.to_numeric(series, errors="coerce").notna(),  # pyright: ignore
#     }

# import inspect

# def rule_mask(
#         rule,  # : ValidationRule,
#         df: pd.DataFrame,
#         classifier: dict | None = None) -> pd.Series:
#     """Get the correct mask based on whether the
#     ValidationRule.mask has one parameter or two.

#     :param rule:
#     :param df:
#     :param classifier: Returns a mask based on a variety of possibilities in
#     :returns:

#     """
#     # sig = inspect.signature(rule.mask)

#     # if len(sig.parameters) == 1:
#     #     return rule.mask(df)
#     # else:
#     #     if classifier is None:
#     #         raise ValueError(f'Must have a classifier dict!')
#     #     return rule.mask(df, classifier)
#     logger.warning('FIXME: Clean up this code. 2026-03-25 20:42')
#     return rule.mask(df)


def run_validation(sheet: "Sheet",
                   df: pd.DataFrame,
                   rules: list[ValidationRule],
                   fixes: list[FixRule] | None = None,
                   strict: bool = False,
                   classifier: dict | None = None) -> None:
    """Apply the rules and report to the user on
    data input problems for a worksheet.

    :param sheet: worksheet
    :param df: Usually df_raw or df_normalised. A fix may be applied.
    :param rules: list of rules to apply
    :param fixes: list of data fixes to apply to df.
    :param strict: if True halt the program.
    :returns: N/A

    """

    # df = sheet.df_normalised

    # Apply fixes
    if fixes:
        for fix in fixes:
            mask = fix.mask(df)
            if mask.any():
                fix.apply(df, mask)
                if fix.message:
                    logger.warning(fix.message)

    # --------------------------------------------------------------
    # Seperate sheet from row issues and
    # ensure we have all relevant columns for display in table
    # for row issues:
    _seen = set()
    unique_cols = []
    row_issue_rules = []
    sheet_issue_rules = []
    for rule in rules:
        mask = rule.mask(df)
        # For a sheet mask is a single bool:
        if isinstance(mask, bool):
            if mask:
                sheet_issue_rules.append(rule)
            continue
        # For rows mask is a pd.Series:
        if not mask.any():
            continue
        # Keep row issues that have a mask match:
        row_issue_rules.append(rule)
        for col in rule.report_cols:
            if col not in _seen:
                _seen.add(col)
                unique_cols.append(col)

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
    # Row-level issues:
    error_dfs = []
    warning_dfs = []
    for rule in row_issue_rules:
        # Sheet-level mask?
        mask = rule.mask(df)
        if isinstance(mask, bool):
            continue
        # mask = rule_mask(rule, df, classifier)  #rule.mask(df)
        if not mask.any():
            continue
        # logger.debug(f'rule.id \t= {rule.id}')
        # logger.debug(f'unique_cols \t= \n{unique_cols}')
        # logger.debug(f'mask \t= \n{mask}')
        # Always use raw user input data for reporting:
        df_issue = sheet.df_raw.loc[mask, unique_cols].copy()
        # Set same for all rows:
        df_issue["error_id"] = rule.id
        df_issue[Col.ISSUE] = rule.issue

        if rule.severity == Severity.ERROR or strict:
            error_dfs.append(df_issue)
        else:
            warning_dfs.append(df_issue)

    # ==============================================================
    # --- Handle row warnings ---
    if warning_dfs:
        df_warn = pd.concat(warning_dfs, ignore_index=True)
        ordered_cols = [col for col in df.columns if col in df_warn.columns]
        if Col.ISSUE in df_warn.columns:
            ordered_cols.append(Col.ISSUE)
        df_warn = df_warn[ordered_cols]
        table_str, _ = issue_table(df_warn)  # type: ignore
        logger.warning("Warnings found:\n" + table_str)

    # ==============================================================
    # --- Handle row errors ---
    if error_dfs:
        df_errors = pd.concat(error_dfs, ignore_index=True)
        ordered_cols = [col for col in df.columns if col in df_errors.columns]
        if Col.ISSUE in df_errors.columns:
            ordered_cols.append(Col.ISSUE)
        df_errors = df_errors[ordered_cols]
        table_str, _ = issue_table(df_errors)  # type: ignore
        raise SheetError(
            "Probable incorrect or conflicting entry data:\n"
            "  Please fix and try again.\n" + table_str,
            workbook_name=sheet.workbook_name,
            sheet_name=sheet.sheet_name,
        )
    return


def run_cross_validation(
    context: dict[str, "Sheet"],
    rules: list[CrossRule],
):
    """Report cross-worksheet problems, e.g. conflicting data.

    :param context:
    :param rules:
    :returns:

    """
    error_dfs = []

    for rule in rules:
        df_issue = rule.check(**context)

        if df_issue is None or df_issue.empty:
            continue

        df_issue["error_id"] = rule.id
        df_issue[Col.ISSUE] = rule.issue

        error_dfs.append(df_issue)

    # ==============================================================
    # --- Handle errors ---
    if error_dfs:
        df_errors = pd.concat(error_dfs, ignore_index=True)

        # ordered_cols = [
        #     col for col in sheet.df.columns if col in df_errors.columns
        # ]
        # if Col.ISSUE in df_errors.columns:
        #     ordered_cols.append(Col.ISSUE)

        # df_errors = df_errors[ordered_cols]

        table_str, _ = issue_table(df_errors)  # type: ignore

        logger.error("Cross-sheet validation failed:\n" + table_str)
        # raise SheetError(
        #     "Probable incorrect or conflicting competitor entry data:\n"
        #     "  Please fix and try again.\n" + table_str,
        #     # workbook_name=sheet.workbook_name,
        #     # sheet_name=sheet.sheet_name,
        # )
    # if error_dfs:
    #     df_errors = pd.concat(error_dfs, ignore_index=True)

    #     table_str, _ = issue_table(df_errors)

    #     raise SheetError("Cross-sheet validation failed:\n" + table_str)
