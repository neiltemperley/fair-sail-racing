import logging
import sys
from dataclasses import dataclass
from typing import Callable, Literal, Self

import numpy as np
import pandas as pd
from fair_sail_racing.utils import FleetType

from .canonical import Col, ColumnKind, Grp, UNKNOWN
from .semantic import SEMANTIC_TO_CANONICAL_COL, SemanticCol

# ##############################################################
logger = logging.getLogger(__name__)
handler = logging.StreamHandler(sys.stdout)
formatter_str: str = '%(levelname)-8s:%(filename)-15s:%(lineno)4d: %(funcName)-12s: %(message)s'
formatter = logging.Formatter(formatter_str)
handler.setFormatter(formatter)
logger.addHandler(handler)
logger.setLevel(logging.WARNING)  # DEBUG, INFO, WARNING, ERROR
# ##############################################################


def fmt_team_points(values: list[float]) -> str:
    """Convert a list of floating point scores into a string for HTML display.
    :param values: List of scores.
    :returns: Display string.
    """
    if not values:
        logger.error("Can't have an empty list here!")
        return ""
    return "[" + ",<br>".join(f"{value:.1f}" for value in values) + "]"


def fmt_team_list(values: list[str]) -> str:
    """Convert a list of strings, e.g. Sail Nos, into a string for HTML display.
    :param values: List of strings.
    :returns: Display string.
    """
    if not values:
        logger.error("Can't have an empty list here!")
        return ""
    logger.debug("fmt_team_list: type=%s value=%r", type(values), values,) # yapf: disable
    # return "[" + ",<br>".join(values) + "]"
    return "[" + ",<br>".join(UNKNOWN if pd.isna(value) else str(value)
                              for value in values) + "]"


def fmt_timedelta(x):
    """Format pandas timedelta64 as HH:MM:SS.
    Works with a single pandas Timedelta or a Series of timedeltas.
    Hours can be >24.
    :param x: pandas Timedelta, float or Series of either
    :returns: Formatted string or Series of strings.
    """
    if isinstance(x, pd.Series):
        return x.map(fmt_timedelta)

    if pd.isna(x):
        return ""

    if isinstance(x, (int, float)):
        total = int(x)
    else:
        total = int(x.total_seconds())

    h, rem = divmod(total, 3600)
    m, s = divmod(rem, 60)
    return f"{h:02d}:{m:02d}:{s:02d}"


# ##############################################################
# Permitted keys:
TransformKey = Literal["identity", "log2pct", "log2exp", "pct", "s2hms"]

# Transform a column for display (typically of log data).
# Note: Log performance data is used for curve fitting.
# Usage: df_races[col] = TRANSFORMS[req.transform_key](df_races[col])
TRANSFORMS: dict[TransformKey, Callable] = {
    "identity": lambda x: x,  # no change
    "log2exp": np.exp,  # undo log
    "log2pct": lambda x: (np.exp(x) - 1) * 100,
    "pct": lambda x: x * 100,
    "s2hms": fmt_timedelta,
}


@dataclass(frozen=True, slots=True)
class ColumnRequest:
    """Request a column name with possible transformation required.
    e.g. Converting from Log to %
    This is intended to optionally convert Log data to something more user-friendly.
    See also COLUMN_TRANSFORM_SPECS
    """
    col: Col
    transform_key: TransformKey = "identity"  # "identity" means no transform.
    # Optional column description for table footnotes.
    description: str = None  # None means use default in ColumnSpec if available. # type: ignore

    @classmethod
    def requests(
        cls,
        mixed_cols: list[Col | Self],
        df: pd.DataFrame | None = None,
    ) -> dict[Col, Self]:
        """Convert a mixed list of Col and ColumnRequest into ColumnRequests
        Optionally check that the columns exist in DataFrame
        Permitting mixed_cols to be Cols enables shorthand data entry.
        :param mixed_cols: a mix of types.
        :param df: if not None we only keep requests that match df.columns 
        :returns: an ordered dict that enables lookup by col
        """
        result: dict[Col, Self] = {}
        for item in mixed_cols:
            # Convert any Cols to ColumnRequest with "identity" transform
            req = item if isinstance(item, cls) else cls(item)  # type: ignore
            if req.col in result:
                raise ValueError(f"Duplicate request for {req.col}!")
            if df is None or req.col in df.columns:
                result[req.col] = req
            else:
                logger.error(f'Requested column "{req.col}" not found in DataFrame!..') # yapf: disable
                logger.error(f'DataFrame columns are \t= \n{df.columns}') # yapf: disable
        return result


