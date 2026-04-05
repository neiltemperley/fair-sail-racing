"""Schema
Doesn't know about render, e.g. openpyxl"""
from __future__ import annotations

import logging
import sys
from dataclasses import dataclass

import pandas as pd

from ..utils import FleetType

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
class ScoreResult:
    """Scores for a slice of full df_races."""
    n_races_scored: int
    df_scores: pd.DataFrame
    df_discards: pd.DataFrame
    fleet: FleetType = FleetType.SCRATCH  # OR FleetType.HANDICAP
