# Copyright (c) 2025-2026 Neil Temperley
# SPDX-License-Identifier: MIT
# See the LICENSE file in the project root for full license text.
# https://github.com/neiltemperley/fair-sail-racing

from __future__ import annotations

import logging
import sys
from dataclasses import dataclass

import pandas as pd
from fair_sail_racing.schema import Code, Col

# ##############################################################
logger = logging.getLogger(__name__)
handler = logging.StreamHandler(sys.stdout)
formatter_str: str = '%(levelname)-8s:%(filename)-15s:%(lineno)4d: %(funcName)-12s: %(message)s'
formatter = logging.Formatter(formatter_str)
handler.setFormatter(formatter)
logger.addHandler(handler)
logger.setLevel(logging.DEBUG)  # DEBUG, INFO, WARNING, ERROR
# ##############################################################


@dataclass
class ScoreCodeScoring:
    """Functions used by CodeSpec"""

    @staticmethod
    def max_penalty_OLD(pts: float, adjustment: float, group_size: int,
                        fleet_size: int) -> float:
        """Max. penalty, e.g. for DSQ, DNS, RET etc.
        :param pts: 
        :param adjustment: 
        :param fleet_size: 
        :returns: maximum penalty

        """
        return (fleet_size + 1)

    @staticmethod
    def max_penalty(df: pd.DataFrame, pts_adjusted_col: Col,
                    scoring_code: Code) -> pd.DataFrame:
        """Set a race point score directly to the maximum penalty.
        :param df:
        :param pts_adjusted_col: result goes here
        :returns: modified df
        """
        mask = df[Col.SCORING_CODE].eq(scoring_code)
        s_max_penalty = df.loc[mask, Col.PENALTY_BASIS] + 1
        df.loc[mask, pts_adjusted_col] = s_max_penalty
        return df

    @staticmethod
    def allocate_points(df: pd.DataFrame, pts_adjusted_col: Col,
                        scoring_code: Code) -> pd.DataFrame:
        """Set a race point score directly to value in ``Col.SCORING_ADJUSTMENT``.
        Only applies when ``scoring_code`` == ``Code.POINTS_ALLOCATED``.
        Result is clamped between zero and a maximum penalty.
        :param df:
        :param pts_adjusted_col: result goes here
        :returns: modified df 
        """
        assert scoring_code == Code.POINTS_ALLOCATED.value, f"Scoring code = {scoring_code!r} should be Code.POINTS_ALLOCATED!"
        mask = df[Col.SCORING_CODE].eq(scoring_code)
        s_max_penalty = df.loc[mask, Col.PENALTY_BASIS] + 1
        df.loc[mask, pts_adjusted_col] = (
            df.loc[mask, Col.SCORING_ADJUSTMENT]  #
            .clip(lower=0, upper=s_max_penalty))
        return df

    @staticmethod
    def add_adjustment(df: pd.DataFrame, pts_adjusted_col: Col,
                       scoring_code: Code) -> pd.DataFrame:
        """Add an adjustment to pts_adjusted_col.
        Assumes pts_adjusted_col has been initialised to pts_col.
        Result is clamped between zero and a maximum penalty.
        :param df:
        :param pts_adjusted_col: adjusted result goes here
        :returns: df with scoring code adjusted points
        """
        mask = df[Col.SCORING_CODE].eq(scoring_code)
        s_max_penalty = df.loc[mask, Col.PENALTY_BASIS] + 1
        df.loc[mask, pts_adjusted_col] = (  #
            (df.loc[mask, pts_adjusted_col] +
             df.loc[mask, Col.SCORING_ADJUSTMENT])  # 
            .clip(lower=0, upper=s_max_penalty))
        return df

    @staticmethod
    def add_adjustment_OLD(pts: float, adjustment: float, group_size: int,
                           fleet_size: int) -> float:
        """Add an adjustment to a race point score.
        Result is clamped between zero and fleet_size + 1
        :param pts: 
        :param adjustment: 
        :param fleet_size: 
        :returns: adjusted points

        """
        max_pts = fleet_size + 1
        min_pts = 0
        corrected = pts + adjustment
        return max(min_pts, min(corrected, max_pts))

    @staticmethod
    def points_allocated_OLD(pts: float, adjustment: float, group_size: int,
                             fleet_size: int):
        """Return the allocated points for this competitor.
        Result is clamped below fleet_size + 1
        :param pts: 
        :param adjustment: 
        :param fleet_size: 
        :returns: adjusted points
        """
        if adjustment > (fleet_size + 1):
            logger.warning(f'Allocated points prevented from being larger than the fleet size + 1!\n'
                           f'Points allocated = {adjustment}') # yapf: disable
            adjustment = fleet_size + 1
        return adjustment
