"""Master identifiers for column and data names."""
from enum import StrEnum, unique
from typing import Literal


@unique
class BlendFactorConfidenceKey(StrEnum):
    """Permitted values for BLEND_FACTOR_CONFIDENCES dict keys
    Lowercase dictionary keys.  Don't capitalise these!"""
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"
    ZERO = "zero"


@unique
class Confidence(StrEnum):
    """Col.PRE_SERIES_HANDICAP_CONFIDENCE levels"""
    HIGH = "High"
    MEDIUM = "Medium"
    LOW = "Low"
    ZERO = "Zero"


@unique
class HandicapBlendingBalance(StrEnum):
    """Permitted values for Col.HANDICAP_BLENDING_BALANCE"""
    INDENTICAL = "Identical"
    RECOMMENDED = "Recommended"


@unique
class Code(StrEnum):
    """Scoring Codes"""
    DID_NOT_REGISTER = "DNR"
    HANDICAP_ESTABLISHMENT_RACE = "HER"
    # TODO Add RRS Codes


# Yardstick factor is Col.RACE_YARDSTICK_CORRECTED_ELAPSED = Col.ELAPSED_TIME * (Col.YARDSTICK / YARDSTICK_REFERENCE)
YARDSTICK_REFERENCE = 1000.
UNKNOWN_CLASS = "Unknown"


