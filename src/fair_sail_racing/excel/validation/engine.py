# validation/engine.py
import logging
import sys
from typing import TYPE_CHECKING

import pandas as pd

from ...columns.canonical import Col
from ...utils import SheetError, issue_table
from .rules import CrossRule, FixRule, Severity, ValidationRule

if TYPE_CHECKING:  # prevent circular reference
    from ..models.base import Sheet

# ##############################################################
logger = logging.getLogger(__name__)
handler = logging.StreamHandler(sys.stdout)
formatter_str: str = '%(levelname)-8s:%(filename)-15s:%(lineno)4d: %(funcName)-12s: %(message)s'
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


# def mask_timedeltas_pre_normalisation(
#         df: pd.DataFrame, timedelta_cols: list[Col],
#         scoring_codes: list[str]) -> pd.DataFrame:
#     """
#     :param cols: columns that should be timedelta
#     :returns: Returns a DataFrame of same shape as df[cols] with reason codes:
#       - 'SCORING_CODE'   : matches a scoring code
#       - 'INVALID_STRING' : string that cannot convert to timedelta
#       - 'VALID'          : ok (NaN or valid time string)
#     Pre-normalisation only — no conversion is done.
#     Usage:
#     mask_wrong_column = (
#       df_mask["FINISH_TIME"] == "SCORING_CODE" |
#       df_mask["ELAPSED_TIME"] == "SCORING_CODE"
#     )
#     """
#     # Aligned to original dataframe:
#     df_mask = pd.DataFrame(index=df.index, columns=timedelta_cols)

#     for col in timedelta_cols:
#         s = df[col]

#         # Normalize for scoring code detection
#         s_str = s.astype(str).str.strip().str.upper()
#         # Mask scoring codes
#         mask_scoring = s_str.isin(scoring_codes)

#         # Mask for strings that are not scoring codes and cannot convert to timedelta
#         # These strings are candidates for being timedeltas:
#         mask_string = (~mask_scoring) & s.apply(lambda x: isinstance(x, str))
#         s_to_test = s[mask_string]
#         # Only these strings are coerced to timedelta for validity check
#         mask_invalid_str = pd.to_timedelta(s_to_test, errors='coerce').isna()

#         # Fill reason codes
#         df_mask[col] = "VALID"
#         df_mask.loc[mask_scoring, col] = "SCORING_CODE"
#         df_mask.loc[mask_invalid_str.index[mask_invalid_str],
#                     col] = "INVALID_STRING"
#     return df_mask

# # def tag_timedeltas_pre_normalisation(
# #     df: pd.DataFrame,
# #     timedelta_cols: list[Col],
# #     scoring_codes: list[str],
# # ) -> dict[str, pd.Series]:
# #     """
# #     Prior to normalisation we do some basic checks on these timedelta columns.
# #     Returns a dict of masks for each column.
# #     :param df: worksheet dataframe.
# #     :param cols: list of timedelta columns
# #     Usage:
# #     mask_dict = tag_timedeltas_pre_normalisation(df, [Col.ELAPSED_TIME, Col.FINISH_TIME])

# #     # Get all ELAPSED_TIME scoring code rows
# #     df_elapsed_scoring = df[mask_dict["ELAPSED_TIME"] == "SCORING_CODE"]

# #     # Get all ELAPSED_TIME invalid string rows
# #     df_elapsed_invalid = df[mask_dict["ELAPSED_TIME"] == "INVALID_STRING"]

# #     # Any row with any issue
# #     df_any_invalid = df[
# #         pd.concat(mask_dict.values(), axis=1).apply(lambda row: "VALID" not in row.values, axis=1)
# #     ]
# #     """
# #     mask_dict = {}

# #     for col in timedelta_cols:
# #         s = df[col]
# #         s_str = s.astype(str).str.strip().str.upper()
# #         mask_scoring = s_str.isin(scoring_codes)
# #         s_to_test = s[~mask_scoring]
# #         mask_invalid_str = pd.to_timedelta(
# #             s_to_test, errors='coerce').isna() & s_to_test.notna()

# #         mask = pd.Series("VALID", index=s.index)
# #         mask.loc[mask_scoring] = "SCORING_CODE"
# #         mask.loc[mask_invalid_str.index[mask_invalid_str]] = "INVALID_STRING"

# #         mask_dict[col] = mask

# #     return mask_dict

# # # def mask_timedeltas_pre_normalisation(df: pd.DataFrame, cols: list[Col]):
# # #     """
# # #     Returns a DataFrame of same shape as df[cols] with reason codes:
# # #       - 'SCORING_CODE'   : matches a scoring code
# # #       - 'INVALID_STRING' : string that cannot convert to timedelta
# # #       - 'VALID'          : ok (NaN or valid time string)
# # #     Pre-normalisation only — no conversion is done.
# # #     """
# # #     df_mask = pd.DataFrame(index=df.index, columns=cols)

# # #     for col in cols:
# # #         s = df[col]

