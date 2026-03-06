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
    # df_races_annotated: pd.DataFrame  # has extra Discard columns
    fleet: FleetType = FleetType.SCRATCH  # OR FleetType.HANDICAP

    # def __post_init__(self):
    #     self.fleet_prefix = "Handicap " if self.fleet == FleetType.HANDICAP else ""

    # @property
    # def fleet_prefix(self):
    #     return "Handicap " if self.fleet == FleetType.HANDICAP else ""

    # def format_placings(self, df_races_slice: pd.DataFrame, points_col: str,
    #                     discard_col: str) -> pd.Series:
    #     """Format points for display, wrapping discards in parentheses.

    #     Ties can have half marks so one decimal place is required.
    #     :returns : A column result with no name NOT a full dataframe
    #     """
    #     # discard_col = f"{self.fleet_prefix}Discard"

    #     logger.warning('FIXME: Deprecate!')
    #     result = pd.Series(
    #         df_races_slice.apply(
    #             lambda row:
    #             (f"({row[points_col]:.1f})"
    #              if row[discard_col] else f"{row[points_col]:.1f}"),
    #             axis=1,
    #         ))
    #     return result
