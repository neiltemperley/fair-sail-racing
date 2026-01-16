"""Master identifiers for column names."""
from enum import StrEnum
from typing import Literal
# from .semantic import SemanticCol, SEMANTIC_TO_CANONICAL_COL
# from ..utils import FleetType


class Col(StrEnum):
    """Unique identifiers for all column types
    NOTE: Col.BLEND_FACTOR.value to get the canonical name."""
    BLEND_FACTOR = "Blend Factor"
    BOAT_NAME = "Boat Name"
    CORRECTED_ELAPSED = "Corrected Elapsed"
    DISCARD = "Discard"
    ELAPSED = "Elapsed"
    ELAPSED_TIME = "Elapsed Time"
    EVENT_SUBTITLE = "Subtitle"
    EVENT_TITLE = "Event Title"
    EVENT_VENUE = "Location"
    HANDICAP_DISCARD = "Handicap Discard"
    HANDICAP_PERFORMANCE = "Handicap Performance"
    HANDICAP_PLACE = "Handicap Place"
    HANDICAP_POINTS = "Handicap Points"
    HANDICAP_PROGRESSIVE_POINTS = "Handicap Progressive Points"
    HELM = "Skipper"
    NET_POINTS = "Net Points"
    HANDICAP_NET_POINTS = "Net Points"  # Note: Handicap names in series scoring are identical with Scratch.
    PLACE = "Place"
    POINTS = "Points"
    POST_RACE_HANDICAP = "Post-Race Handicap"
    POST_SERIES_HANDICAP = "Post-Series Handicap"
    PRE_RACE_HANDICAP = "Pre-Race Handicap"
    PROGRESSIVE_POINTS = "Progressive Points"
    RACE_PERFORMANCE = "Race Performance"
    RANK = "Rank"
    SAIL_NO = "Sail No"


# Type alias:
ColumnKey = tuple[str, str]

# Different types of pandas data.
ColumnKind = Literal[
    "float",
    "int",
    "timedelta",
    "datetime",
    "string",
    "bool",
]