def col(col: Col, transform: TransformKey = "identity") -> ColumnRequest:
    """Helper to enable 
    cols = [
      Col.BLEND_FACTOR,
      col(Col.PERFORMANCE_FIT_IMPROVEMENT_PER_RACE_LOG, "pct"),
    ]
    :param col: 
    :param transform: 
    :returns: 
    """
    return ColumnRequest(col, transform)


@dataclass(slots=True)
class ColumnSpec:
    """Column specifications for DataFrame and HTML display.
    Specifies display and formatting of a column.
    """
    group: Grp  # display group name
    display_name: str = ""  # display name
    kind: ColumnKind | None = None
    fmt: str | Callable | None = None  # for display in HTML
    css_class: str | None = None  # CSS class in table for HTML CSS column decoration
    is_visible: bool = True  # hide column if False.
    description: str | None = None  # description of this column for table notes.
    is_discard_fmt: bool = False  # If True gets brackets and discard formatting.

    def __post_init__(self):
        if isinstance(self.display_name, Col):
            self.display_name = str(self.display_name)


# ##############################################################
# Display and rename specifications for each canonical DataFrame column.
# The keys are the canonical names that appear in non-display DataFrames.
COLUMN_SPECS: dict[Col, ColumnSpec] = {
    Col.EVENT_TITLE:    ColumnSpec(Grp.EVENT, "Event"),
    Col.EVENT_SUBTITLE: ColumnSpec(Grp.EVENT, Col.EVENT_SUBTITLE),
    Col.EVENT_VENUE:    ColumnSpec(Grp.EVENT, Col.EVENT_VENUE),
    # --------------------------------------------------------------
    Col.BLEND_FACTOR:                   ColumnSpec(Grp.RACE, Col.BLEND_FACTOR,     kind="float", fmt="{:.2f}"),
    Col.DISCARD_HANDICAP:               ColumnSpec(Grp.RACE, "Hcp Discard",        kind="bool", is_visible=False), # REQUIRED BUT NEVER DISPLAYED.
    Col.DISCARD_SCRATCH:                ColumnSpec(Grp.RACE, "Scratch Discard",    kind="bool", is_visible=False), # REQUIRED BUT NEVER DISPLAYED.
    Col.DISCARD_TEAM_HANDICAP:          ColumnSpec(Grp.RACE, "Team Hcp Discard",   kind="bool", is_visible=False), # REQUIRED BUT NEVER DISPLAYED.
    Col.DISCARD_TEAM_SCRATCH:           ColumnSpec(Grp.RACE, "Team Scr Discard",   kind="bool", is_visible=False), # REQUIRED BUT NEVER DISPLAYED.
    Col.FLEET:                          ColumnSpec(Grp.RACE, Col.FLEET),

    Col.HANDICAP_POST_RACE:             ColumnSpec(Grp.RACE, "Post-Race Hcp",      kind="float",  fmt="{:.3f}", css_class="highlight_low"),
    Col.HANDICAP_PRE_RACE:              ColumnSpec(Grp.RACE, "Pre-Race Hcp",       kind="float",  fmt="{:.3f}", css_class="highlight_low"),
    Col.PERFORMANCE_RACE_HANDICAP:      ColumnSpec(Grp.RACE, "Hcp Performance",    kind="float",  fmt="{:.3f}"),
    Col.PERFORMANCE_RACE_SCRATCH:       ColumnSpec(Grp.RACE, "USR Performance",    kind="float",  fmt="{:.3f}",
                                                   description="This is an experimental estimate of a \"Universal Sailor Rating\" applicable across fleets and classes. "
                                                   "Ratings are most valid when confidence in pre-series handicaps is high, and influenced by competitors with international, multi-class exposure. "
                                                   "Typically the average experienced \"mid-fleet\" racing sailor has a USR = 1.00 while a top sailor has a USR = 1.10. "
                                                   "For boats with a crew the USR is a team rating."),
    Col.PLACE_RACE_HANDICAP:            ColumnSpec(Grp.RACE, "Hcp Place",          kind="string", fmt="{}"),
    Col.PLACE_RACE_SCRATCH:             ColumnSpec(Grp.RACE, "Place",              kind="string", fmt="{}"), # place is a string e.g. DNF
    Col.POINTS_PROGRESSIVE_HANDICAP_NET: ColumnSpec(Grp.RACE, "Hcp Prog. Pts",     kind="float",  fmt="{:.1f}"),
    Col.POINTS_RACE_HANDICAP:           ColumnSpec(Grp.RACE, "Hcp Raw Points",     kind="float",  fmt="{:.1f}", css_class="highlight"),
    Col.POINTS_RACE_HANDICAP_COMPACT:   ColumnSpec(Grp.RACE, "Hcp Points",         kind="string", fmt="{}", is_discard_fmt=True),
    Col.POINTS_RACE_HANDICAP_ADJUSTED:  ColumnSpec(Grp.RACE, "Hcp Cor. Points",    kind="float",  fmt="{:.1f}", css_class="highlight"),
    Col.POINTS_RACE_SCRATCH:            ColumnSpec(Grp.RACE, "Raw Points",         kind="float",  fmt="{:.1f}"),
    Col.POINTS_RACE_SCRATCH_COMPACT:    ColumnSpec(Grp.RACE, "Points",             kind="string", fmt="{}", is_discard_fmt=True),
    Col.POINTS_RACE_SCRATCH_ADJUSTED:   ColumnSpec(Grp.RACE, "Cor. Points",        kind="float",  fmt="{:.1f}"),
    Col.POINTS_PROGRESSIVE_SCRATCH_NET: ColumnSpec(Grp.RACE, "Prog. Pts",          kind="float",  fmt="{:.1f}"),
    Col.POINTS_RACE_TEAM_TOTAL_HANDICAP: ColumnSpec(Grp.RACE, "Hcp Team Total Points", kind="float",  fmt="{:.1f}", css_class="highlight"),
    Col.POINTS_RACE_TEAM_TOTAL_SCRATCH:  ColumnSpec(Grp.RACE, "Team Total Points",     kind="float",  fmt="{:.1f}", css_class="highlight"),

    # Col.POINTS_RACE_TEAM_HANDICAP:      ColumnSpec(Grp.RACE, "Hcp Team Points",    kind="float",  fmt="{:.1f}", css_class="highlight"),
    # Col.POINTS_RACE_TEAM_SCRATCH:       ColumnSpec(Grp.RACE, "Team Points",        kind="float",  fmt="{:.1f}", css_class="highlight"),
    Col.POINTS_RACE_TEAM_HANDICAP:      ColumnSpec(Grp.RACE, "Hcp Team Points",    kind="float",  fmt="{:.1f}", css_class="highlight", is_discard_fmt=True), # FIXME Check Discard fmt = string
    Col.POINTS_RACE_TEAM_SCRATCH:       ColumnSpec(Grp.RACE, "Team Points",        kind="float",  fmt="{:.1f}", css_class="highlight", is_discard_fmt=True), # FIXME Check Discard fmt = string

    Col.POINTS_RACE_TEAM_HANDICAP_LIST: ColumnSpec(Grp.RACE, "Hcp Team Points List", kind="string",  fmt=fmt_team_points, css_class="left-align"),
    Col.POINTS_RACE_TEAM_SCRATCH_LIST:  ColumnSpec(Grp.RACE, "Team Points List",     kind="string",  fmt=fmt_team_points, css_class="left-align"),
    Col.RANK_RACE_HANDICAP:             ColumnSpec(Grp.RACE, "Hcp Rank",           kind="int",    fmt="{}", is_visible=True),
    Col.RANK_RACE_TEAM_HANDICAP:        ColumnSpec(Grp.RACE, "Hcp Rank",           kind="int",    fmt="{}", is_visible=True),
    Col.RANK_RACE_TEAM_SCRATCH:         ColumnSpec(Grp.RACE, "Race Rank",          kind="int",    fmt="{}", is_visible=True),
    Col.RANK_RACE_SCRATCH:              ColumnSpec(Grp.RACE, "Race Rank",          kind="int",    fmt="{}", is_visible=False),
    Col.RACE_NAME:                      ColumnSpec(Grp.RACE, Col.RACE_NAME,        kind="string", fmt="{}", is_visible=False), # it appears in header instead.
    Col.START_DATE:                     ColumnSpec(Grp.RACE, Col.START_DATE,       kind="string", fmt="{}"),
    Col.TIME_START_HMS:                 ColumnSpec(Grp.RACE, Col.TIME_START_HMS,   kind="string", fmt="{}"),
    Col.TIME_FINISH_HMS:                ColumnSpec(Grp.RACE, Col.TIME_FINISH_HMS,  kind="string", fmt="{}"),
    Col.SCORING_CODE:                   ColumnSpec(Grp.RACE, Col.SCORING_CODE,     kind="string", fmt="{}"),
    Col.SCORING_PENALTY_OR_REDRESS:     ColumnSpec(Grp.RACE, "Penalty (or Redress)", kind="float", fmt="{:.1f}"),
    Col.TIME_ELAPSED_RAW:               ColumnSpec(Grp.RACE, "Elapsed [s]",        kind="float", fmt="{:.1f}"),
    Col.TIME_ELAPSED_HMS:               ColumnSpec(Grp.RACE, "Elapsed [HMS]",      kind="timedelta", fmt=fmt_timedelta),
    Col.TIME_PLACING_HANDICAP:          ColumnSpec(Grp.RACE, "Hcp Corrected Elapsed [s]",       kind="float", fmt="{:.1f}"),
    Col.TIME_YARDSTICK_SCRATCH:         ColumnSpec(Grp.RACE, "Yardstick Corrected Elapsed [s]", kind="float", fmt="{:.1f}"),
   # --------------------------------------------------------------
   # Competitors and Teams:
    Col.BOAT_NAME:                      ColumnSpec(Grp.COMPETITOR, Col.BOAT_NAME,   kind="string", css_class="left-align"),
    Col.BOAT_NAMES_TEAM:                ColumnSpec(Grp.TEAM,       "Boat Names",    kind="string", fmt=fmt_team_list, css_class="left-align"),
    Col.CLUB:                           ColumnSpec(Grp.COMPETITOR, Col.CLUB,        kind="string", css_class="left-align"),
    Col.CLUBS_TEAM:                     ColumnSpec(Grp.TEAM,       "Clubs",         kind="string", fmt=fmt_team_list, css_class="left-align"),
    Col.CREW:                           ColumnSpec(Grp.COMPETITOR, Col.CREW,        kind="string", css_class="left-align"),
    Col.CREWS_TEAM:                     ColumnSpec(Grp.TEAM,       Col.CREWS_TEAM,  kind="string", fmt=fmt_team_list, css_class="left-align"),
    Col.HELM:                           ColumnSpec(Grp.COMPETITOR, Col.HELM,        kind="string", css_class="left-align"),
    Col.HELMS_TEAM:                     ColumnSpec(Grp.TEAM,       Col.HELMS_TEAM,  kind="string", fmt=fmt_team_list, css_class="left-align"),
    Col.SAIL_NO:                        ColumnSpec(Grp.COMPETITOR, Col.SAIL_NO,     kind="string"),
    Col.SAIL_NOS_TEAM:                  ColumnSpec(Grp.TEAM,       "Sail Numbers", kind="string", fmt=fmt_team_list, css_class="left-align"), # Note: the raw data is list[str] not a single string.

    Col.HANDICAP_PRE_SERIES:            ColumnSpec(Grp.COMPETITOR, "Pre-Series Hcp", kind="float",  fmt="{:.3f}", css_class="highlight_low"),
    Col.HANDICAP_CONFIDENCE_PRE_SERIES: ColumnSpec(Grp.COMPETITOR, "Pre-Series Hcp Confidence",  kind="string", fmt="{}"),
    Col.CLASS:                          ColumnSpec(Grp.COMPETITOR, Col.CLASS,      kind="string", fmt="{}"),
    Col.YARDSTICK:                      ColumnSpec(Grp.COMPETITOR, Col.YARDSTICK,  kind="float",  fmt="{:.0f}"),
    Col.TEAM_NAME:                           ColumnSpec(Grp.TEAM,       Col.TEAM_NAME,       kind="string", css_class="left-align"),
    # --------------------------------------------------------------
    Col.SIGN_ON:                        ColumnSpec(Grp.SIGNATURE, Col.SIGN_ON,      kind="string", css_class="sign-on-off"),
    Col.SIGN_OFF:                       ColumnSpec(Grp.SIGNATURE, Col.SIGN_OFF,     kind="string", css_class="sign-on-off"),
    # --------------------------------------------------------------
    Col.POINTS_SERIES_SCRATCH_GROSS:  ColumnSpec(Grp.SERIES, "Gross Points",               kind="float", fmt="{:.1f}", css_class="highlight"),
    Col.POINTS_SERIES_HANDICAP_GROSS: ColumnSpec(Grp.SERIES, "Gross Hcp Points",           kind="float", fmt="{:.1f}", css_class="highlight"),
    Col.POINTS_SERIES_SCRATCH_NET:    ColumnSpec(Grp.SERIES, "Points",               kind="float", fmt="{:.1f}", css_class="highlight"),
    Col.POINTS_SERIES_HANDICAP_NET:   ColumnSpec(Grp.SERIES, "Hcp Points",           kind="float", fmt="{:.1f}", css_class="highlight"),
    # Points based on team placings per race:
    Col.POINTS_SERIES_TEAM_SCRATCH_NET:        ColumnSpec(Grp.SERIES, "Team Points",     kind="float", fmt="{:.1f}", css_class="highlight"),
    Col.POINTS_SERIES_TEAM_HANDICAP_NET:       ColumnSpec(Grp.SERIES, "Team Hcp Points", kind="float", fmt="{:.1f}", css_class="highlight"),
    # Points based on team totals per race:
    Col.POINTS_SERIES_TEAM_TOTAL_SCRATCH_NET:  ColumnSpec(Grp.SERIES, "Team Points",     kind="float", fmt="{:.1f}", css_class="highlight"),
    Col.POINTS_SERIES_TEAM_TOTAL_HANDICAP_NET: ColumnSpec(Grp.SERIES, "Team Hcp Points", kind="float", fmt="{:.1f}", css_class="highlight"),
    #
    Col.RANK_SERIES_SCRATCH:        ColumnSpec(Grp.SERIES, "Rank",                 kind="int",   fmt="{}", css_class="highlight"),
    Col.RANK_SERIES_HANDICAP:       ColumnSpec(Grp.SERIES, "Hcp Rank",             kind="int",   fmt="{}", css_class="highlight"),
    Col.RANK_SERIES_SCRATCH_TEAM:   ColumnSpec(Grp.SERIES, "Team Rank",                kind="int",   fmt="{}", css_class="highlight"),
    Col.RANK_SERIES_HANDICAP_TEAM:  ColumnSpec(Grp.SERIES, "Team Hcp Rank",            kind="int",   fmt="{}", css_class="highlight"),
    Col.RACE_CHAOS:                 ColumnSpec(Grp.SERIES, Col.RACE_CHAOS,             kind="float", fmt="{:.3f}", css_class="highlight_low"),
    Col.PERFORMANCE_FLEET_RACE:     ColumnSpec(Grp.SERIES, Col.PERFORMANCE_FLEET_RACE, kind="float", fmt="{:.2f}", css_class="highlight_low"),
    Col.HANDICAP_POST_SERIES:       ColumnSpec(Grp.SERIES, "Post-Series Hcp",      kind="float",  fmt="{:.3f}", css_class="highlight_low"),
    Col.HANDICAP_POST_SERIES_MEAN:  ColumnSpec(Grp.SERIES, "Post-Series Hcp Mean", kind="float",  fmt="{:.3f}"),
    # --------------------------------------------------------------

    Col.PERFORMANCE_RACE_HANDICAP_MEAN:    ColumnSpec(Grp.FLEET, "Handicap Fleet Performance Mean",    kind="float", fmt="{:.4f}"),
    Col.PERFORMANCE_RACE_HANDICAP_STD_DEV: ColumnSpec(Grp.FLEET, "Handicap Fleet Performance Std Deviation", kind="float", fmt="{:.4f}"),
    Col.PERFORMANCE_RACE_SCRATCH_MEAN:     ColumnSpec(Grp.FLEET,      "Scratch Fleet Performance Mean",     kind="float", fmt="{:.4f}"),
    Col.PERFORMANCE_RACE_SCRATCH_MEAN_ABS_DEVN: ColumnSpec(Grp.FLEET, "Scratch Fleet Performance Abs. Devn", kind="float", fmt="{:.4f}"),
    Col.PERFORMANCE_RACE_SCRATCH_STD_DEV:  ColumnSpec(Grp.FLEET, "Scratch Fleet Performance Std Deviation", kind="float", fmt="{:.4f}"),
}                               # yapf: disable

