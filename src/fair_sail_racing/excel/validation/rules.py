# validation/rules.py

from dataclasses import dataclass
from typing import Callable
import pandas as pd
from enum import Enum, auto

from typing import Callable

Mask = Callable[["Sheet"], pd.Series]


class TimeClass(Enum):
    """Used to classify time cells.
    """
    BLANK = auto()  # pd.NA
    VALID = auto()  # timedelta or datetime
    INVALID = auto()  # Other


class Severity(Enum):
    """Failed validation severity."""
    ERROR = auto()  # report and stop
    WARNING = auto()  # continue with warning.


@dataclass
class ValidationRule:
    """Rule to validate a worksheet."""
    id: str
    mask: Mask  # Callable[[pd.DataFrame], pd.Series]
    issue: str
    report_cols: list[str]
    severity: Severity = Severity.ERROR


@dataclass
class FixRule:
    """Rule to fix a problem in a worksheet, e.g. missing data."""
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
