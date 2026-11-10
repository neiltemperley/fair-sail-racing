# Copyright (c) 2025-2026 Neil Temperley
# SPDX-License-Identifier: MIT
# See the LICENSE file in the project root for full license text.
# https://github.com/neiltemperley/fair-sail-racing

"""Column names that depend on FleetType"""
from enum import Enum, auto

from fair_sail_racing.utils import FleetType

from .canonical import Col


# These have Handicap versions and Scratch versions:
class SemanticCol(Enum):

    A81_SAILBOARD_TIE_BREAK = auto()
    A81_TIE_BREAK = auto()
    A82_TIE_BREAK = auto()
    DISCARD_RACE = auto()
    DISCARD_RACE_TEAM = auto()
    HANDICAP_ALL_NET_SCORES = auto()
    PERFORMANCE_LAG_RACE_PCT = auto()
    PLACE_RACE = auto()
    POINTS_PROGRESSIVE_NET = auto()  # series progressive net points
    POINTS_RACE = auto()
    POINTS_RACE_ADJUSTED = auto()
    POINTS_RACE_COMPACT = auto()
    POINTS_SERIES_GROSS = auto()
    POINTS_SERIES_NET = auto()
    # --------------------------------------------------------------
    POINTS_RACE_TEAM_PLACING = auto()  #  point score as a team
    POINTS_RACE_TEAM_TOTAL = auto()  # total of team member points
    POINTS_RACE_TEAM_LIST = auto()  # list of race points of team members
    POINTS_SERIES_TEAM_EOS = auto()  # list of race points of team members
    POINTS_SERIES_TEAM_EOS_NET_LIST = auto(
    )  # list of race points of team members
    POINTS_SERIES_TEAM_PLACING_GROSS = auto()  # without discards
    POINTS_SERIES_TEAM_PLACING_NET = auto()  # with discards
    POINTS_SERIES_TEAM_TOTAL_GROSS = auto()  # without discards
    POINTS_SERIES_TEAM_TOTAL_NET = auto()  # with discards
    RANK_SERIES_TEAM_EOS = auto()
    RANK_SERIES_TEAM_PLACING = auto()
    RANK_SERIES_TEAM_TOTAL = auto()
    # --------------------------------------------------------------
    RANK_RACE = auto()
    RANK_RACE_TEAM_PLACING = auto()
    RANK_SERIES = auto()
    SCORES_ALL_GROSS = auto()
    SCORES_ALL_NET = auto()
    TIME_GAPS_RACE = auto()
    TIME_LAG_RACE = auto()
    TIME_PLACING = auto()  # placings are based on this elapsed time


