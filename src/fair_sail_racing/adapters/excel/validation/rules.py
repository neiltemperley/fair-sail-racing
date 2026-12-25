# Copyright (c) 2025-2026 Neil Temperley
# SPDX-License-Identifier: MIT
# See the LICENSE file in the project root for full license text.
# https://github.com/neiltemperley/fair-sail-racing

"""Rules to validate and fix worksheet data."""
from dataclasses import dataclass
from typing import Callable

import pandas as pd
from fair_sail_racing.schema import Col

from ..normalisation import Normalisation
from .validation_issues import Severity

# ##############################################################

# class Severity(Enum):
#     """Failed validation severity."""
#     ERROR = auto()  # report and stop
#     WARNING = auto()  # continue with warning.

Mask = Callable[[pd.DataFrame], pd.Series | bool]  # pyright: ignore


@dataclass
class ValidationRule:
    """Rule to validate a worksheet."""
    id: str
    # Series indicates row level issue. A single bool indicates a Sheet-level issue:
    error_mask: Mask  # masks (identifies) rows with errors
    issue: str
    report_cols: list[str]
    severity: Severity = Severity.ERROR


@dataclass
class FixRule:
    """Rule to fix a problem in a worksheet, e.g. missing data.
    e.g.
    #     FixRule(
    #         mask=lambda df: (
    #             (df[Col.PRE_SERIES_HANDICAP_CONFIDENCE] == Confidence.ZERO)
    #             & df[Col.PRE_SERIES_HANDICAP].isna()),
    #         # Trick to set a value using lambda:
    #         apply=lambda df, mask: df.loc[mask, Col.PRE_SERIES_HANDICAP
    #                                       ].__setitem__(slice(None), 1.0),
 
    """
    mask: Callable[[pd.DataFrame], pd.Series]
    apply: Callable[[pd.DataFrame, pd.Series], None]
    message: str | None = None


@dataclass
class CrossRule:
    """
    For cross validation of two worksheets, e.g. conficting or missing data.
    """
    id: str
    check: Callable[..., pd.DataFrame | None]
    issue: str
    severity: Severity = Severity.ERROR


# ##############################################################
# Rules shared by worksheets.  Apply these to raw data.


def _mask_not_yes_no(df: pd.DataFrame, col: str) -> pd.Series:
    """Mask non-empty cells that aren't Yes or No."""
    return df[col].notna() & ~df[col].map(Normalisation.is_yes_no).astype(bool)


def yes_no_rule(col: str, report_cols: list[str]) -> ValidationRule:
    """Rule for ordinary Yes/No columns, e.g. Col.IGNORE, Col.REGISTERED.
    An empty cell is not reported.
    :param col: column to check
    :param report_cols: columns to show with the issue
    """
    return ValidationRule(
        id=col + " UNRECOGNISED",
        error_mask=lambda df: _mask_not_yes_no(df, col),
        issue=f'Unrecognised "{col}".\nValue should be "Yes" or "No".',
        report_cols=report_cols,
        severity=Severity.ERROR,
    )


def handicap_exclude_rule() -> ValidationRule:
    """Rule for Col.HANDICAP_EXCLUDE.
    Separate from yes_no_rule() so its permitted values can differ.
    """
    return ValidationRule(
        id=Col.HANDICAP_EXCLUDE + " UNRECOGNISED",
        error_mask=lambda df: _mask_not_yes_no(df, Col.HANDICAP_EXCLUDE),
        issue=f'Unrecognised "{Col.HANDICAP_EXCLUDE}".\n'
        'Value should be "Yes" or "No".',
        report_cols=[Col.BOAT_NO, Col.HANDICAP_EXCLUDE],
        severity=Severity.ERROR,
    )
