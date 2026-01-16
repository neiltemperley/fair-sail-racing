from ..utils import FleetType
from .canonical import Col

from enum import Enum, auto


# These have Handicap versions and Scratch versions:
class SemanticCol(Enum):
    DISCARD = auto()
    NET_POINTS = auto()
    PLACE = auto()
    POINTS = auto()
    PROGRESSIVE_POINTS = auto()


SEMANTIC_TO_CANONICAL_COL: dict[SemanticCol, dict[FleetType, Col]] = {
    SemanticCol.DISCARD: {
        FleetType.SCRATCH: Col.DISCARD,
        FleetType.HANDICAP: Col.HANDICAP_DISCARD,
    },
    SemanticCol.NET_POINTS: {
        FleetType.SCRATCH: Col.NET_POINTS,
        FleetType.HANDICAP: Col.HANDICAP_NET_POINTS,
    },
    SemanticCol.PLACE: {
        FleetType.SCRATCH: Col.PLACE,
        FleetType.HANDICAP: Col.HANDICAP_PLACE,
    },
    SemanticCol.POINTS: {
        FleetType.SCRATCH: Col.POINTS,
        FleetType.HANDICAP: Col.HANDICAP_POINTS,
    },
    SemanticCol.PROGRESSIVE_POINTS: {
        FleetType.SCRATCH: Col.PROGRESSIVE_POINTS,
        FleetType.HANDICAP: Col.HANDICAP_PROGRESSIVE_POINTS,
    },
}


def canonical(col: SemanticCol | Col,
              *,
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
