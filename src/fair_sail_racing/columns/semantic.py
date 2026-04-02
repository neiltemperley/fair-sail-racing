"""Column names that depend on FleetType"""
from ..utils import FleetType
from .canonical import Col

from enum import Enum, auto


# These have Handicap versions and Scratch versions:
class SemanticCol(Enum):
    TIME_LAG_RACE = auto()
    TIME_GAPS_RACE = auto()
    TIME_PLACING = auto()  # placings are based on this elapsed time
    RACE_PERFORMANCE_LAG_PCT = auto()

    RACE_DISCARD = auto()
    POINTS_NET = auto()
    TOTAL_POINTS = auto()
    TEAM_POINTS = auto()
    PLACE_RACE = auto()
    POINTS_RACE = auto()
    RANK_RACE = auto()
    RANK_SERIES = auto()
    POINTS_RACE_CORRECTED = auto()
    COMPACT_RACE_POINTS = auto()
    PROGRESSIVE_POINTS = auto()
    A81_TIE_BREAK = auto()
    A82_TIE_BREAK = auto()
    A81_SAILBOARD_TIE_BREAK = auto()
    ALL_NET_SCORES = auto()
    HANDICAP_ALL_NET_SCORES = auto()


# Mapping dictionary:
SEMANTIC_TO_CANONICAL_COL: dict[SemanticCol, dict[FleetType, Col]] = {
    SemanticCol.TIME_PLACING: {
        FleetType.SCRATCH: Col.TIME_YARDSTICK,
        FleetType.HANDICAP: Col.TIME_HANDICAP,
    },
    SemanticCol.TIME_LAG_RACE: {
        FleetType.SCRATCH: Col.TIME_LAG_RACE_YARDSTICK,
        FleetType.HANDICAP: Col.TIME_LAG_RACE_HANDICAP,
    },
    SemanticCol.TIME_GAPS_RACE: {
        FleetType.SCRATCH: Col.TIME_GAPS_RACE_YARDSTICK,
        FleetType.HANDICAP: Col.TIME_GAPS_RACE_HANDICAP,
    },
    SemanticCol.RACE_PERFORMANCE_LAG_PCT: {
        FleetType.SCRATCH: Col.PERFORMANCE_LAG_RACE_SCRATCH_PCT,
        FleetType.HANDICAP: Col.PERFORMANCE_LAG_RACE_HANDICAP_PCT,
    },
    SemanticCol.RACE_DISCARD: {
        FleetType.SCRATCH: Col.DISCARD_SCRATCH,
        FleetType.HANDICAP: Col.DISCARD_HANDICAP,
    },
    SemanticCol.RANK_RACE: {
        FleetType.SCRATCH: Col.RANK_RACE_SCRATCH,
        FleetType.HANDICAP: Col.RANK_RACE_HANDICAP,
    },
    SemanticCol.RANK_SERIES: {
        FleetType.SCRATCH: Col.RANK_SERIES_SCRATCH,
        FleetType.HANDICAP: Col.RANK_SERIES_HANDICAP,
    },
    SemanticCol.POINTS_NET: {
        FleetType.SCRATCH: Col.POINTS_SERIES_SCRATCH_NET,
        FleetType.HANDICAP: Col.POINTS_SERIES_HANDICAP_NET,
    },
    SemanticCol.TOTAL_POINTS: {
        FleetType.SCRATCH: Col.POINTS_SCRATCH_TOTAL,
        FleetType.HANDICAP: Col.POINTS_HANDICAP_TOTAL,
    },
    SemanticCol.TEAM_POINTS: {
        FleetType.SCRATCH: Col.POINTS_TEAM_SCRATCH,
        FleetType.HANDICAP: Col.POINTS_TEAM_HANDICAP,
    },
    SemanticCol.PLACE_RACE: {
        FleetType.SCRATCH: Col.PLACE_RACE_SCRATCH,
        FleetType.HANDICAP: Col.PLACE_RACE_HANDICAP,
    },
    SemanticCol.POINTS_RACE: {
        FleetType.SCRATCH: Col.POINTS_RACE_SCRATCH,
        FleetType.HANDICAP: Col.POINTS_RACE_HANDICAP,
    },
    SemanticCol.POINTS_RACE_CORRECTED: {
        FleetType.SCRATCH: Col.POINTS_RACE_SCRATCH_ADJUSTED,
        FleetType.HANDICAP: Col.POINTS_RACE_HANDICAP_ADJUSTED,
    },
    SemanticCol.COMPACT_RACE_POINTS: {
        FleetType.SCRATCH: Col.POINTS_RACE_SCRATCH_COMPACT,
        FleetType.HANDICAP: Col.POINTS_RACE_HANDICAP_COMPACT,
    },
    SemanticCol.PROGRESSIVE_POINTS: {
        FleetType.SCRATCH: Col.POINTS_SCRATCH_PROGRESSIVE,
        FleetType.HANDICAP: Col.POINTS_HANDICAP_PROGRESSIVE,
    },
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
    SemanticCol.ALL_NET_SCORES: {
        FleetType.SCRATCH: Col.SCORES_SCRATCH_NET_ALL,
        FleetType.HANDICAP: Col.SCORES_HANDICAP_NET_ALL,
    },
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


def canonical_OLD(semantic: SemanticCol, *, fleet: FleetType) -> Col:
    """Get the correct Col for the given fleet.
    discard_col = resolve_col(SemanticCol.DISCARD fleet=FleetType.HANDICAP)
    discard_col or discard_col.value is the correct canonical name.
    The display name is HTML_COLUMN_SPECS[discard_col].label
    :param semantic: This is the generic Col
    :param fleet: 
    :returns: fleet specific Col

    """
    return SEMANTIC_TO_CANONICAL_COL[semantic][fleet]
