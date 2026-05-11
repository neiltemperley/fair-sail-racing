import logging
import sys
from dataclasses import dataclass
from typing import Callable, Literal
from typing import Self

import numpy as np
import pandas as pd

from ..columns.semantic import SEMANTIC_TO_CANONICAL_COL, SemanticCol
from ..utils import FleetType
from .canonical import Col, Grp, ColumnKind

# ##############################################################
logger = logging.getLogger(__name__)
handler = logging.StreamHandler(sys.stdout)
formatter_str: str = '%(levelname)-8s:%(filename)-15s:%(lineno)4d: %(funcName)-12s: %(message)s'
formatter = logging.Formatter(formatter_str)
handler.setFormatter(formatter)
logger.addHandler(handler)
logger.setLevel(logging.DEBUG)  # DEBUG, INFO, WARNING, ERROR
# ##############################################################


def fmt_timedelta(x):
    """Format pandas timedelta64 type.
    e.g. Col.ELAPSED_TIME
    Usage: styler.format(fmt_td, subset=[Col.ELAPSED_TIME])
    :param x: 
    :returns: "HH:MM:SS" where hours can be >24.

    """
    if pd.isna(x):
        return ""
    total = int(x.total_seconds())
    h, rem = divmod(total, 3600)
    m, s = divmod(rem, 60)
    return f"{h:02d}:{m:02d}:{s:02d}"


# ##############################################################
TransformKey = Literal["identity", "log2pct", "log2exp", "pct"]

TRANSFORMS: dict[TransformKey, Callable] = {
    "identity": lambda x: x,
    "log2exp": np.exp,
    "log2pct": lambda x: (np.exp(x) - 1) * 100,
    "pct": lambda x: x * 100,
}


@dataclass(frozen=True, slots=True)
class ColumnRequest:
    """Request a column name with possible transformation required.
    e.g. Converting from Log to %
    This is intended to optional conver Log data to something more user-friendly.
    See also COLUMN_TRANSFORM_SPECS
    """
    col: Col
    transform_key: TransformKey = "identity"

    @classmethod
    def requests(
        cls,
        mixed_cols: list[Col | Self],
        df: pd.DataFrame | None = None,
    ) -> dict[Col, Self]:
        """Convert a mixed list of Col and ColumnRequest into ColumnRequests
        :param mixed_cols: a mix of types.
        :param df: if not None we only keep requests that match df.columns 
        :returns: an ordered dict that enables lookup by col
        """
        result = {}
        for item in mixed_cols:
            req = item if isinstance(item, cls) else cls(item)  # type: ignore
            if req.col in result:
                raise ValueError(f"Duplicate request for {req.col}!")
            if df is None or (df is not None and req.col in df.columns):
                result[req.col] = req
        return result

    # @classmethod
    # def requests_in_frame(
    #     cls,
    #     df: pd.DataFrame,
    #     mixed_cols: list[Col | Self],
    # ) -> dict[Col, Self]:
    #     """Convert a mixed list of Col and ColumnRequest into ColumnRequests
    #     :param mixed_cols: a mix of types.
    #     :returns: an ordered dict that enables lookup by col
    #     """
    #     result = {}
    #     for item in mixed_cols:
    #         req = item if isinstance(item, cls) else cls(item)  # type: ignore
    #         if req.col in result:
    #             raise ValueError(f"Duplicate request for {req.col}!")
    #         if req.col in df.columns:
    #             result[req.col] = req
    #     return result

    @classmethod
    def cols(cls, mixed_cols: list[Col | Self]) -> list[Col]:
        """Convert a mixed list of Col and ColumnRequest into Cols"""
        crs = cls.requests(mixed_cols)
        return [cr.col for cr in crs.values()]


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
    """Column names for DataFrame and HTML display.
    Specifies display and formatting of a column."""
    group: Grp  # display group name
    display_name: str = ""  # display name
    kind: ColumnKind | None = None
    fmt: str | Callable | None = None  # for display in HTML
    css_class: str | None = None  # CSS class in table for HTML CSS column decoration
    is_visible: bool = True

    def __post_init__(self):
        if isinstance(self.display_name, Col):
            self.display_name = str(self.display_name)


