import logging
import re
import sys
from dataclasses import dataclass
from typing import Callable, Literal

import numpy as np
import pandas as pd
from pandas.io.formats.style import Styler

from ..columns.semantic import SEMANTIC_TO_CANONICAL_COL, SemanticCol
from ..utils import FleetType
from .canonical import Col, ColumnKind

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


@dataclass(frozen=True)
class ColumnSpec:
    """Column names for DataFrame and HTML display."""
    group: str | None = None  # placeholder, e.g. "Race" → "R1"
    display_name: str = ""  # display name
    kind: ColumnKind | None = None
    fmt: str | Callable | None = None  # for display in HTML
    css_class: str | None = None  # CSS class in table for HTML CSS column decoration
    is_visible: bool = True


# ==============================================================
# Note: _Race gets replaced by "R1", "R2" etc.
# Column names for HTML tables with formats for style DataFrame.
# The names MUST BE UNIQUE for the table pivot to work on these names!
HTML_COLUMN_SPECS: dict[Col, ColumnSpec] = {
    Col.EVENT_SUBTITLE: ColumnSpec("Event", Col.EVENT_SUBTITLE),
    Col.EVENT_TITLE:    ColumnSpec("Event", "Event"),
    Col.EVENT_VENUE:    ColumnSpec("Event", Col.EVENT_VENUE),
    # --------------------------------------------------------------
    Col.BLEND_FACTOR:                   ColumnSpec("_Race", Col.BLEND_FACTOR,     kind="float", fmt="{:.2f}"),
    Col.ELAPSED:                        ColumnSpec("_Race", "Elapsed [s]",        kind="float", fmt="{:.1f}"),
    Col.ELAPSED_TIME:                   ColumnSpec("_Race", Col.ELAPSED_TIME,     kind="timedelta", fmt=fmt_timedelta),
    Col.HANDICAP_PROGRESSIVE_POINTS:    ColumnSpec("_Race", "Hcp Prog. Pts",      kind="float",  fmt="{:.1f}"),
    Col.RACE_HANDICAP_COMPACT_POINTS:   ColumnSpec("_Race", "Hcp Points",         kind="string", fmt="{}"),
    Col.RACE_HANDICAP_CORRECTED_ELAPSED:  ColumnSpec("_Race", "Handicap Corrected Elapsed [s]", kind="float", fmt="{:.1f}"),
    Col.RACE_HANDICAP_CORRECTED_POINTS: ColumnSpec("_Race", "Hcp Cor. Points",    kind="float",  fmt="{:.1f}", css_class="highlight"),
    Col.RACE_HANDICAP_DISCARD:          ColumnSpec("_Race", "Hcp Discard",        kind="bool", is_visible=False), # REQUIRED BUT NEVER DISPLAYED.
    Col.RACE_HANDICAP_PERFORMANCE:      ColumnSpec("_Race", "Hcp Performance",    kind="float",  fmt="{:.3f}"),
    Col.RACE_HANDICAP_PLACE:            ColumnSpec("_Race", "Hcp Place",          kind="string", fmt="{}"),
    Col.RACE_HANDICAP_POINTS:           ColumnSpec("_Race", "Hcp Raw Points",     kind="float",  fmt="{:.1f}", css_class="highlight"),
    Col.RACE_HANDICAP_RANK:             ColumnSpec("_Race", "Hcp Rank",           kind="int",    fmt="{}", is_visible=False),
    Col.RACE_PROGRESSIVE_POINTS:        ColumnSpec("_Race", "Prog. Pts",          kind="float",  fmt="{:.1f}"),
    Col.RACE_SCRATCH_COMPACT_POINTS:    ColumnSpec("_Race", "Points",             kind="string", fmt="{}"),
    Col.RACE_SCRATCH_CORRECTED_POINTS:  ColumnSpec("_Race", "Cor. Points",        kind="float",  fmt="{:.1f}"),
    Col.RACE_SCRATCH_DISCARD:           ColumnSpec("_Race", "Scratch Discard",    kind="bool", is_visible=False), # REQUIRED BUT NEVER DISPLAYED.
    Col.RACE_SCRATCH_PLACE:             ColumnSpec("_Race", "Place",              kind="string", fmt="{}"), # place is a string e.g. DNF
    Col.RACE_SCRATCH_POINTS:            ColumnSpec("_Race", "Raw Points",         kind="float",  fmt="{:.1f}"),
    Col.RACE_SCRATCH_RANK:              ColumnSpec("_Race", "Race Rank",          kind="int",    fmt="{}", is_visible=False),
    Col.RACE_YARDSTICK_CORRECTED_ELAPSED: ColumnSpec("_Race", "Yardstick Corrected Elapsed [s]", kind="float", fmt="{:.1f}"),
    Col.POST_RACE_HANDICAP:             ColumnSpec("_Race", "Post-Race Hcp",      kind="float",  fmt="{:.3f}", css_class="highlight_low"),
    Col.PRE_RACE_HANDICAP:              ColumnSpec("_Race", "Pre-Race Hcp",       kind="float",  fmt="{:.3f}", css_class="highlight_low"),
    Col.RACE_PERFORMANCE:               ColumnSpec("_Race", Col.RACE_PERFORMANCE, kind="float",  fmt="{:.3f}"),
    Col.SCORING_CODE:                   ColumnSpec("_Race", Col.SCORING_CODE,     kind="string", fmt="{}"),
    Col.SCORING_PENALTY_OR_REDRESS:     ColumnSpec("_Race", "Penalty (or Redress)", kind="float", fmt="{:.1f}"),
    # --------------------------------------------------------------
    Col.SAIL_NO:                        ColumnSpec("Competitor", Col.SAIL_NO,     kind="string"),
    Col.BOAT_NAME:                      ColumnSpec("Competitor", Col.BOAT_NAME,   kind="string", css_class="left-align"),
    Col.HELM:                           ColumnSpec("Competitor", Col.HELM,        kind="string", css_class="left-align"),
    Col.CREW:                           ColumnSpec("Competitor", Col.CREW,        kind="string", css_class="left-align"),
    Col.CLUB:                           ColumnSpec("Competitor", Col.CLUB,        kind="string", css_class="left-align"),
    Col.SIGN_ON:                        ColumnSpec("Signature", Col.SIGN_ON,      kind="string", css_class="sign-on-off"),
    Col.SIGN_OFF:                       ColumnSpec("Signature", Col.SIGN_OFF,     kind="string", css_class="sign-on-off"),
    Col.PRE_SERIES_HANDICAP:            ColumnSpec("Competitor", "Pre-Series Hcp",  kind="float", fmt="{:.3f}", css_class="highlight_low"),
    Col.PRE_SERIES_HANDICAP_CONFIDENCE: ColumnSpec("Competitor", "Pre-Series Hcp Confidence",  kind="string", fmt="{}"),
    # --------------------------------------------------------------
    Col.CLASS:                          ColumnSpec("Class",      Col.CLASS,      kind="string", fmt="{}"),
    Col.YARDSTICK:                      ColumnSpec("Class",      Col.YARDSTICK,  kind="int",    fmt="{:4d}"),
    # --------------------------------------------------------------
    Col.SERIES_SCRATCH_NET_POINTS:  ColumnSpec("Series", "Points",     kind="float", fmt="{:.1f}", css_class="highlight"),
    Col.SERIES_HANDICAP_NET_POINTS: ColumnSpec("Series", "Hcp Points", kind="float", fmt="{:.1f}", css_class="highlight"), # FIXME
    Col.SERIES_SCRATCH_RANK:        ColumnSpec("Series", "Rank",       kind="int", css_class="highlight"),
    Col.SERIES_HANDICAP_RANK:       ColumnSpec("Series", "Hcp Rank",   kind="int", css_class="highlight"),
    Col.RACE_CHAOS:                 ColumnSpec("Series", Col.RACE_CHAOS,             kind="float", fmt="{:.3f}", css_class="highlight_low"),
    Col.RACE_FLEET_PERFORMANCE:     ColumnSpec("Series", Col.RACE_FLEET_PERFORMANCE, kind="float", fmt="{:.2f}", css_class="highlight_low"),
    Col.RISK_APPETITE:              ColumnSpec("Series", Col.RISK_APPETITE, kind="float", fmt="{:.3f}"),
    Col.POST_SERIES_HANDICAP:       ColumnSpec("Series", "Post-Series Hcp",      kind="float",  fmt="{:.3f}", css_class="highlight_low"),
    Col.POST_SERIES_HANDICAP_MEAN:  ColumnSpec("Series", "Post-Series Hcp Mean", kind="float",  fmt="{:.3f}"),
}                               # yapf: disable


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
    return HTML_COLUMN_SPECS[col]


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
    if spec.group == "_Race" and race_no is not None:
        return (f"R{race_no}", spec.display_name)
    return (spec.group, spec.display_name)


