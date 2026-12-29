# Copyright (c) 2025-2026 Neil Temperley
# SPDX-License-Identifier: MIT
# See the LICENSE file in the project root for full license text.
# https://github.com/neiltemperley/fair-sail-racing
"""Master identifiers for column and data names."""
from enum import StrEnum, unique
from typing import Literal

# To comment out sheet and column names put this char first:
COMMENT_CHAR = "#"

# Appears in team lists of members where a value isn't given.
UNKNOWN = "Unknown"  # boat name, helm, crew etc.


# TODO: Duplicate of Confidence?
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
class TeamScoring(StrEnum):
    """Permitted values for Col.HANDICAP_BLENDING_BALANCE"""
    BY_RACE = "By Race"
    OTHER = "Other"


@unique
class Code(StrEnum):
    """Scoring Codes. See also CodeSpec()"""
    # Special User Codes
    POINTS_ALLOCATED = "PTS"  # explicitly set race point score.
    DID_NOT_REGISTER = "DNR"
    HANDICAP_ESTABLISHMENT_RACE = "HER"
    HANDICAP_EXCLUDED = "HCX"
    # RRS Codes:
    BLACK_FLAG_DISQUALIFIED = "BFD"
    DID_NOT_COMPETE = "DNC"
    DID_NOT_FINISH = "DNF"
    DID_NOT_START = "DNS"
    DISCRETIONARY_PENALTY_IMPOSED = "DPI"
    DISQUALIFIED = "DSQ"
    DISQUALIFIED_NOT_EXCLUDABLE = "DNE"
    NOT_SAILED_COURSE = "NSC"
    ON_COURSE_SIDE = "OCS"
    REDRESS = "RDG"
    RETIRED = "RET"
    SCORING_PENALTY = "SCP"
    U_FLAG_DISQUALIFIED = "UFD"
    Z_FLAG_PENALTY = "ZFP"


# Yardstick factor is Col.TIME_YARDSTICK = Col.TIME_ELAPSED * (Col.YARDSTICK / YARDSTICK_REFERENCE)
YARDSTICK_REFERENCE = 1000.
UNKNOWN_CLASS = "Unknown"


@unique
class CompetitorStatus(StrEnum):
    """Competitor status values for Col.COMPETITOR_STATUS"""
    REGISTERED = "Registered"  # registered to compete
    UNREGISTERED_KNOWN = "Unregistered Known"  # unregistered but in Competitors sheet
    UNKNOWN = "Unknown"  # not in Competitors sheet (could be typo or visitor)


@unique
class Lvl(StrEnum):
    """Multi-index DataFrame column level names. NOT column heading labels."""
    GROUP = "GROUP"  # multi-index parent level name
    RACE = "RACE"
    FIELD = "FIELD"  # multi-index lowest level name


@unique
class Grp(StrEnum):
    # Column heading labels for MultiIndex presentation tables.
    # MultiIndex DataFrame Columns may be 3-level or 2-level:
    COMPETITOR = "Competitor"  # 3-level e.g. (Grp.COMPETITOR, pd.NA, "Sail No")
    RACE = "Race"  # 3-level e.g. (Grp.RACE, 1, "Elapsed Time")
    SERIES = "Series"
    TEAM = "Team"  # 3-level e.g. (Grp.TEAM, pd.NA, "Team Sail Nos")
    DIVISION = "Division"  # used in Competitor Info sheet
    FLEET = "Fleet"  # logical not display group
    EVENT = "Event"
    SIGNATURE = "Signature"  # used in Sign On/Off sheet
    METRIC = "Metric"


@unique
class Val(StrEnum):
    """Cell values."""
    DIVISION_PREFIX = "Division: "  # canonical prefix
    DIVISION_TYPE_FLEET = f"{DIVISION_PREFIX}Fleet"  # column name
    DIVISION_VALUE_ALL = "All"  # not a column name, but a value.