# ##############################################################

# ==============================================================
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
    Col.HANDICAP_POST_RACE:             ColumnSpec(Grp.RACE, "Post-Race Hcp",      kind="float",  fmt="{:.3f}", css_class="highlight_low"),
    Col.HANDICAP_PRE_RACE:              ColumnSpec(Grp.RACE, "Pre-Race Hcp",       kind="float",  fmt="{:.3f}", css_class="highlight_low"),
    Col.PERFORMANCE_RACE_HANDICAP:      ColumnSpec(Grp.RACE, "Hcp Performance",    kind="float",  fmt="{:.3f}"),
    Col.PERFORMANCE_RACE_SCRATCH:       ColumnSpec(Grp.RACE, Col.PERFORMANCE_RACE_SCRATCH, kind="float",  fmt="{:.3f}"),
    Col.PLACE_RACE_HANDICAP:            ColumnSpec(Grp.RACE, "Hcp Place",          kind="string", fmt="{}"),
    Col.PLACE_RACE_SCRATCH:             ColumnSpec(Grp.RACE, "Place",              kind="string", fmt="{}"), # place is a string e.g. DNF
    Col.POINTS_PROGRESSIVE_HANDICAP_NET: ColumnSpec(Grp.RACE, "Hcp Prog. Pts",      kind="float",  fmt="{:.1f}"),
    Col.POINTS_RACE_HANDICAP:           ColumnSpec(Grp.RACE, "Hcp Raw Points",     kind="float",  fmt="{:.1f}", css_class="highlight"),
    Col.POINTS_RACE_HANDICAP_COMPACT:   ColumnSpec(Grp.RACE, "Hcp Points",         kind="string", fmt="{}"),
    Col.POINTS_RACE_HANDICAP_ADJUSTED:  ColumnSpec(Grp.RACE, "Hcp Cor. Points",    kind="float",  fmt="{:.1f}", css_class="highlight"),
    Col.POINTS_RACE_SCRATCH:            ColumnSpec(Grp.RACE, "Raw Points",         kind="float",  fmt="{:.1f}"),
    Col.POINTS_RACE_SCRATCH_COMPACT:    ColumnSpec(Grp.RACE, "Points",             kind="string", fmt="{}"),
    Col.POINTS_RACE_SCRATCH_ADJUSTED:   ColumnSpec(Grp.RACE, "Cor. Points",        kind="float",  fmt="{:.1f}"),
    Col.POINTS_PROGRESSIVE_SCRATCH_NET: ColumnSpec(Grp.RACE, "Prog. Pts",          kind="float",  fmt="{:.1f}"),
    Col.RANK_RACE_HANDICAP:             ColumnSpec(Grp.RACE, "Hcp Rank",           kind="int",    fmt="{}", is_visible=True),
    Col.RANK_RACE_SCRATCH:              ColumnSpec(Grp.RACE, "Race Rank",          kind="int",    fmt="{}", is_visible=True),
    Col.SCORING_CODE:                   ColumnSpec(Grp.RACE, Col.SCORING_CODE,     kind="string", fmt="{}"),
    Col.SCORING_PENALTY_OR_REDRESS:     ColumnSpec(Grp.RACE, "Penalty (or Redress)", kind="float", fmt="{:.1f}"),
    Col.TIME_ELAPSED:                   ColumnSpec(Grp.RACE, "Elapsed [s]",        kind="float", fmt="{:.1f}"),
    Col.TIME_ELAPSED_HMS:               ColumnSpec(Grp.RACE, "Elpased",            kind="timedelta", fmt=fmt_timedelta),
    Col.TIME_HANDICAP:                  ColumnSpec(Grp.RACE, "Handicap Corrected Elapsed [s]", kind="float", fmt="{:.1f}"),
    Col.TIME_YARDSTICK:                 ColumnSpec(Grp.RACE, "Yardstick Corrected Elapsed [s]", kind="float", fmt="{:.1f}"),
    # --------------------------------------------------------------
    Col.SAIL_NO:                        ColumnSpec(Grp.COMPETITOR, Col.SAIL_NO,     kind="string"),
    Col.BOAT_NAME:                      ColumnSpec(Grp.COMPETITOR, Col.BOAT_NAME,   kind="string", css_class="left-align"),
    Col.HELM:                           ColumnSpec(Grp.COMPETITOR, Col.HELM,        kind="string", css_class="left-align"),
    Col.CREW:                           ColumnSpec(Grp.COMPETITOR, Col.CREW,        kind="string", css_class="left-align"),
    Col.CLUB:                           ColumnSpec(Grp.COMPETITOR, Col.CLUB,        kind="string", css_class="left-align"),
    Col.HANDICAP_PRE_SERIES:            ColumnSpec(Grp.COMPETITOR, "Pre-Series Hcp", kind="float", fmt="{:.3f}", css_class="highlight_low"),
    Col.HANDICAP_CONFIDENCE_PRE_SERIES: ColumnSpec(Grp.COMPETITOR, "Pre-Series Hcp Confidence",  kind="string", fmt="{}"),
    Col.CLASS:                          ColumnSpec(Grp.COMPETITOR, Col.CLASS,      kind="string", fmt="{}"),
    Col.YARDSTICK:                      ColumnSpec(Grp.COMPETITOR, Col.YARDSTICK,  kind="int",    fmt="{:4d}"),
    # --------------------------------------------------------------
    Col.SIGN_ON:                        ColumnSpec(Grp.SIGNATURE, Col.SIGN_ON,      kind="string", css_class="sign-on-off"),
    Col.SIGN_OFF:                       ColumnSpec(Grp.SIGNATURE, Col.SIGN_OFF,     kind="string", css_class="sign-on-off"),
    # --------------------------------------------------------------
    Col.POINTS_SERIES_SCRATCH_NET:  ColumnSpec(Grp.SERIES, "Points",               kind="float", fmt="{:.1f}", css_class="highlight"),
    Col.POINTS_SERIES_HANDICAP_NET: ColumnSpec(Grp.SERIES, "Hcp Points",           kind="float", fmt="{:.1f}", css_class="highlight"), # FIXME
    Col.RANK_SERIES_SCRATCH:        ColumnSpec(Grp.SERIES, "Rank",                 kind="int",   fmt="{}", css_class="highlight"),
    Col.RANK_SERIES_HANDICAP:       ColumnSpec(Grp.SERIES, "Hcp Rank",             kind="int",   fmt="{}", css_class="highlight"),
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
    # Col.RACE_RANDOMNESS:                   ColumnSpec(Grp.FLEET, Col.RACE_RANDOMNESS,                   kind="float", fmt="{:.4f}"),
    # Col.PERFORMANCE_FLEET_FIT_IMPROVEMENT_LOG_STD_DEV:    ColumnSpec(Grp.FLEET, Col.PERFORMANCE_FLEET_FIT_IMPROVEMENT_LOG_STD_DEV, kind="float", fmt="{:.4f}"),
    # Col.PERFORMANCE_FLEET_FIT_LUCK_LOG_STD_DEV:           ColumnSpec(Grp.FLEET, Col.PERFORMANCE_FLEET_FIT_LUCK_LOG_STD_DEV,        kind="float", fmt="{:.4f}"),
    # Col.RISK_APPETITE:                                    ColumnSpec(Grp.METRIC, Col.RISK_APPETITE,                            kind="float", fmt="{:.3f}"),
    # Col.PERFORMANCE_FIT_IMPROVEMENT_PER_RACE_LOG_STD_DEV: ColumnSpec(Grp.METRIC, Col.PERFORMANCE_FIT_IMPROVEMENT_PER_RACE_LOG_STD_DEV, kind="float", fmt="{:.4f}"),
    # Col.PERFORMANCE_FIT_IMPROVEMENT_PER_RACE_LOG:         ColumnSpec(Grp.METRIC, Col.PERFORMANCE_FIT_IMPROVEMENT_PER_RACE_LOG,         kind="float", fmt="{:.4f}"),
    # Col.PERFORMANCE_FIT_RESIDUAL_LOG_RSE:                 ColumnSpec(Grp.METRIC, Col.PERFORMANCE_FIT_RESIDUAL_LOG_RSE,         kind="float", fmt="{:.4f}"),
    # --------------------------------------------------------------
    # All-of-Fleet race statistics.
    # TODO....
    # Col.PERFORMANCE_FLEET_xxx???HANDICAP:         ColumnSpec(Grp.FLEET, Col.PERFORMANCE_xxxx,         kind="float", fmt="{:.4f}"),

}                               # yapf: disable

