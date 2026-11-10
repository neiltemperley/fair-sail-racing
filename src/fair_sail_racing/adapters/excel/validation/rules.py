# Copyright (c) 2025-2026 Neil Temperley
# SPDX-License-Identifier: MIT
# See the LICENSE file in the project root for full license text.
# https://github.com/neiltemperley/fair-sail-racing

"""Rules to validate and fix worksheet data."""
from dataclasses import dataclass
from typing import Callable

import pandas as pd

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
