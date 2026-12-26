# Copyright (c) 2025-2026 Neil Temperley
# SPDX-License-Identifier: MIT
# See the LICENSE file in the project root for full license text.
# https://github.com/neiltemperley/fair-sail-racing

"""Advise the scorer whether a result is an outlier.

This is for results marked "Check" in the Col.HANDICAP_EXCLUDE column.  It only
advises: the result counts as normal until the scorer enters "Yes".
"""
import logging

import numpy as np
import pandas as pd
from fair_sail_racing.schema import Col
from fair_sail_racing.utils import issue_table
from scipy.stats import hmean

# ##############################################################
logger = logging.getLogger(__name__)
# ##############################################################

# Typical standard deviation of handicap performance, which is 1.0 when a boat
# sails exactly to its handicap.  Measured from past Tasar events once handicaps
# were established.  Used for every class until we know better.
HANDICAP_PERFORMANCE_STD_DEV = 0.035
STD_DEV_CLASS = "Tasar"

# Standard deviations from 1.0; approx. 95% confidence.
OUTLIER_CUT_OFF = 2.0

# Columns of find_outliers()
PERFORMANCE = Col.PERFORMANCE_RACE_SCRATCH  # without the checked result in its harmonic mean
STD_DEVNS = "Std Devns"  # negative is slower than expected
MINUTES_PER_HOUR_SLOWER = "Minutes per Hour Slower"
IS_OUTLIER = "Outlier"
NOT_JUDGED = "Not Judged"  # the reason, or empty

# Extra columns of the table shown to the scorer
HANDICAP_CHANGE = "Handicap Change"
RESULT = "RESULT"


def find_outliers(df_races: pd.DataFrame) -> pd.DataFrame:
    """Compare the handicap performance of each result marked Col.HANDICAP_CHECK
    with the expected value of 1.0.

    The checked result is left out of its race's harmonic mean, otherwise it
    would partly hide itself.

    :param df_races: races with handicaps and performances calculated
    :returns: one row per checked result with a finishing time.  Validation has
    already warned about the others.
    """
    s_time = df_races[Col.TIME_YARDSTICK_HANDICAP_POST_REDRESS]
    mask_used = s_time.notna() & ~df_races[Col.HANDICAP_EXCLUDE]
    # Boats that aren't registered have no times for handicapping:
    mask_visitor = (s_time.isna() & df_races[Col.TIME_ELAPSED_RAW].notna()
                    & df_races[Col.REGISTERED].ne(True))
    rows = []
    for idx in df_races.index[df_races[Col.HANDICAP_CHECK]
                              & (mask_used | mask_visitor)]:
        row = df_races.loc[idx]
        s_other_times = df_races.loc[
            mask_used & (df_races.index != idx)
            & df_races[Col.RACE_NO].eq(row[Col.RACE_NO]),
            Col.TIME_PLACING_HANDICAP].dropna()

        not_judged = ""
        performance = handicap_performance = np.nan
        if mask_visitor[idx]:
            not_judged = (f'"{Col.REGISTERED}" isn\'t Yes for this boat, so its '
                          "results aren't used for handicapping")
        elif s_other_times.empty:
            not_judged = "there are no other boats in this race to compare with"
        elif row[Col.NOMINAL_BLEND_FACTOR] >= 1:
            # The result replaces the handicap, so there is no expected value.
            not_judged = ("this is the first result for a boat with Zero "
                          "confidence in its handicap")
        else:
            performance = hmean(s_other_times) / s_time[idx]
            handicap_performance = performance / row[Col.HANDICAP_PRE_RACE]

        std_devns = (handicap_performance - 1) / HANDICAP_PERFORMANCE_STD_DEV
        rows.append({
            Col.SHEET: row[Col.SHEET],
            Col.RACE_NO: row[Col.RACE_NO],
            Col.EXCEL_ROW_NO: row[Col.EXCEL_ROW_NO],
            Col.BOAT_NO: row[Col.BOAT_NO],
            Col.CLASS: row.get(Col.CLASS),
            Col.NOMINAL_HER: row[Col.NOMINAL_HER],
            Col.HANDICAP_PRE_RACE: row[Col.HANDICAP_PRE_RACE],
            Col.HANDICAP_POST_RACE: row[Col.HANDICAP_POST_RACE],
            PERFORMANCE: performance,
            STD_DEVNS: std_devns,
            MINUTES_PER_HOUR_SLOWER: 60 * (1 / handicap_performance - 1),
            IS_OUTLIER: abs(std_devns) > OUTLIER_CUT_OFF,
            NOT_JUDGED: not_judged,
        })
    return pd.DataFrame(rows)


