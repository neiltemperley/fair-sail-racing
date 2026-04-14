"""Schema
Doesn't know about render, e.g. openpyxl"""
from __future__ import annotations

from dataclasses import dataclass

import pandas as pd

#from ..utils import FleetType
from .result import ScoreResults

# ##############################################################


@dataclass(frozen=True)
class ProgressiveScoreResult:
    n_races_included: int
    result: ScoreResults

    # def write_to_sheet(self, ws: Worksheet, start_row: int) -> int:
    #     """
    #     Write this progressive result using its special layout.
    #     Returns the next free row.
    #     """
    #     ...