# ==============================================================
# Transform, display and rename specifications for transformable canonical DataFrame columns.
# These colums have various display versions:
# Keys are the canonical names that appear in non-display DataFrames.
COLUMN_TRANSFORM_SPECS: dict[Col, dict[TransformKey, ColumnSpec]] = {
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
    Col.PERFORMANCE_FIT_RESIDUAL_LOG_RSE: {#
            "identity": ColumnSpec(Grp.METRIC, "Log Perf. Residual Std Error", kind="float", fmt="{:.4f}"),
            "log2exp":  ColumnSpec(Grp.METRIC, "Perf. Residual Std Error",   kind="float", fmt="{:.4f}"),
            "log2pct":  ColumnSpec(Grp.METRIC, "Perf. Residual Std Error %", kind="float", fmt="{:.2f}"),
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


def resolve_column_spec_OLD(column_request: ColumnRequest) -> ColumnSpec:
    """Get the correct ColumnSpec for display from either
    COLUMN_SPECS or COLUMN_TRANSFORM_SPECS
    :param column_request: 
    :returns: Correct column spec.
    """
    col = column_request.col
    transform = column_request.transform_key or "identity"
    if col in COLUMN_TRANSFORM_SPECS:
        specs = COLUMN_TRANSFORM_SPECS[col]
        return specs.get(transform, specs["identity"])
    return COLUMN_SPECS[col]


def resolve_column_spec(
    col: Col,
    *,
    col_requests: dict[Col, ColumnRequest],
) -> tuple[str, ColumnSpec | None]:
    """Resolve display name and matching column spec.
    Use this to go from canonical DataFrame to a view version for display.
    :param col: canonical name to display
    :param col_requests: all columns requested for table to display
    """

    req = col_requests.get(col)
    col_spec: ColumnSpec | None = None

    if req is not None:
        transform_specs = COLUMN_TRANSFORM_SPECS.get(req.col)
        if transform_specs is not None:
            col_spec = transform_specs.get(req.transform_key)
        if col_spec is None:
            col_spec = COLUMN_SPECS.get(req.col)
    else:
        col_spec = COLUMN_SPECS.get(col)
    display_name = (col_spec.display_name if col_spec is not None else col)
    return display_name, col_spec


def html_colspec(col: SemanticCol | Col,
                 *,
                 fleet: FleetType | None = None) -> ColumnSpec:
    """Resolve a column spec. Single public entry point.
    :param col: column enum
    :param fleet: SCRATCH or HANDICAP
    :returns: HTML column specification.
    """
    if isinstance(col, SemanticCol):
        if fleet is None:
            raise ValueError(f"Fleet is required for SemanticCol. col = {col}")
        col = SEMANTIC_TO_CANONICAL_COL[col][fleet]
    return COLUMN_SPECS[col]


def html_colspecs(cols: tuple[Col | SemanticCol, ...],
                  fleet: FleetType | None = None) -> list[ColumnSpec]:
    """Get ColumnSpecs matching cols.
    :param cols: 
    :param fleet: Scratch or Handicap fleets.
    :returns: 

    """
    return [html_colspec(col, fleet=fleet) for col in cols]


def html_header(spec: ColumnSpec,
                race_no: int | None = None) -> tuple[str | None, str]:
    """df_display is multi-index.
    This gets the appropriate column tuple
    matching df_display.column
    :param spec: 
    :param race_no: 
    :returns: 

    """
    if spec.group == Grp.RACE and race_no is not None:
        return (f"R{race_no}", spec.display_name)
    return (spec.group, spec.display_name)


def rename_canonical_to_two_level_display(
    col: Col,
    col_requests: dict[Col, ColumnRequest],
) -> tuple[str, str]:
    """Create a column rename map for DataFrame.rename.

    Maps canonical column names to display names.
    Intended for use with DataFrame.rename(..., level="Field").
    Usage: df.rename( columns=rename_dict(col_specs), level="Field")

    :param specs: ColumnSpecDEPRECATED definitions
    :returns: tuple of display names for (Group, field)
    """
    _, colspec = resolve_column_spec(col, col_requests=col_requests)
    return (colspec.group.value, colspec.display_name)  # pyright: ignore


# def rename_col_request_to_display(cols: list[ColumnRequest]) -> dict[str, str]:
#     """Create a column rename map for DataFrame.rename.

#     Maps canonical column names to display names.
#     Intended for use with DataFrame.rename(..., level="Field").
#     Usage: df.rename( columns=rename_dict(col_specs), level="Field")

#     :param specs: ColumnSpecDEPRECATED definitions
#     :returns: dict mapping canonical -> display names
#     """
#     rename: dict[str, str] = {}
#     for col in cols:
#         if col.col.value in rename:
#             raise ValueError(f"Duplicate canonical name: {col.col.value!r}")
#         colspec = COLUMN_SPECS[col.col]
#         if col.transform_key == "None":
#             rename[col.col.value] = colspec.display_name
#         else:
#             rename[col.col.value] = colspec.display_name + f' {col.label}'
#     # logger.debug(f'rename \t= \n{rename}')
#     return rename


def rename_canonical_to_display_DEPRECATED(cols: list[Col]) -> dict[str, str]:
    """Create a column rename map for DataFrame.rename.

    Maps canonical column names to display names.
    Intended for use with DataFrame.rename(..., level="Field").
    Usage: df.rename( columns=rename_dict(col_specs), level="Field")

    :param specs: ColumnSpecDEPRECATED definitions
    :returns: dict mapping canonical -> display names
    """
    rename: dict[str, str] = {}
    for col in cols:
        if col.value in rename:
            raise ValueError(f"Duplicate canonical name: {col.value!r}")
        colspec = COLUMN_SPECS[col]
        rename[col.value] = colspec.display_name
    # logger.debug(f'rename \t= \n{rename}')
    return rename


def rename_labels(
        df: pd.DataFrame,
        rename_map: dict[str, str],
        axis: Literal["columns", "rows"] = "columns") -> pd.DataFrame:
    """
    Safely rename row or column labels, handling MultiIndex by only renaming the
    lowest level.
    Renaming is done as part of styling before display.

    :param df : pd.DataFrame
    :param rename_map : Mapping from old label to new label.
    :param axis : {"row", "column"} "row" to rename row labels, "column" to rename column labels.
    :returns: pd.DataFrame
    """
    labels = df.columns if axis == "columns" else df.index
    # logger.debug(f'labels \t= \n{labels}')

    # Handle MultiIndex
    if isinstance(labels, pd.MultiIndex):
        # Determine which level is the lowest (last)
        level = labels.nlevels - 1
        # Build new tuples by renaming only the lowest level
        new_tuples = [
            tuple(
                rename_map.get(l, l) if i == level else l
                for i, l in enumerate(t)) for t in labels
        ]
        # logger.debug(f'new_tuples \t= \n{new_tuples}')

        new_labels = pd.MultiIndex.from_tuples(new_tuples, names=labels.names)
        if axis == "columns":
            df.columns = new_labels
        else:
            df.index = new_labels
    else:
        # Single-level index
        mapped = labels.map(lambda x: rename_map.get(x, x))
        if axis == "columns":
            df.columns = mapped
        else:
            df.index = mapped

    return df


def check_duplicates(obj_dict: dict):
    """
    Raise an error if there are accidental duplicates in a list of objects.
    Duplicates are detected based on the combination of `group` and `display_name`.
    Usage: check_duplicates(HTML_COLUMN_SPECS)
    """
    seen = {}
    duplicates = []

    for obj in obj_dict.values():
        key = (obj.group, obj.display_name)
        if key in seen:
            duplicates.append(key)
        else:
            seen[key] = obj

    if duplicates:
        dup_str = ", ".join(f"{g}/{n}" for g, n in duplicates)
        logger.error(
            f"Duplicate entries detected in HTML_COLUMN_SPECS for (group/display_name): {dup_str}"
        )
    return