@unique
class Col(StrEnum):
    """Unique identifiers for all DataFrame column types.
    NOTE:
     * These are also the internal canonical column names that appear in DataFrames and diagnostic Excel workbooks.
     * SOME ARE NAMES OF INPUT FILE COLUMNS AND SHOULDN'T BE CHANGED BECAUSE THAT WILL RUIN BACK COMPATIBILITY!
     * HTML table display names may be different to these canonical names."""
    #
    # Derived data OUTPUT column names (not inputs):
    # --------------------------------------------------------------
    EXAMPLE_DIVISION_AGE = "Division: Age"  # for template only
    # --------------------------------------------------------------
    ADDED_AUTOMATICALLY = "_Added_Auto"
    COMPETITOR_STATUS = "_Competitor_Status"
    # --------------------------------------------------------------
    # For data issues reporting
    ISSUE = "ISSUE"  # error reporting column.
    SEVERITY = "SEVERITY"  # error reporting column.
    EXCEL_ROW_NO = "Row No"  # display name Used to write back to competitors sheet and report errors.
    RACES_LIST = "Race List"  # display name
    SHEETS_LIST = "Sheets List"  # display name

    # --------------------------------------------------------------
    BLEND_FACTOR = "Blend Factor"
    BLEND_FACTOR_ERROR = "Blend Factor Error"
    UNSIGNED = "Unsigned"  # True if missing sign on or off
    ID = "Competitor ID"
    IDS_TEAM = "Team IDs"
    SCORES_TEAM_NOT_COUNTED = "Team Scores Not Counted"  # dict {ID: score}
    RACE_DISPLAY_NAME = "Race Display Name"
    RACE_NO = "Race No"
    RACE_COUNT = "Race Count"
    FLEET = "Fleet"  # FleetType
    # MEMBER = "Member"
    # --------------------------------------------------------------
    # Fitting Results
    PERFORMANCE_FIT_IMPROVEMENT_PER_RACE = "Perf. Improvement Per Race"
    #
    PERFORMANCE_FLEET_FIT_IMPROVEMENT_LOG_STD_DEV = "Log Fleet Perf. Improvement Std Devn"
    PERFORMANCE_FLEET_FIT_LUCK_LOG_STD_DEV = "Log Fleet Luck Std Devn"
    PERFORMANCE_FLEET_SKILL_FACTION = "Fleet Skill Fraction"
    PERFORMANCE_FIT_INITIAL_CAPABILITY_LOG = "Log Perf. Initial Capability"  # from line fit on LOG_RACE_PERFORMANCE
    PERFORMANCE_FIT_IMPROVEMENT_PER_RACE_LOG = "Log Perf. Improvement Per Race"
    PERFORMANCE_FIT_IMPROVEMENT_PER_RACE_LOG_STD_DEV = "Log Perf. Improvement Per Race Std Devn"
    PERFORMANCE_FIT_RESIDUAL_LOG = "Log Perf. Residual"
    PERFORMANCE_FIT_RESIDUAL_LOG_RSE = "Log Perf. Residual Std Error"  # Standard Error for (Linear) Fit of Log data:
    RISK_APPETITE_PCT = "Risk Appetite %"
    RISK_APPETITE = "Risk Appetite"
    RACE_CHAOS = "Race Chaos"
    RACE_RANDOMNESS = "Race Randomness"  # scatter of boats
    PERFORMANCE_FIT_RESIDUAL_LOG_VARIANCE = "Log Perf. Fit Variance"  # Variance of (Linear) Fit of Log data
    # --------------------------------------------------------------
    # TODO: 2026-03-30 10:48. Implement.
    PERFORMANCE_LAG_RACE_SCRATCH_PCT = "Performance Lag %"  # % performance behind winner
    TIME_GAPS_RACE_HANDICAP = "Hcp Time Gaps"  # HH:MM:SS between finishing boats
    TIME_GAPS_RACE_YARDSTICK = "Yardstick Time Gaps"  # HH:MM:SS between finishing boats
    TIME_LAG_RACE_HANDICAP = "Hcp Time Lag"  # HH:MM:SS after winner
    TIME_LAG_RACE_YARDSTICK = "Yardstick Time Lag"  # HH:MM:SS after winner
    PERFORMANCE_LAG_RACE_HANDICAP_PCT = "Hcp Performance Lag %"  # % performance behind winner
    # --------------------------------------------------------------
    DISCARD_HANDICAP = "Hcp Discard"
    DISCARD_SCRATCH = "Scr Discard"
    DISCARD_TEAM_HANDICAP = "Team Hcp Discard"  # Not needed?
    DISCARD_TEAM_SCRATCH = "Team Discard"  # input column name
    DISCARDS = "Discards"
    DISCARD_ORDER = "Discard Order"  # Order of discard for a competitor in a series.
    # --------------------------------------------------------------

    HANDICAP_CONFIDENCE_PRE_SERIES = "Pre-Series Handicap Confidence"
    HANDICAP_POST_RACE = "Post-Race Handicap"
    HANDICAP_POST_RACE_MEAN = "Post-Race Handicap Mean"
    HANDICAP_POST_RACE_STD_DEV = "Post-Race Handicap Std Devn"
    HANDICAP_POST_SERIES = "Post-Series Handicap"
    HANDICAP_POST_SERIES_MEAN = "Post-Series Handicap Mean"
    HANDICAP_POST_SERIES_STD_DEVN = "Post-Series Handicap Std Devn"
    HANDICAP_PRE_RACE = "Pre-Race Handicap"
    HANDICAP_PRE_RACE_CALC_ERROR = "Pre-Race Hcp Calc Error"
    HANDICAP_PRE_RACE_ERROR = "Pre-Race Hcp Copy Error"
    HANDICAP_PRE_RACE_MEAN = "Pre-Race Handicap Mean"
    HANDICAP_PRE_RACE_STD_DEV = "Pre-Race Handicap Std Devn"
    HANDICAP_PRE_SERIES = "Pre-Series Handicap"
    HANDICAP_PRE_SERIES_MEAN = "Pre-Series Handicap Mean"
    HANDICAP_PRE_SERIES_STD_DEVN = "Pre-Series Handicap Std Devn"
    PERFORMANCE_FLEET_RACE = "Fleet Perf."  # relative to expected from straight line fits to boats
    PERFORMANCE_FLEET_RACE_PCT = "Fleet Perf. %"  # relative to expected from straight line fits to boats
    PERFORMANCE_INCREASE = "Perf. Increase"
    PERFORMANCE_RACE_HANDICAP = "Hcp Perf."
    PERFORMANCE_RACE_HANDICAP_MEAN = "Hcp Perf. Mean"
    PERFORMANCE_RACE_HANDICAP_STD_DEV = "Hcp Perf. Std Devn"
    PERFORMANCE_RACE_SCRATCH = "Race Perf."
    PERFORMANCE_RACE_SCRATCH_ERROR = "Race Perf. Error"
    PERFORMANCE_RACE_SCRATCH_LOG = "Log Race Perf."
    PERFORMANCE_RACE_SCRATCH_MEAN = "Race Perf. Mean"
    PERFORMANCE_RACE_SCRATCH_MEAN_ABS_DEVN = "Race Perf. Mean Abs Devn"
    PERFORMANCE_RACE_SCRATCH_STD_DEV = "Race Perf. Std Devn"
    PLACE_RACE_HANDICAP = "Hcp Place"  # without adjustments.
    PLACE_RACE_SCRATCH = "Scr Place"
    POINTS_PROGRESSIVE_HANDICAP_NET = "Progressive Hcp Pts"
    POINTS_PROGRESSIVE_SCRATCH_NET = "Progressive Scr Pts"
    POINTS_RACE_HANDICAP = "Raw Hcp Pts"
    POINTS_RACE_HANDICAP_ADJUSTED = "Adjusted Hcp Pts"
    POINTS_RACE_HANDICAP_COMPACT = "Compact Hcp Pts"
    POINTS_RACE_SCRATCH = "Raw Pts"
    POINTS_RACE_SCRATCH_ADJUSTED = "Adjusted Pts"
    POINTS_RACE_SCRATCH_COMPACT = "Compact Pts"  # Combined ADJUSTED_RACE_POINTS with SCORING CODE
    POINTS_SERIES_HANDICAP_GROSS = "Hcp Gross Pts"
    POINTS_SERIES_HANDICAP_NET = "Hcp Net Pts"  # Note: Handicap names in series scoring are identical with Scratch.
    POINTS_SERIES_SCRATCH_GROSS = "Gross Pts"
    POINTS_SERIES_SCRATCH_NET = "Net Pts"

    # ==============================================================
    RANK_POST_SERIES_HANDICAP = "Post-Series Handicap Rank"
    RANK_RACE_HANDICAP = "Hcp Rank"
    RANK_RACE_SCRATCH = "Scr Rank"
    RANK_SERIES_HANDICAP = "SeriesHcpRank"
    RANK_SERIES_SCRATCH = "SeriesScrRank"
    # --------------------------------------------------------------
    # RACE Time values:
    # In rare cases may get DSQ AND a TIME_ELAPSED_RAW.
    # These values preserve the suspect times:
    TIME_ELAPSED_RAW = "Scr Raw Elapsed"  # [s] raw
    TIME_YARDSTICK_SCRATCH = "Scr Yardstick Elapsed"  # [s] after yardstick correction (scratch)
    TIME_YARDSTICK_HANDICAP_POST_REDRESS = "Hcp Yardstick Elapsed Post Redress"  # [s] after Redress Correction (handicap only) yardstick correction
    #
    # Final valid times used for placing.  These are no longer suspect; if DSQ then value is NA.
    TIME_PLACING_SCRATCH = "Scr Placing Elapsed"
    TIME_PLACING_HANDICAP = "Hcp Placing Elapsed"  # [s] after yardstick, redress and handicap corrections (handicap only)
    #
    TIME_HANDICAP_HARMONIC_MEAN = "Adjusted Elapsed Harmonic Mean"
    TIME_HANDICAP_HARMONIC_MEAN_ERROR = "Adjusted Elapsed Harmonic Mean Error"
    # --------------------------------------------------------------
    STATUS = "Status"
    SHEET = "Sheet"
    NOMINAL_HER = Code.HANDICAP_ESTABLISHMENT_RACE  # True its a Handicap Establishment Race.
    FIRST_VALID_PRE_RACE_HANDICAP = "First Valid Pre-Race Handicap"  # First value after Handicap Establishment Race
    VALID_COUNT = "Valid Count"  # count of valid races
    NOMINAL_BLEND_FACTOR = "Nominal Blend Factor"  # Nominal value is same for increasing and decreasing performance.
    AVERAGING = "Averaging Handicaps"  # True when using progressive blend factors to obtain an average.
    PENALTY_BASIS = "_penalty_basis"  # df_races column max_penalty = this + 1
    #
    # VALID_PLACING_TIME NOTES:
    # Scratch:
    #   True means TIME_YARDSTICK_CORRECTED is trustworthy and may be
    #   used for placing (e.g. not DSQ). Note: Code.REDRESS affects points, not time.
    # Handicap:
    #   True means TIME_YARDSTICK_REDRESS is trustworthy and may be
    #   used for performance, handicapping and placing.
    # VALID_PLACING_TIME = "Valid Placing Time"  # True if placing can use time.
    #
    # ==============================================================
    # Tie Break data:
    A81_TIE_BREAK = "A8.1 Tie Break Key: Net Scores Best to Worst"  # tuples for sorting
    A81_SAILBOARD_TIE_BREAK = "Sailboard A8.1 Tie Break Key: Discarded Scores Best to Worst"  # tuples for sorting
    A82_TIE_BREAK = "A8.2 Tie Break Key: Gross Scores Last to First"  # tuples for sorting
    HANDICAP_A81_TIE_BREAK = "Hcp A8.1 Tie Break Key: Kept Scores Best to Worst"  # tuples for sorting
    HANDICAP_A81_SAILBOARD_TIE_BREAK = "Hcp Sailboard A8.1 Tie Break Key: Discarded Scores Best to Worst"  # tuples for sorting
    HANDICAP_A82_TIE_BREAK = "Hcp A8.2 Tie Break Key: All Scores Last to First"  # tuples for sorting
    SCORES_SCRATCH_ALL_NET = "Net Scores In Order"  # tuple list
    SCORES_HANDICAP_ALL_NET = "Hcp Net Scores In Order"
    SCORES_SCRATCH_ALL_GROSS = "Gross Scores In Order"
    SCORES_HANDICAP_ALL_GROSS = "Hcp Gross Scores In Order"
    # ++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++
    # !!! BEWARE !!!
    # These are INPUT SPREADSHEET COLUMN NAMES (and canonical names).
    # CHANGING THESE BECOMES A NEW VERSION OF THE CODE NOT COMPATIBLE WITH PAST INPUT SPREADSHEETS!
    BOAT_NAME = "Boat Name"
    BOAT_NAMES_TEAM = "Boat Names"
    CLASS = "Class"
    CLUB = "Club"
    CLUBS_TEAM = "Clubs"
    COMMENT = "Comment"
    COMMENT_DISCARDS = "Comment - Discards"
    CREW = "Crew"
    CREWS_TEAM = "Crews"
    ADDITIONAL_DISCARDS = "Additional Discards"  # Additional to HANDICAP_ESTABLISHMENT_RACES discards.
    EVENT_SUBTITLE = "Subtitle"
    EVENT_TITLE = "Event Title"
    EVENT_VENUE = "Venue"
    HANDICAP_BLENDING_BALANCE = "Handicap Blending Balance"
    HANDICAP_ESTABLISHMENT_RACES = "Handicap Establishment Races"
    HANDICAP_EXCLUDE = "Handicap Exclude"  # Yes to leave a result out of handicap calcs.
    HANDICAP_CHECK = "Handicap Check"  # Not an input column: True where HANDICAP_EXCLUDE is "Check".
    HELM = "Helm"
    HELMS_TEAM = "Helms"
    IGNORE = "Ignore"  # Yes to ignore a race entry.
    RACE_NAME = "Race Name"  # e.g. MT1. Usually an abbreviation.
    REGISTERED = "Registered"
    PARTICIPANT = "Participant"  # Unexpected competitors (not registered) and registered.
    ALIASES = "Alias Numbers"  # e.g. sail, hull, bow numbers.
    # BOAT_ID = "Boat ID"  # unique identifier for this boat/team, e.g. NTDT2872
    BOAT_NO = "Boat Number"
    DISPLAY_NO = "Display Number"  # For display in tables.
    DISPLAY_NOS_TEAM = "Team Display Numbers"
    SCORING_CODE = "Scoring Code"
    SCORING_ADJUSTMENT = "Scoring Adjustment"
    SIGN_OFF = "Sign Off"
    SIGN_ON = "Sign On"
    START_DATE = "Start Date"
    TIME_ELAPSED_HMS = "Elapsed Time"  # [HH:MM:SS timedelta] INPUT SPREADSHEET COLUMN NAME!
    TIME_FINISH_HMS = "Finish Time"  # [HH:MM:SS timedelta] INPUT SPREADSHEET COLUMN NAME!
    TIME_START_HMS = "Start Time"
    UP_TO_INCLUDING_RACE = "Up to and including Race"
    YARDSTICK = "Yardstick"
    # ++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++
    # Stats
    HANDICAP_CHANGE = "Handicap Change"
    # --------------------------------------------------------------
    DIVISION = "Div."  # e.g. Masters, Female Helm
    DIVISION_PREFIX = "Division: "  # canonical prefix
    DIVISION_TYPE_FLEET = Val.DIVISION_TYPE_FLEET.value  # f"{DIVISION_PREFIX}Fleet"  # column name
    # DIVISION_VALUE_ALL = "All"  # not a column name, but a value.
    GROUP_META_TYPE = "Meta Type"  # = Col.TEAM OR Col.DIVISION
    DIVISION_TYPE = "Div. Type"  # e.g. "Division: Age"
    GROUP_SIZE = "Grp Size"
    #
    TEAM_NAME = "Team Name"
    TEAM_PREFIX = "Team: "  # canonical prefix
    TEAM_SCORING = "Team Scoring System"
    TEAM_SIZE = "Team Size"
    N_TEAMS_PER_RACE = "No. Teams per Race"

    # ++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++
    # Team Scoring
    # --------------------------------------------------------------
    # Member scoring points within a race. For display purposes.
    # List of POINTS_RACE_xxxx for each team member.
    POINTS_RACE_TEAM_HANDICAP_LIST = "Team Member Hcp Pts: Race"
    POINTS_RACE_TEAM_SCRATCH_LIST = "Team Member Scr Pts: Race"

    # ==============================================================
    # Team Total Scoring.
    # Team race placing based on member totals.
    # Team series placing based on sum of race totals.
    # TODO Uncomment as implemented.
    # --------------------------------------------------------------
    # Race scores based on total team points per race:
    # Note: Member contributions shown in POINTS_RACE_TEAM_PLACING_xxxx_LIST
    # Sum of POINTS_RACE_TEAM_xxxx_LIST:
    POINTS_RACE_TEAM_TOTAL_HANDICAP = "Team Total Hcp Pts"  # Total member race score.
    POINTS_RACE_TEAM_TOTAL_SCRATCH = "Team Total Scr Pts"  # Total member race score.

    # Final sums of POINTS_RACE_TEAM_TOTAL_xxxx. GROSS = before discards, NET = after discards:
    POINTS_SERIES_TEAM_TOTAL_HANDICAP_GROSS = "Team Total Hcp Gross Pts"
    POINTS_SERIES_TEAM_TOTAL_HANDICAP_NET = "Team Total Hcp Net Pts"
    POINTS_SERIES_TEAM_TOTAL_SCRATCH_GROSS = "Team Total Gross Pts"
    POINTS_SERIES_TEAM_TOTAL_SCRATCH_NET = "Team Total Net Pts"

    # Tie-break and display lists of POINTS_RACE_TEAM_TOTAL_xxxx. GROSS = before discards, NET = after discards:
    # POINTS_SERIES_TEAM_TOTAL_HANDICAP_GROSS_LIST = "Team Place Hcp Gross Pts: Series"
    # POINTS_SERIES_TEAM_TOTAL_HANDICAP_NET_LIST = "Team Place Hcp Net Pts: Series"
    # POINTS_SERIES_TEAM_TOTAL_SCRATCH_GROSS_LIST = "Team Place Scr Gross Pts: Series"
    # POINTS_SERIES_TEAM_TOTAL_SCRATCH_NET_LIST = "Team Place Scr Net Pts: Series"

    # Final series ranking based on POINTS_SERIES_TEAM_TOTAL_xxxx
    RANK_SERIES_TEAM_TOTAL_HANDICAP = "Series Rank Team Total Hcp"
    RANK_SERIES_TEAM_TOTAL_SCRATCH = "Series Rank Team Total Scr"

    # ==============================================================
    # Team Placing Scoring. Team race placing based on member totals.
    # --------------------------------------------------------------
    # Race score based on RANK_RACE_TEAM_TOTAL_xxxx (not based on times).
    # Points based on team finishing positions: 1.0, 2.0 etc:
    POINTS_RACE_TEAM_PLACING_HANDICAP = "Team Place Hcp Points"
    POINTS_RACE_TEAM_PLACING_SCRATCH = "Team Place Scr Points"

    # Race ranking based on POINTS_RACE_TEAM_TOTAL_xxxx
    RANK_RACE_TEAM_PLACING_HANDICAP = "Team Hcp Rank"
    RANK_RACE_TEAM_PLACING_SCRATCH = "Team Scr Rank"
    # RANK_SERIES_SCRATCH_TEAM = "TeamSeriesScrRank"
    # --------------------------------------------------------------
    # Series:
    # Final sums of POINTS_RACE_TEAM_PLACING_xxxx. GROSS = before discards, NET = after discards:
    POINTS_SERIES_TEAM_PLACING_HANDICAP_GROSS = "Series Team Place Hcp Gross Pts"
    POINTS_SERIES_TEAM_PLACING_HANDICAP_NET = "Series Team Place Hcp Net Pts"
    POINTS_SERIES_TEAM_PLACING_SCRATCH_GROSS = "Series Team Place Scr Gross Pts"
    POINTS_SERIES_TEAM_PLACING_SCRATCH_NET = "Series Team Place Scr Net Pts"

    # Tie-break and display lists of POINTS_RACE_TEAM_PLACING_xxxx. GROSS = before discards, NET = after discards:
    # POINTS_SERIES_TEAM_PLACING_HANDICAP_GROSS_LIST = "Team Place Hcp Gross Pts: Series"
    POINTS_SERIES_TEAM_PLACING_HANDICAP_NET_LIST = "Team Place Hcp Net Pts: Series"
    # POINTS_SERIES_TEAM_PLACING_SCRATCH_GROSS_LIST = "Team Place Scr Gross Pts: Series"
    POINTS_SERIES_TEAM_PLACING_SCRATCH_NET_LIST = "Team Place Scr Net Pts: Series"

    # Final series ranking based on POINTS_SERIES_TEAM_PLACING_xxxx
    RANK_SERIES_TEAM_PLACING_HANDICAP = "Series Rank Team Place Hcp"
    RANK_SERIES_TEAM_PLACING_SCRATCH = "Series Rank Team Place Scr"

    # ==============================================================
    # Team End-Of-Series Scoring. Team series placing based on member final series scores.
    # FIXME: Use these new names!
    # --------------------------------------------------------------
    # Sum of member end-of-series final POINTS_SERIES_xxx scores:
    # FIXME: Gross not required??
    #POINTS_SERIES_TEAM_EOS_HANDICAP_GROSS = "Team End-of-Series Hcp Gross Pts"
    POINTS_SERIES_TEAM_EOS_HANDICAP_NET = "Team End-of-Series Hcp Net Pts"
    #POINTS_SERIES_TEAM_EOS_SCRATCH_GROSS = "Team End-of-Series Scr Gross Pts"
    POINTS_SERIES_TEAM_EOS_SCRATCH_NET = "Team End-of-Series Scr Net Pts"

    # Display list of member POINTS_SERIES_xxx scores:
    POINTS_SERIES_TEAM_EOS_HANDICAP_NET_LIST = "Team Hcp Net Pts: End of Series"
    POINTS_SERIES_TEAM_EOS_SCRATCH_NET_LIST = "Team Scr Net Pts: End of Series"

    # Ranking based on POINTS_SERIES_TEAM_EOS_xxxx:
    RANK_SERIES_TEAM_EOS_HANDICAP = "Rank Team End-of-Series Hcp"
    RANK_SERIES_TEAM_EOS_SCRATCH = "Rank Team End-of-Series Scr"
    # ==============================================================
    # ID Auditing
    # REGISTERED = "Is Registered"
    KNOWN_NOT_REGISTERED = "Known Not Registered"  # Found in Competitors sheet.
    RACES_FOUND_LIST = "Race Found"  # List of race numbers.
    FEW_RACES_FOUND = "Found in Few Races"  # bool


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