# # #         # Normalize for scoring code detection
# # #         s_str = s.astype(str).str.strip().str.upper()
# # #         # Mask scoring codes
# # #         mask_scoring = s_str.isin(SCORING_CODES)
# # #         # Mask for strings that are not scoring codes and cannot convert to timedelta
# # #         # Use pd.to_timedelta with errors='coerce' to test conversion without actually storing
# # #         s_to_test = s[~mask_scoring]
# # #         mask_invalid_str = pd.to_timedelta(
# # #             s_to_test, errors='coerce').isna() & s_to_test.notna()

# # #         # Fill reason codes
# # #         df_mask[col] = "VALID"
# # #         df_mask.loc[mask_scoring, col] = "SCORING_CODE"
# # #         df_mask.loc[mask_invalid_str.index[mask_invalid_str],
# # #                     col] = "INVALID_STRING"

# # #     return df_mask

# # # def classify_time_pre_normalisation(col: pd.Series,
# # #                                     score_codes: set) -> pd.Series:
# # #     """
# # #     Lightweight pre-normalisation classification for a time column.
# # #     Returns one of: 'blank', 'code', 'possibly_time', 'invalid'
# # #     """
# # #     cls = pd.Series("invalid", index=col.index)

# # #     cls[col.isna()] = "blank"
# # #     cls[col.astype(str).str.strip().str.upper().isin(score_codes)] = "code"

# # #     # Everything else is possibly a time
# # #     mask_possibly_time = ~(col.isna() | col.isin(score_codes))
# # #     cls[mask_possibly_time] = "possibly_time"

# # #     return cls

# # # def classify_finish_time(col: pd.Series, score_codes: set) -> pd.Series:
# # #     """
# # #     Returns a Series with values: 'blank', 'time', 'code', 'invalid'
# # #     """
# # #     cls_time = classify_time(col)  # previously defined

# # #     mask_code = col.isin(score_codes)
# # #     mask_invalid = ~(mask_code | (cls_time == "time") | (cls_time == "blank"))

# # #     result = pd.Series("invalid", index=col.index)
# # #     result[cls_time == "blank"] = "blank"
# # #     result[cls_time == "valid"] = "time"
# # #     result[mask_code] = "code"  # override

# # #     return result


def classify_column(series, scoring_codes: list[str]) -> dict:
    """Classify data types found in series.
    Used to test Race columns before normalisation to check
    for data in the wrong column, e.g. scoring codes.
    :param series:
    :param codes:
    :returns: dictionary of masks

    """
    s = series.astype(str).str.strip()

    return {
        "is_code": s.str.upper().isin(scoring_codes),
        "is_empty": series.isna() | (s == ""),
        "is_time":
        pd.to_timedelta(series, errors="coerce").notna(),  # pyright: ignore 
        "is_number":
        pd.to_numeric(series, errors="coerce").notna(),  # pyright: ignore 
    }


import inspect


def rule_mask(
        rule,  # : ValidationRule,
        df: pd.DataFrame,
        classifier: dict | None = None) -> pd.Series:
    """Get the correct mask based on whether the
    ValidationRule.mask has one parameter or two.

    :param rule: 
    :param df: 
    :param classifier: Returns a mask based on a variety of possibilities in
    :returns: 

    """
    # sig = inspect.signature(rule.mask)

    # if len(sig.parameters) == 1:
    #     return rule.mask(df)
    # else:
    #     if classifier is None:
    #         raise ValueError(f'Must have a classifier dict!')
    #     return rule.mask(df, classifier)
    logger.warning('FIXME: Clean up this code. 2026-03-25 20:42')
    return rule.mask(df)


def run_validation(sheet: "Sheet",
                   rules: list[ValidationRule],
                   fixes: list[FixRule] | None = None,
                   strict: bool = True,
                   classifier: dict | None = None) -> None:
    """Apply the rules and report to the user on
    data input problems for a worksheet.

    :param sheet: worksheet
    :param rules: list of rules to apply
    :param fixes: list of data fixes to apply.
    :param strict: if True halt the program.
    :returns: N/A

    """

    df = sheet.df

    # Apply fixes
    if fixes:
        for fix in fixes:
            mask = fix.mask(df)
            if mask.any():
                fix.apply(df, mask)
                if fix.message:
                    logger.warning(fix.message)

    error_dfs = []
    warning_dfs = []

    for rule in rules:
        mask = rule.mask(df)
        # mask = rule_mask(rule, df, classifier)  #rule.mask(df)
        if not mask.any():
            continue

        df_issue = df.loc[mask, rule.report_cols].copy()
        df_issue["error_id"] = rule.id
        df_issue[Col.ISSUE] = rule.issue

        if rule.severity == Severity.ERROR or strict:
            error_dfs.append(df_issue)
        else:
            warning_dfs.append(df_issue)

    # ==============================================================
    # --- Handle warnings ---
    if warning_dfs:
        df_warn = pd.concat(warning_dfs, ignore_index=True)
        table_str, _ = issue_table(df_warn)
        logger.warning("Warnings found:\n" + table_str)

    # ==============================================================
    # --- Handle errors ---
    if error_dfs:
        df_errors = pd.concat(error_dfs, ignore_index=True)

        ordered_cols = [
            col for col in sheet.df.columns if col in df_errors.columns
        ]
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