def _minutes(value: float) -> str:
    n = round(abs(value))
    if n == 0:
        return "less than a minute"
    return f"about {n} minute{'s' if n > 1 else ''}"


def _issue(row: pd.Series) -> str:
    """Advice for one row of find_outliers(), without statistical terms."""
    if row[NOT_JUDGED]:
        return f"Can't be checked: {row[NOT_JUDGED]}."
    minutes = row[MINUTES_PER_HOUR_SLOWER]
    size = (f"{_minutes(minutes)} {'slower' if minutes > 0 else 'faster'} in an "
            "hour's race than its handicap predicts.")
    if row[IS_OUTLIER]:
        text = (f"Unusual: {size}\n"
                "First check that its time is recorded correctly. If there was a "
                "cause, such as gear failure, consider entering Yes. "
                "Otherwise enter No.")
    else:
        text = f"Within the usual range: {size}\nEnter No."
    if row[Col.NOMINAL_HER]:
        text += ("\nIts handicap isn't established yet, so this is less certain.")
    return text


def _result(row: pd.Series) -> str:
    if row[NOT_JUDGED]:
        return "Not checked"
    return "⚠️ Unusual" if row[IS_OUTLIER] else "✅ Usual"


def report_outliers(df_races: pd.DataFrame, workbook_name: str) -> None:
    """Show the scorer a table of the results marked Col.HANDICAP_CHECK, like
    the tables of data entry issues.
    The scorer asked, so normal results are included too.
    :param df_races: races with handicaps and performances calculated
    :param workbook_name: source
    """
    df = find_outliers(df_races)
    if df.empty:
        return
    df = df.sort_values([Col.RACE_NO, Col.EXCEL_ROW_NO])

    is_judged = df[NOT_JUDGED].eq("")
    handicap_change = (df[Col.HANDICAP_PRE_RACE].map("{:.3f}".format) + " → " +
                       df[Col.HANDICAP_POST_RACE].map("{:.3f}".format))
    table_str, _ = issue_table(
        pd.DataFrame({
            Col.SHEET: df[Col.SHEET],
            Col.EXCEL_ROW_NO: df[Col.EXCEL_ROW_NO],
            Col.BOAT_NO: df[Col.BOAT_NO],
            PERFORMANCE: df[PERFORMANCE].map("{:.3f}".format).where(is_judged, ""),
            HANDICAP_CHANGE: handicap_change.where(is_judged, ""),
            Col.ISSUE: df.apply(_issue, axis=1),
            RESULT: df.apply(_result, axis=1),
        }), text_cols=(PERFORMANCE,))
    notes = []
    if is_judged.any():
        notes.append("Boats normally vary by "
                     f"{_minutes(60 * HANDICAP_PERFORMANCE_STD_DEV)} in an hour's race.")
    classes = df.loc[is_judged, Col.CLASS].astype("string").str.strip()
    if classes.str.lower().ne(STD_DEV_CLASS.lower()).fillna(True).any():
        notes.append(f"This was measured for {STD_DEV_CLASS}s, so it is only a "
                     "guide for other classes.")
    notes.append(f"See workbook '{workbook_name}'.")
    logger.warning(f'Results marked "Check" in column "{Col.HANDICAP_EXCLUDE}":\n'
                   f"{table_str}\n  " + "\n  ".join(notes))
