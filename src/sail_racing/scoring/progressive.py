"""Schema
Doesn't know about render, e.g. openpyxl"""
from __future__ import annotations

import logging
import sys
from dataclasses import dataclass, field

import pandas as pd

#from ..utils import FleetType
from .result import ScoreResult

# from typing import Callable, Optional, Pattern, Sequence, Union

# ##############################################################
logger = logging.getLogger(__name__)
handler = logging.StreamHandler(sys.stdout)
formatter_str: str = '%(levelname)-8s:%(filename)-15s:%(lineno)4d: %(funcName)-12s: %(message)s'
formatter = logging.Formatter(formatter_str)
handler.setFormatter(formatter)
logger.addHandler(handler)
logger.setLevel(logging.DEBUG)  # DEBUG, INFO, WARNING, ERROR
# ##############################################################


@dataclass(frozen=True)
class ProgressiveScoreResult:
    n_races_included: int
    result: ScoreResult

    # def write_to_sheet(self, ws: Worksheet, start_row: int) -> int:
    #     """
    #     Write this progressive result using its special layout.
    #     Returns the next free row.
    #     """
    #     ...
