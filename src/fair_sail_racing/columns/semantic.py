"""Column names that depend on FleetType"""
from ..utils import FleetType
from .canonical import Col

from enum import Enum, auto


# These have Handicap versions and Scratch versions:
class SemanticCol(Enum):
    RACE_TIME_LAG = auto()
    RACE_TIME_GAPS = auto()
    RACE_PERFORMANCE_LAG_PCT = auto()

    RACE_DISCARD = auto()
    NET_POINTS = auto()
    TOTAL_POINTS = auto()
    TEAM_POINTS = auto()
    RACE_PLACE = auto()
    RACE_POINTS = auto()
    RACE_RANK = auto()
    SERIES_RANK = auto()
    CORRECTED_RACE_POINTS = auto()
    COMPACT_RACE_POINTS = auto()
    PROGRESSIVE_POINTS = auto()
    A81_TIE_BREAK = auto()
    A82_TIE_BREAK = auto()
    A81_SAILBOARD_TIE_BREAK = auto()
    ALL_NET_SCORES = auto()
    HANDICAP_ALL_NET_SCORES = auto()


# Mapping dictionary:
SEMANTIC_TO_CANONICAL_COL: dict[SemanticCol, dict[FleetType, Col]] = {
    SemanticCol.RACE_TIME_LAG: {
        FleetType.SCRATCH: Col.RACE_SCRATCH_TIME_LAG,
        FleetType.HANDICAP: Col.RACE_HANDICAP_TIME_LAG,
    },
    SemanticCol.RACE_TIME_GAPS: {
        FleetType.SCRATCH: Col.RACE_SCRATCH_TIME_GAPS,
        FleetType.HANDICAP: Col.RACE_HANDICAP_TIME_GAPS,
    },
    SemanticCol.RACE_PERFORMANCE_LAG_PCT: {
        FleetType.SCRATCH: Col.RACE_SCRATCH_PERFORMANCE_LAG_PCT,
        FleetType.HANDICAP: Col.RACE_HANDICAP_PERFORMANCE_LAG_PCT,
    },
    SemanticCol.RACE_DISCARD: {
        FleetType.SCRATCH: Col.RACE_SCRATCH_DISCARD,
        FleetType.HANDICAP: Col.RACE_HANDICAP_DISCARD,
    },
    SemanticCol.RACE_RANK: {
        FleetType.SCRATCH: Col.RACE_SCRATCH_RANK,
        FleetType.HANDICAP: Col.RACE_HANDICAP_RANK,
    },
    SemanticCol.SERIES_RANK: {
        FleetType.SCRATCH: Col.SERIES_SCRATCH_RANK,
        FleetType.HANDICAP: Col.SERIES_HANDICAP_RANK,
    },
    SemanticCol.NET_POINTS: {
        FleetType.SCRATCH: Col.SERIES_SCRATCH_NET_POINTS,
        FleetType.HANDICAP: Col.SERIES_HANDICAP_NET_POINTS,
    },
    SemanticCol.TOTAL_POINTS: {
        FleetType.SCRATCH: Col.TOTAL_POINTS,
        FleetType.HANDICAP: Col.HANDICAP_TOTAL_POINTS,
    },
    SemanticCol.TEAM_POINTS: {
        FleetType.SCRATCH: Col.TEAM_POINTS,
        FleetType.HANDICAP: Col.HANDICAP_TEAM_POINTS,
    },
    SemanticCol.RACE_PLACE: {
        FleetType.SCRATCH: Col.RACE_SCRATCH_PLACE,
        FleetType.HANDICAP: Col.RACE_HANDICAP_PLACE,
    },
    SemanticCol.RACE_POINTS: {
        FleetType.SCRATCH: Col.RACE_SCRATCH_POINTS,
        FleetType.HANDICAP: Col.RACE_HANDICAP_POINTS,
    },
    SemanticCol.CORRECTED_RACE_POINTS: {
        FleetType.SCRATCH: Col.RACE_SCRATCH_CORRECTED_POINTS,
        FleetType.HANDICAP: Col.RACE_HANDICAP_CORRECTED_POINTS,
    },
    SemanticCol.COMPACT_RACE_POINTS: {
        FleetType.SCRATCH: Col.RACE_SCRATCH_COMPACT_POINTS,
        FleetType.HANDICAP: Col.RACE_HANDICAP_COMPACT_POINTS,
    },
    SemanticCol.PROGRESSIVE_POINTS: {
        FleetType.SCRATCH: Col.RACE_PROGRESSIVE_POINTS,
        FleetType.HANDICAP: Col.HANDICAP_PROGRESSIVE_POINTS,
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
        FleetType.SCRATCH: Col.ALL_NET_SCORES,
        FleetType.HANDICAP: Col.HANDICAP_ALL_NET_SCORES,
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
