"""Master identifiers for column names."""
from enum import StrEnum
from typing import Literal
# from .semantic import SemanticCol, SEMANTIC_TO_CANONICAL_COL
# from ..utils import FleetType


class Col(StrEnum):
    """Unique identifiers for all column types
    NOTE: Col.BLEND_FACTOR.value to get the canonical name."""
    #
    BLEND_FACTOR = "Blend Factor"
    BOAT_NAME = "Boat Name"
    CORRECTED_ELAPSED = "Corrected Elapsed"
    COMMENT = "Comment"
    CREW = "Crew"
    CLUB = "Club"
    ELAPSED = "Elapsed"
    ELAPSED_TIME = "Elapsed Time"
    EVENT_SUBTITLE = "Subtitle"
    EVENT_TITLE = "Event Title"
    EVENT_VENUE = "Location"
    HANDICAP_NET_POINTS = "Hcp Net Points"  # Note: Handicap names in series scoring are identical with Scratch.
    HANDICAP_PROGRESSIVE_POINTS = "Handicap Progressive Points"
    HANDICAP_RACE_DISCARD = "Handicap Discard"
    HANDICAP_RACE_PERFORMANCE = "Handicap Performance"
    HANDICAP_RACE_PLACE = "Handicap Place"
    HANDICAP_RACE_POINTS = "Handicap Points"
    HANDICAP_TOTAL_POINTS = "Hcp Total Points"
    HELM = "Skipper"
    NET_POINTS = "Net Points"
    MEMBER = "Member"
    POST_RACE_HANDICAP = "Post-Race Handicap"
    POST_SERIES_HANDICAP = "Post-Series Handicap"
    PRE_RACE_HANDICAP = "Pre-Race Handicap"
    PRE_SERIES_HANDICAP = "Pre-Series Handicap"
    PRE_SERIES_HANDICAP_CONFIDENCE = "Pre-Series Handicap Confidence"
    PROGRESSIVE_POINTS = "Progressive Points"
    RACE_DISCARD = "Discard"
    RACE_PERFORMANCE = "Race Performance"
    RACE_PLACE = "Place"
    RACE_POINTS = "Points"
    RANK = "Rank"
    SAIL_NO = "Sail No"
    STATUS = "Status"
    TOTAL_POINTS = "Total Points"
    INCLUDE = "Include"
    START_TIME = "Start Time"
    START_DATE = "Start Date"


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