# ==============================================================
# Transform, display and rename specifications for transformable canonical DataFrame columns.
# These colums have various display versions:
# Keys are the canonical names that appear in non-display DataFrames.
COLUMN_TRANSFORM_SPECS: dict[Col, dict[TransformKey, ColumnSpec]] = {
    Col.TIME_ELAPSED_RAW: {# Not stictly needed since have a Col.TIME_ELAPSED_HMS from data input.  Here for completeness.
            "identity": ColumnSpec(Grp.RACE, "Elapsed [s]",   kind="float", fmt="{:.1f}"),
            "s2hms":    ColumnSpec(Grp.RACE, "Elapsed [HMS]", kind="string"),
    },
    Col.TIME_YARDSTICK_SCRATCH: {#
            "identity": ColumnSpec(Grp.RACE, "Yardstick Corrected Elapsed [s]",   kind="float", fmt="{:.1f}"),
            "s2hms":    ColumnSpec(Grp.RACE, "Yardstick Corrected Elapsed [HMS]", kind="string"),
    },
    Col.TIME_PLACING_HANDICAP: {#
            "identity": ColumnSpec(Grp.RACE, "Hcp Corrected Elapsed [s]",   kind="float", fmt="{:.1f}"),
            "s2hms":    ColumnSpec(Grp.RACE, "Hcp Corrected Elapsed [HMS]", kind="string"),
    },

    Col.PERFORMANCE_FIT_INITIAL_CAPABILITY_LOG: {#
            "identity": ColumnSpec(Grp.METRIC, "Log Perf. Initial Capability", kind="float", fmt="{:.4f}"),
            "log2exp":  ColumnSpec(Grp.METRIC, "Perf. Initial Capability",     kind="float", fmt="{:.4f}"),
            "log2pct":  ColumnSpec(Grp.METRIC, "Perf. Initial Capability %",   kind="float", fmt="{:.2f}"),
    },
    Col.PERFORMANCE_FIT_INITIAL_CAPABILITY_LOG: {#
            "identity": ColumnSpec(Grp.METRIC, "Log Perf. Initial Capability", kind="float", fmt="{:.4f}"),
            "log2exp":  ColumnSpec(Grp.METRIC, "Perf. Initial Capability",     kind="float", fmt="{:.4f}"),
            "log2pct":  ColumnSpec(Grp.METRIC, "Perf. Initial Capability %",   kind="float", fmt="{:.2f}"),
    },
    Col.PERFORMANCE_FIT_IMPROVEMENT_PER_RACE_LOG: { #
            "identity": ColumnSpec(Grp.METRIC, "Log Perf. Improvement per Race", kind="float", fmt="{:.4f}"),
            "log2exp":  ColumnSpec(Grp.METRIC, "Perf. Improvement per Race",     kind="float", fmt="{:.4f}"),
            "log2pct":  ColumnSpec(Grp.METRIC, "Perf. Improvement Per Race %",   kind="float", fmt="{:.2f}"),
    },
    Col.PERFORMANCE_FIT_IMPROVEMENT_PER_RACE_LOG_STD_DEV: {#
            "identity": ColumnSpec(Grp.METRIC, "Log Perf. Improvement Per Race Std Devn", kind="float", fmt="{:.4f}"),
            "log2exp":  ColumnSpec(Grp.METRIC, "Perf. Improvement Per Race Std Devn",   kind="float", fmt="{:.4f}"),
            "log2pct":  ColumnSpec(Grp.METRIC, "Perf. Improvement Per Race Std Devn %", kind="float", fmt="{:.2f}"),
    },
    Col.PERFORMANCE_FIT_RESIDUAL_LOG: {#
            "identity": ColumnSpec(Grp.METRIC, "Log Perf. Residual", kind="float", fmt="{:.4f}"),
            "log2exp":  ColumnSpec(Grp.METRIC, "Perf. Residual",     kind="float", fmt="{:.4f}"),
            "log2pct":  ColumnSpec(Grp.METRIC, "Perf. Residual %",   kind="float", fmt="{:.2f}"),
    },
    Col.PERFORMANCE_FIT_RESIDUAL_LOG_VARIANCE: {#
            "identity": ColumnSpec(Grp.METRIC, "Log Perf. Residual Variance", kind="float", fmt="{:.4f}"),
            "log2exp":  ColumnSpec(Grp.METRIC, "Perf. Residual Variance",     kind="float", fmt="{:.4f}"),
            "log2pct":  ColumnSpec(Grp.METRIC, "Perf. Residual % Variance",   kind="float", fmt="{:.2f}"),
    },
    Col.PERFORMANCE_FIT_RESIDUAL_LOG_RSE: {#
            "identity": ColumnSpec(Grp.METRIC, "Log Perf. Residual Std Error", kind="float", fmt="{:.4f}"),
            "log2exp":  ColumnSpec(Grp.METRIC, "Perf. Residual Std Error",   kind="float", fmt="{:.4f}"),
            "log2pct":  ColumnSpec(Grp.METRIC, "Perf. Residual Std Error %", kind="float", fmt="{:.2f}"),
    },
    Col.PERFORMANCE_FLEET_FIT_IMPROVEMENT_LOG_STD_DEV: {#
            "identity": ColumnSpec(Grp.METRIC, "Log Perf. Fleet Improvement Std Devn", kind="float", fmt="{:.4f}"),
            "log2exp":  ColumnSpec(Grp.METRIC, "Perf. Fleet Improvement Std Devn",     kind="float", fmt="{:.4f}"),
            "log2pct":  ColumnSpec(Grp.METRIC, "Perf. Fleet Improvement Std Devn %",   kind="float", fmt="{:.2f}"),
    },
    Col.PERFORMANCE_FLEET_FIT_LUCK_LOG_STD_DEV: {#
            "identity": ColumnSpec(Grp.METRIC, "Log Fleet Luck Std Devn", kind="float", fmt="{:.4f}"),
            "log2exp":  ColumnSpec(Grp.METRIC, "Fleet Luck Std Devn",     kind="float", fmt="{:.4f}"),
            "log2pct":  ColumnSpec(Grp.METRIC, "Fleet Luck Std Devn %",   kind="float", fmt="{:.2f}"),
    },
    Col.PERFORMANCE_FLEET_SKILL_FACTION: {#
            "identity": ColumnSpec(Grp.METRIC, "Fleet Skill Fraction", kind="float", fmt="{:.4f}"),
            # "log2exp":  ColumnSpec(Grp.METRIC, "Fleet Luck Std Devn",     kind="float", fmt="{:.4f}"),
            # "log2pct":  ColumnSpec(Grp.METRIC, "Fleet Luck Std Devn %",   kind="float", fmt="{:.2f}"),
    },
    Col.RISK_APPETITE: { #
            "identity": ColumnSpec(Grp.METRIC, "Risk Appetite",   kind="float", fmt="{:.4f}"),
            "pct":      ColumnSpec(Grp.METRIC, "Risk Appetite %", kind="float", fmt="{:.2f}"),
    },
    Col.RACE_CHAOS: { #
            "identity": ColumnSpec(Grp.SERIES, "Race Chaos",   kind="float", fmt="{:.3f}", css_class="highlight_low"),
            "pct":      ColumnSpec(Grp.SERIES, "Race Chaos %", kind="float", fmt="{:.2f}", css_class="highlight_low"),
    },
    Col.RACE_RANDOMNESS: { #
            "identity": ColumnSpec(Grp.SERIES, "Race Randomness",   kind="float", fmt="{:.3f}"),
            "pct":      ColumnSpec(Grp.SERIES, "Race Randomness %", kind="float", fmt="{:.2f}"),
    },

} # yapf: disable
# ==============================================================