def rename_canonical_to_display(cols: list[Col]) -> dict[str, str]:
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
        colspec = HTML_COLUMN_SPECS[col]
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


def rename_labels_OLD(
        df: pd.DataFrame,
        rename_map: dict[str, str],
        axis: Literal["columns", "rows"] = "columns") -> pd.DataFrame:
    """
    Safely rename row or column labels, handling MultiIndex by only renaming the
    lowest level.
    
    :param df : pd.DataFrame
    :param rename_map : Mapping
        Mapping from old label to new label.
    :param axis : {"row", "column"}
        "row" to rename row labels, "column" to rename column labels.
    :returns: pd.DataFrame
    """
    if axis not in ("rows", "columns"):
        raise ValueError('axis must be "row" or "column"')

    labels = df.columns if axis == "columns" else df.index
    logger.debug(f'labels \t= \n{labels}')
    # Handle MultiIndex
    if isinstance(labels, pd.MultiIndex):
        level = labels.nlevels - 1
        new_levels = [
            labels.levels[i] if i != level else
            labels.levels[i].map(lambda x: rename_map.get(x, x))
            for i in range(labels.nlevels)
        ]
        logger.debug(f'new_levels \t= \n{new_levels}')
        new_labels = labels.set_levels(new_levels)
        if axis == "columns":
            df.columns = new_labels
        else:
            df.index = new_labels
    else:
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
