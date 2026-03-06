from ..utils import FleetType
from .canonical import Col

from enum import Enum, auto


# These have Handicap versions and Scratch versions:
class SemanticCol(Enum):
    RACE_DISCARD = auto()
    NET_POINTS = auto()
    TOTAL_POINTS = auto()
    TEAM_POINTS = auto()
    RACE_PLACE = auto()
    RACE_POINTS = auto()
    CORRECTED_RACE_POINTS = auto()
    COMPACT_RACE_POINTS = auto()
    PROGRESSIVE_POINTS = auto()


SEMANTIC_TO_CANONICAL_COL: dict[SemanticCol, dict[FleetType, Col]] = {
    SemanticCol.RACE_DISCARD: {
        FleetType.SCRATCH: Col.RACE_DISCARD,
        FleetType.HANDICAP: Col.HANDICAP_RACE_DISCARD,
    },
    SemanticCol.NET_POINTS: {
        FleetType.SCRATCH: Col.NET_POINTS,
        FleetType.HANDICAP: Col.HANDICAP_NET_POINTS,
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
        FleetType.SCRATCH: Col.RACE_PLACE,
        FleetType.HANDICAP: Col.HANDICAP_RACE_PLACE,
    },
    SemanticCol.RACE_POINTS: {
        FleetType.SCRATCH: Col.RACE_POINTS,
        FleetType.HANDICAP: Col.HANDICAP_RACE_POINTS,
    },
    SemanticCol.CORRECTED_RACE_POINTS: {
        FleetType.SCRATCH: Col.CORRECTED_RACE_POINTS,
        FleetType.HANDICAP: Col.HANDICAP_CORRECTED_RACE_POINTS,
    },
    SemanticCol.COMPACT_RACE_POINTS: {
        FleetType.SCRATCH: Col.COMPACT_RACE_POINTS,
        FleetType.HANDICAP: Col.HANDICAP_COMPACT_RACE_POINTS,
    },
    SemanticCol.PROGRESSIVE_POINTS: {
        FleetType.SCRATCH: Col.RACE_PROGRESSIVE_POINTS,
        FleetType.HANDICAP: Col.HANDICAP_PROGRESSIVE_POINTS,
    },
}


def canonical(
        col: SemanticCol | Col,
        # *,
        fleet: FleetType | None = None) -> str:
    """Get the correct canonical name for referencing DataFrame columns.
    Use this as the only interface!
    e.g. canonical(SemanticCol.DISCARD, fleet=fleet)
    OR canonical(Col.HANDICAP_DISCARD)
    :param col: column enum
    :param fleet: SCRATCH or HANDICAP
    :returns: HTML column specification.

    """
    if isinstance(col, Col):
        return col.value
    elif isinstance(col, SemanticCol) and fleet is not None:
        return SEMANTIC_TO_CANONICAL_COL[col][fleet].value
    else:
        raise ValueError(
            f'Bad or missing values. col = "{col!r}"; fleet = "{fleet}"')


def resolve_col(semantic: SemanticCol, *, fleet: FleetType) -> Col:
    """Get the correct Col for the given fleet.
    discard_col = resolve_col(SemanticCol.DISCARD fleet=FleetType.HANDICAP)
    discard_col or discard_col.value is the correct canonical name.
    The display name is HTML_COLUMN_SPECS[discard_col].label
    :param semantic: This is the generic Col
    :param fleet: 
    :returns: fleet specific Col

    """
    return SEMANTIC_TO_CANONICAL_COL[semantic][fleet]