def get_discard_cols() -> list[Col]:
    """Get a list of columns that use discard formatting.
    :returns: list of discard colums
    """
    return [col for col, cs in COLUMN_SPECS.items() if cs.is_discard_fmt]


def resolve_column_spec(
    col: Col,
    col_requests: dict[Col, ColumnRequest] | None = None,
) -> tuple[str, ColumnSpec | None, Callable | None]:
    """Resolve display name, matching column spec, and transform function.
    Use this to map a canonical DataFrame column to its display version.
    
    This looks up COLUMN_SPECS or COLUMN_TRANSFORM_SPECS as required
    and is the preferred way to access these two dictionaries.

    It reports errors if lookups fail.
    
    :param col: Canonical column name.
    :param col_requests: Requested display columns for the table.
    :returns: tuple[display_name, column_spec, transform_function,]
        transform_function is None if no transform is required.
    """
    column_spec: ColumnSpec | None = None
    fn_transform: Callable | None = None

    req = col_requests.get(col) if col_requests else None
    spec_col = req.col if req is not None else col
    fn_transform = None

    if req is not None:
        transform_specs = COLUMN_TRANSFORM_SPECS.get(spec_col)
        if transform_specs is not None:
            column_spec = transform_specs.get(req.transform_key)
            if req.transform_key != "identity":
                fn_transform = TRANSFORMS.get(req.transform_key)
        else:
            logger.debug(
                f"Note: transform_specs is None for column \"{spec_col!r}\".")

    if req is None or column_spec is None:
        column_spec = COLUMN_SPECS.get(spec_col)
    if column_spec is None:
        raise ValueError(
            f"Missing COLUMN_SPECS column specification for column \"{spec_col!r}\"."
        )

    display_name = (column_spec.display_name
                    if column_spec is not None else col)

    # logger.debug(f'display_name \t= "{display_name}"')
    # logger.debug(f'col_spec \t= \n{pformat(col_spec)}') # yapf: disable
    # logger.debug(f'fn_transform \t= {fn_transform}') # yapf: disable
    return display_name, column_spec, fn_transform