@unique
class Col(StrEnum):
    """Unique identifiers for all DataFrame column types.
    These are also the canonical column names that appear in DataFrames.
    HTML table names may be different."""
    #
    # Derived data OUTPUT column names (not inputs):
    BLEND_FACTOR = "Blend Factor"
    ELAPSED = "Elapsed"
    UNSIGNED = "Unsigned"  # True if missing sign on or off
    SERIES_HANDICAP_NET_POINTS = "Hcp Net Points"  # Note: Handicap names in series scoring are identical with Scratch.
    HANDICAP_PROGRESSIVE_POINTS = "Handicap Progressive Points"
    HANDICAP_TOTAL_POINTS = "Hcp Total Points"
    ID = "ID"
    ISSUE = "Issue"  # error reporting column.
    RACE_NO = "Race No"
    SERIES_SCRATCH_NET_POINTS = "Net Points"
    # MEMBER = "Member"
    PERFORMANCE_INCREASE = "Performance Increase"
    POST_RACE_HANDICAP = "Post-Race Handicap"
    POST_SERIES_HANDICAP = "Post-Series Handicap"
    POST_SERIES_HANDICAP_RANK = "Post-Series Handicap Rank"
    PRE_RACE_HANDICAP = "Pre-Race Handicap"
    RACE_PROGRESSIVE_POINTS = "Progressive Points"
    RACE_PERFORMANCE = "Race Performance"
    # --------------------------------------------------------------
    # Fitting Results
    LOG_RACE_PERFORMANCE = "Log Race Performance"
    LOG_CAPABILITY = "Logn Perf. Initial Capability"  # from line fit on LOG_RACE_PERFORMANCE
    LOG_IMPROVEMENT_PER_RACE = "Logn Perf. Improvement Per Race"
    IMPROVEMENT_PER_RACE_STD_DEVN = "Perf. Improvement Per Race Std Devn"
    LOG_RESIDUAL = "Logn Handicap Residual"
    RISK_APPETITE = "Risk Appetite"
    RACE_CHAOS = "Race Chaos"
    RACE_FLEET_PERFORMANCE = "Fleet Performance"  # relative to expected from straight line fits to boats
    RACE_RANDOMNESS = "Race Randomness"
    VARIANCE = "Variance"  # FIXME: what is this?
    # --------------------------------------------------------------
    # TODO: 2026-03-30 10:48. Implement.
    RACE_SCRATCH_TIME_LAG = "Time Lag"  # HH:MM:SS after winner
    RACE_SCRATCH_TIME_GAPS = "Time Gaps"  # HH:MM:SS between finishing boats
    RACE_SCRATCH_PERFORMANCE_LAG_PCT = "Performance Lag %"  # % performance behind winner
    RACE_HANDICAP_TIME_LAG = "Hcp Time Lag"  # HH:MM:SS after winner
    RACE_HANDICAP_TIME_GAPS = "Hcp Time Gaps"  # HH:MM:SS between finishing boats
    RACE_HANDICAP_PERFORMANCE_LAG_PCT = "Hcp Performance Lag %"  # % performance behind winner
    # --------------------------------------------------------------
    RACE_CORRECTED_ELAPSED_HARMONIC_MEAN = "Corrected Elapsed Harmonic Mean"
    RACE_HANDICAP_COMPACT_POINTS = "Compact Handicap Points"
    RACE_HANDICAP_CORRECTED_ELAPSED = "Corrected Elapsed"
    RACE_HANDICAP_CORRECTED_POINTS = "Corrected Handicap Points"
    RACE_HANDICAP_DISCARD = "Handicap Discard"
    RACE_HANDICAP_PERFORMANCE = "Handicap Performance"
    RACE_HANDICAP_PLACE = "Handicap Place"
    RACE_HANDICAP_POINTS = "Raw Handicap Points"
    RACE_HANDICAP_RANK = "Handicap Rank"
    RACE_SCRATCH_COMPACT_POINTS = "Compact Points"  # Combined CORRECTED_RACE_POINTS with SCORING CODE
    RACE_SCRATCH_CORRECTED_POINTS = "Corrected Scratch Points"
    RACE_SCRATCH_DISCARD = "Scratch Discard"
    RACE_SCRATCH_PLACE = "Scratch Place"
    RACE_SCRATCH_POINTS = "Raw Scratch Points"  # FIXME 2026-02-17 14:25 Raw Points
    RACE_SCRATCH_RANK = "Scratch Rank"
    RACE_YARDSTICK_CORRECTED_ELAPSED = "Yardstick Corrected Elapsed"
    SERIES_SCRATCH_RANK = "Series Rank"
    SERIES_HANDICAP_RANK = "Series Handicap Rank"
    STATUS = "Status"
    SHEET = "Sheet"
    TOTAL_POINTS = "Total Points"
    TEAM_POINTS = "Team Points"
    HANDICAP_TEAM_POINTS = "Handicap Team Points"
    NOMINAL_HER = "HER"  # True its a Handicap Establishment Race.
    FIRST_VALID_PRE_RACE_HANDICAP = "First Valid Pre-Race Handicap"  # First value after Handicap Establishment Race
    VALID_COUNT = "Valid Count"  # count of valid races
    NOMINAL_BLEND_FACTOR = "Nominal Blend Factor"  # Nominal value is same for increasing and decreasing performance.
    AVERAGING = "Averaging Handicaps"  # True when using progressive blend factors to obtain an average.
    VALID = "Valid"
    EXCEL_ROW = "_excel_row"  # Used to write back to competitors sheet.
    A81_TIE_BREAK = "A8.1 Tie Break Key: Kept Scores Best to Worst"  # tuples for sorting
    A81_SAILBOARD_TIE_BREAK = "Sailboard A8.1 Tie Break Key: Discarded Scores Best to Worst"  # tuples for sorting
    A82_TIE_BREAK = "A8.2 Tie Break Key: All Scores Last to First"  # tuples for sorting
    HANDICAP_A81_TIE_BREAK = "HcP A8.1 Tie Break Key: Kept Scores Best to Worst"  # tuples for sorting
    HANDICAP_A81_SAILBOARD_TIE_BREAK = "HcP Sailboard A8.1 Tie Break Key: Discarded Scores Best to Worst"  # tuples for sorting
    HANDICAP_A82_TIE_BREAK = "HcP A8.2 Tie Break Key: All Scores Last to First"  # tuples for sorting
    ALL_NET_SCORES = "All Net Scores"
    HANDICAP_ALL_NET_SCORES = "Hcp All Net Scores"
    # --------------------------------------------------------------
    # These are INPUT only column names (and canonical names):
    BOAT_NAME = "Boat Name"
    CLASS = "Class"
    YARDSTICK = "Yardstick"
    CLUB = "Club"
    SIGN_ON = "Sign On"
    SIGN_OFF = "Sign Off"
    COMMENT = "Comment"
    COMMENT_DISCARDS = "Comment - Discards"
    COMPETITORS = "Competitors"
    CREW = "Crew"
    DISCARDS = "Discards"
    ELAPSED_TIME = "Elapsed Time"
    EVENT_SUBTITLE = "Subtitle"
    EVENT_TITLE = "Event Title"
    EVENT_VENUE = "Venue"
    FINISH_TIME = "Finish Time"
    HANDICAP_BLENDING_BALANCE = "Handicap Blending Balance"
    HANDICAP_ESTABLISHMENT_RACES = "Handicap Establishment Races"
    HELM = "Skipper"
    PRE_SERIES_HANDICAP = "Pre-Series Handicap"
    PRE_SERIES_HANDICAP_CONFIDENCE = "Pre-Series Handicap Confidence"
    REGISTERED = "Registered"
    SAIL_NO = "Sail Number"
    RACE_NAME = "Race Name"  # e.g. MT1
    SCORING_CODE = "Scoring Code"
    SCORING_PENALTY_OR_REDRESS = "Scoring Penalty (or Redress)"
    START_DATE = "Start Date"
    START_TIME = "Start Time"
    UP_TO_INCLUDING_RACE = "Up to and including Race"
    # --------------------------------------------------------------
    # Stats
    HANDICAP_CHANGE = "Handicap Change"
    PERFORMANCE_MEAN_ABS_DEVN = "Race Performance Mean Abs Devn"
    PRE_SERIES_HANDICAP_MEAN = "Pre-Series Handicap Mean"
    PRE_SERIES_HANDICAP_STD_DEVN = "Pre-Series Handicap Std Devn"
    POST_SERIES_HANDICAP_MEAN = "Post-Series Handicap Mean"
    POST_SERIES_HANDICAP_STD_DEVN = "Post-Series Handicap Std Devn"
    # --------------------------------------------------------------
    # Grouped columns for output:
    COMPETITOR_GROUP = "Competitor"
    SERIES_GROUP = "Series"
    RACE_GROUP = "Race"  # FIXME: Not sure if needed.
    # --------------------------------------------------------------
    # Internal
    GROUP = "Group"  # multi-index parent level name
    FIELD = "Field"  # multi-index lowest level name
    GROUPING = "Grouping"  # Unique column name, e.g. Team: Club
    GROUP_TYPE = "GroupType"  # e.g. GroupType.TEAM, GroupType.DIVISION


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

# def check_duplicates(obj_dict: dict):
#     """
#     Raise an error if there are accidental duplicates in a list of objects.
#     Duplicates are detected based on the combination of `group` and `display_name`.
#     Usage: check_duplicates(HTML_COLUMN_SPECS)
#     """
#     seen = {}
#     duplicates = []

#     for obj in obj_dict.values():
#         key = (obj.group, obj.display_name)
#         if key in seen:
#             duplicates.append(key)
#         else:
#             seen[key] = obj

#     if duplicates:
#         dup_str = ", ".join(f"{g}/{n}" for g, n in duplicates)
#         logger.error(
#             f"Duplicate entries detected in HTML_COLUMN_SPECS for (group/display_name): {dup_str}"
#         )
#     return