# Mapping dictionary:
# Semantic is the generic concept - mapped to specific scratch or handicap versions.
SEMANTIC_TO_CANONICAL_COL: dict[SemanticCol, dict[FleetType, Col]] = {
    SemanticCol.DISCARD_RACE: {
        FleetType.SCRATCH: Col.DISCARD_SCRATCH,
        FleetType.HANDICAP: Col.DISCARD_HANDICAP,
    },
    SemanticCol.DISCARD_RACE_TEAM: {
        FleetType.SCRATCH: Col.DISCARD_TEAM_SCRATCH,
        FleetType.HANDICAP: Col.DISCARD_TEAM_HANDICAP,
    },
    SemanticCol.TIME_PLACING: {
        FleetType.SCRATCH: Col.TIME_PLACING_SCRATCH,
        FleetType.HANDICAP: Col.TIME_PLACING_HANDICAP,
    },
    SemanticCol.TIME_LAG_RACE: {
        FleetType.SCRATCH: Col.TIME_LAG_RACE_YARDSTICK,
        FleetType.HANDICAP: Col.TIME_LAG_RACE_HANDICAP,
    },
    SemanticCol.TIME_GAPS_RACE: {
        FleetType.SCRATCH: Col.TIME_GAPS_RACE_YARDSTICK,
        FleetType.HANDICAP: Col.TIME_GAPS_RACE_HANDICAP,
    },
    SemanticCol.PERFORMANCE_LAG_RACE_PCT: {
        FleetType.SCRATCH: Col.PERFORMANCE_LAG_RACE_SCRATCH_PCT,
        FleetType.HANDICAP: Col.PERFORMANCE_LAG_RACE_HANDICAP_PCT,
    },
    SemanticCol.RANK_RACE: {
        FleetType.SCRATCH: Col.RANK_RACE_SCRATCH,
        FleetType.HANDICAP: Col.RANK_RACE_HANDICAP,
    },
    SemanticCol.RANK_RACE_TEAM_PLACING: {
        FleetType.SCRATCH: Col.RANK_RACE_TEAM_PLACING_SCRATCH,
        FleetType.HANDICAP: Col.RANK_RACE_TEAM_PLACING_HANDICAP,
    },
    SemanticCol.RANK_SERIES: {
        FleetType.SCRATCH: Col.RANK_SERIES_SCRATCH,
        FleetType.HANDICAP: Col.RANK_SERIES_HANDICAP,
    },
    # ==============================================================
    # Team Related
    # --------------------------------------------------------------
    SemanticCol.POINTS_RACE_TEAM_PLACING: {
        FleetType.SCRATCH: Col.POINTS_RACE_TEAM_PLACING_SCRATCH,
        FleetType.HANDICAP: Col.POINTS_RACE_TEAM_PLACING_HANDICAP,
    },
    SemanticCol.POINTS_RACE_TEAM_TOTAL: {
        FleetType.SCRATCH: Col.POINTS_RACE_TEAM_TOTAL_SCRATCH,
        FleetType.HANDICAP: Col.POINTS_RACE_TEAM_TOTAL_HANDICAP,
    },
    # FIXME WIP
    SemanticCol.POINTS_RACE_TEAM_LIST: {
        FleetType.SCRATCH: Col.POINTS_RACE_TEAM_SCRATCH_LIST,
        FleetType.HANDICAP: Col.POINTS_RACE_TEAM_HANDICAP_LIST,
    },
    SemanticCol.POINTS_SERIES_TEAM_EOS: {
        FleetType.SCRATCH: Col.POINTS_SERIES_TEAM_EOS_SCRATCH_NET,
        FleetType.HANDICAP: Col.POINTS_SERIES_TEAM_EOS_HANDICAP_NET,
    },
    SemanticCol.POINTS_SERIES_TEAM_EOS_NET_LIST: {
        FleetType.SCRATCH: Col.POINTS_SERIES_TEAM_EOS_SCRATCH_NET_LIST,
        FleetType.HANDICAP: Col.POINTS_SERIES_TEAM_EOS_HANDICAP_NET_LIST,
    },
    SemanticCol.RANK_SERIES_TEAM_PLACING: {
        FleetType.SCRATCH: Col.RANK_SERIES_TEAM_PLACING_SCRATCH,
        FleetType.HANDICAP: Col.RANK_SERIES_TEAM_PLACING_HANDICAP,
    },
    SemanticCol.RANK_SERIES_TEAM_EOS: {
        FleetType.SCRATCH: Col.RANK_SERIES_TEAM_EOS_SCRATCH,
        FleetType.HANDICAP: Col.RANK_SERIES_TEAM_EOS_HANDICAP,
    },
    SemanticCol.RANK_SERIES_TEAM_TOTAL: {
        FleetType.SCRATCH: Col.RANK_SERIES_TEAM_TOTAL_SCRATCH,
        FleetType.HANDICAP: Col.RANK_SERIES_TEAM_TOTAL_HANDICAP,
    },
    # ==============================================================
    SemanticCol.PLACE_RACE: {
        FleetType.SCRATCH: Col.PLACE_RACE_SCRATCH,
        FleetType.HANDICAP: Col.PLACE_RACE_HANDICAP,
    },

    # --------------------------------------------------------------
    SemanticCol.POINTS_RACE: {
        FleetType.SCRATCH: Col.POINTS_RACE_SCRATCH,
        FleetType.HANDICAP: Col.POINTS_RACE_HANDICAP,
    },
    SemanticCol.POINTS_RACE_ADJUSTED: {
        FleetType.SCRATCH: Col.POINTS_RACE_SCRATCH_ADJUSTED,
        FleetType.HANDICAP: Col.POINTS_RACE_HANDICAP_ADJUSTED,
    },
    SemanticCol.POINTS_RACE_COMPACT: {
        FleetType.SCRATCH: Col.POINTS_RACE_SCRATCH_COMPACT,
        FleetType.HANDICAP: Col.POINTS_RACE_HANDICAP_COMPACT,
    },
    # Theses are progressive and end-of-series:
    SemanticCol.POINTS_SERIES_GROSS: {
        FleetType.SCRATCH: Col.POINTS_SERIES_SCRATCH_GROSS,
        FleetType.HANDICAP: Col.POINTS_SERIES_HANDICAP_GROSS,
    },
    SemanticCol.POINTS_SERIES_NET: {
        FleetType.SCRATCH: Col.POINTS_SERIES_SCRATCH_NET,
        FleetType.HANDICAP: Col.POINTS_SERIES_HANDICAP_NET,
    },
    SemanticCol.POINTS_PROGRESSIVE_NET: {
        FleetType.SCRATCH: Col.POINTS_PROGRESSIVE_SCRATCH_NET,
        FleetType.HANDICAP: Col.POINTS_PROGRESSIVE_HANDICAP_NET,
    },
    # --------------------------------------------------------------
    SemanticCol.POINTS_SERIES_TEAM_PLACING_NET: {
        FleetType.SCRATCH: Col.POINTS_SERIES_TEAM_PLACING_SCRATCH_NET,
        FleetType.HANDICAP: Col.POINTS_SERIES_TEAM_PLACING_HANDICAP_NET,
    },
    SemanticCol.POINTS_SERIES_TEAM_PLACING_GROSS: {
        FleetType.SCRATCH: Col.POINTS_SERIES_TEAM_PLACING_SCRATCH_GROSS,
        FleetType.HANDICAP: Col.POINTS_SERIES_TEAM_PLACING_HANDICAP_GROSS,
    },
    SemanticCol.POINTS_SERIES_TEAM_TOTAL_NET: {
        FleetType.SCRATCH: Col.POINTS_SERIES_TEAM_TOTAL_SCRATCH_NET,
        FleetType.HANDICAP: Col.POINTS_SERIES_TEAM_TOTAL_HANDICAP_NET,
    },
    SemanticCol.POINTS_SERIES_TEAM_TOTAL_GROSS: {
        FleetType.SCRATCH: Col.POINTS_SERIES_TEAM_TOTAL_SCRATCH_GROSS,
        FleetType.HANDICAP: Col.POINTS_SERIES_TEAM_TOTAL_HANDICAP_GROSS,
    },
    # --------------------------------------------------------------
    SemanticCol.A81_TIE_BREAK: {
        FleetType.SCRATCH: Col.A81_TIE_BREAK,
        FleetType.HANDICAP: Col.HANDICAP_A81_TIE_BREAK,
    },
    SemanticCol.A82_TIE_BREAK: {
        FleetType.SCRATCH: Col.A82_TIE_BREAK,
        FleetType.HANDICAP: Col.HANDICAP_A82_TIE_BREAK,
    },
    SemanticCol.A81_SAILBOARD_TIE_BREAK: {
        FleetType.SCRATCH: Col.A81_SAILBOARD_TIE_BREAK,
        FleetType.HANDICAP: Col.HANDICAP_A81_SAILBOARD_TIE_BREAK,
    },
    SemanticCol.SCORES_ALL_GROSS: {
        FleetType.SCRATCH: Col.SCORES_SCRATCH_ALL_GROSS,
        FleetType.HANDICAP: Col.SCORES_HANDICAP_ALL_GROSS,
    },
    SemanticCol.SCORES_ALL_NET: {
        FleetType.SCRATCH: Col.SCORES_SCRATCH_ALL_NET,
        FleetType.HANDICAP: Col.SCORES_HANDICAP_ALL_NET,
    },
    # --------------------------------------------------------------
}


def canonical(
        col: SemanticCol | Col,
        # *,
        fleet: FleetType | None = None) -> Col:
    """Get the correct canonical name for referencing DataFrame columns.
    e.g. canonical(SemanticCol.DISCARD, fleet=fleet)
    OR canonical(Col.HANDICAP_DISCARD)
    :param col: column enum
    :param fleet: FleetType.SCRATCH or FleetType.HANDICAP
    :returns: correct column name

    """
    if isinstance(col, Col):
        return col  # .value
    elif isinstance(col, SemanticCol) and fleet is not None:
        return SEMANTIC_TO_CANONICAL_COL[col][fleet]  #.value
    else:
        raise ValueError(
            f'Bad or missing values. col = "{col!r}"; fleet = "{fleet}"')