def resolve_semantic_col(col: SemanticCol | Col,
                         *,
                         fleet: FleetType | None = None) -> Col:
    """Resolve a semantic column spec to Scratch or Handicap versions.
    Column spec. Single public entry point.
    :param col: column enum
    :param fleet: SCRATCH or HANDICAP
    :returns: HTML column specification.
    """
    if isinstance(col, SemanticCol):
        if fleet is None:
            raise ValueError(f"Fleet is required for SemanticCol. col = {col}")
        col = SEMANTIC_TO_CANONICAL_COL[col][fleet]
    return col

def check_duplicates(obj_dict: dict):
    """
    Report accidental duplicates in a list of column display names.
    Duplicates are detected based on the combination of `group` and `display_name`.
    Usage: check_duplicates(HTML_COLUMN_SPECS)
    """
    seen = {}

    for k, obj in obj_dict.items():
        key = (obj.group, obj.display_name)
        seen.setdefault(key, []).append((k, obj))

    duplicates = {
        key: entries
        for key, entries in seen.items()
        if len(entries) > 1
    }

    if duplicates:
        dup_str = "\n".join(
            f"{group}/{display_name}: \t"
            + ", \t".join(f"{k!r}" for k, _ in entries)
            for (group, display_name), entries in duplicates.items()
        )

        logger.info(
            f"\nDuplicate entries detected in HTML_COLUMN_SPECS "
            f"for (group name/display_name):\n{dup_str}\n"
            f"This is not serious if the duplicates don't appear in the same table!"
        )
    return
