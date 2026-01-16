from dataclasses import dataclass
from typing import Callable

import pandas as pd

from sail_racing.columns.semantic import SemanticCol, SEMANTIC_TO_CANONICAL_COL

from ..utils import FleetType
from .canonical import Col, ColumnKind

# ##############################################################


def fmt_timedelta(x):
    """Format pandas timedelta64 type.
    e.g. "Elapsed Time"
    Usage: styler.format(fmt_td, subset=["Elapsed Time"])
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
class ColumnSpecDEPRECATED:
    """Column names for DataFrame and HTML display."""
    canonical: str  # DEPRECATE DataFrame column identifier
    display: tuple[str, str] #  DEPRECATE  (group, label) HTML column identifier e.g. ("Series", "Points") yapf: disable
    group: str | None = None  # placeholder, e.g. "Race" → "R1"
    label: str = ""
    kind: ColumnKind | None = None
    fmt: str | Callable | None = None  # for display in HTML
    css_class: str | None = None  # CSS class in table for HTML CSS decoration
    is_visible: bool = True

    # def display_key(self, race_label: str | None = None) -> ColumnKey:
    #     """DataFrame column selection key for display
    #     :param race_no: "R1", "R2"
    #     :returns:
    #     """
    #     # if self.is_race_data and race_label is None:
    #     #     raise ValueError("race_no required for race data column")
    #     # if self.is_race_data and race_label is not None:
    #     #     return (race_label, self.display)
    #     # else:
    #     logger.warning('FIXME: THINK THIS ONE THROUGH!')
    #     return self.display


@dataclass(frozen=True)
class ColumnSpec:
    """Column names for DataFrame and HTML display."""
    group: str | None = None  # placeholder, e.g. "Race" → "R1"
    label: str = ""  # display name
    kind: ColumnKind | None = None
    fmt: str | Callable | None = None  # for display in HTML
    css_class: str | None = None  # CSS class in table for HTML CSS decoration
    is_visible: bool = True

    # def display_key(self, race_label: str | None = None) -> ColumnKey:
    #     """DataFrame column selection key for display
    #     :param race_no: "R1", "R2"
    #     :returns:
    #     """
    #     # if self.is_race_data and race_label is None:
    #     #     raise ValueError("race_no required for race data column")
    #     # if self.is_race_data and race_label is not None:
    #     #     return (race_label, self.display)
    #     # else:
    #     logger.warning('FIXME: THINK THIS ONE THROUGH!')
    #     return self.display


def materialise_display(
    display: tuple[str, str],
    *,
    race_no: int | None = None,
) -> tuple[str, str]:
    """The display in ColumSpec can be ("Race", metric)
    where "Race" needs to the resolved to R1 etc.
    :param display: e.g. ("Series" "Points") or ("Race", "Points")
    :param race_no: 1, 2 etc.
    :returns: 

    """
    group, label = display
    if group == "_Race":
        assert race_no is not None
        return (f"R{race_no}", label)
    return display


# ==============================================================

#ColumnEntry = ColumnSpec | dict[FleetType, ColumnSpec]

# Two types of entry a permitted. Fleet independent and fleet dependent.
# Note: _Race gets replaced by "R1", "R2" etc.
HTML_COLUMN_SPECS: dict[Col, ColumnSpec] = {
    Col.BLEND_FACTOR:       ColumnSpec("_Race", "Blend Factor",      kind="float", fmt="{:.2f}"),
    Col.BOAT_NAME:          ColumnSpec("Competitor", "Boat Name", kind="string", css_class="left-align"),
    Col.CORRECTED_ELAPSED:  ColumnSpec("_Race", "Corrected Elapsed", kind="timedelta", fmt=fmt_timedelta),
    Col.RACE_DISCARD:            ColumnSpec("_Race", "Discard",       kind="bool", is_visible=False),
    Col.ELAPSED:            ColumnSpec("_Race", "Elapsed [s]",   kind="float", fmt="{:.1f}"),
    Col.ELAPSED_TIME:       ColumnSpec("_Race", "Elapsed Time",  kind="timedelta", fmt=fmt_timedelta),
    Col.EVENT_SUBTITLE: ColumnSpec("Event", "Subtitle"),
    Col.EVENT_TITLE:    ColumnSpec("Event", "Event"),
    Col.EVENT_VENUE:    ColumnSpec("Event", "Location"),
    Col.HANDICAP_RACE_DISCARD:     ColumnSpec("_Race",  "Hcp Discard",   kind="bool", is_visible=False),
    Col.HANDICAP_NET_POINTS:  ColumnSpec("Series", "Hcp Points", kind="float", fmt="{:.1f}", css_class="highlight"),
    Col.HANDICAP_RACE_PERFORMANCE: ColumnSpec("_Race",  "Hcp Performance",  kind="float", fmt="{:.3f}"),
    Col.HANDICAP_RACE_PLACE:       ColumnSpec("_Race",  "Hcp Place",  kind="string", fmt="{}"),
    Col.HANDICAP_RACE_POINTS:      ColumnSpec("_Race",  "Hcp Points", kind="float", fmt="{:.1f}", css_class="highlight"), # FIXME
    Col.HANDICAP_PROGRESSIVE_POINTS: ColumnSpec("_Race", "Hcp Prog. Pts", kind="float", fmt="{:.1f}"),
    Col.HELM:                 ColumnSpec("Competitor", "Helm",      kind="string", css_class="left-align"),
    Col.NET_POINTS:           ColumnSpec("Series", "Points",     kind="float", fmt="{:.1f}", css_class="highlight"),
    Col.HANDICAP_NET_POINTS:  ColumnSpec("Series", "Hcp Points", kind="float", fmt="{:.1f}", css_class="highlight"), # FIXME
    Col.RACE_PLACE:                ColumnSpec("_Race",  "Place",      kind="string", fmt="{}"), # place is a string e.g. DNF
    Col.RACE_POINTS:               ColumnSpec("_Race",  "Points",     kind="float", fmt="{:.1f}"),
    Col.POST_RACE_HANDICAP:   ColumnSpec("_Race",  "Post-Race Handicap",   kind="float", fmt="{:.3f}"),
    Col.POST_SERIES_HANDICAP: ColumnSpec("_Race",  "Post-Series Handicap", kind="float", fmt="{:.3f}"),
    Col.PRE_RACE_HANDICAP:    ColumnSpec("_Race",  "Pre-Race Handicap",    kind="float", fmt="{:.3f}"),
    Col.PROGRESSIVE_POINTS:   ColumnSpec("_Race",  "Prog. Pts",            kind="float", fmt="{:.1f}"),
    Col.RACE_PERFORMANCE:     ColumnSpec("_Race",  "Race Performance", kind="float", fmt="{:.3f}"),
    Col.RANK:                 ColumnSpec("Series", "Rank",          kind="int", css_class="highlight"),
    Col.SAIL_NO:              ColumnSpec("Competitor", "Sail No",   kind="string"),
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
        return (f"R{race_no}", spec.label)
    return (spec.group, spec.label)


def rename_canonical_to_display(cols: tuple[Col, ...]) -> dict[str, str]:
    """Create a column rename map for DataFrame.rename.

    Maps canonical column names to display names.
    Intended for use with DataFrame.rename(..., level="Metric").
    Usage: df.rename( columns=rename_dict(col_specs), level="Metric")

    :param specs: ColumnSpecDEPRECATED definitions
    :returns: dict mapping canonical -> display names
    """
    rename: dict[str, str] = {}
    for col in cols:
        if col.value in rename:
            raise ValueError(f"Duplicate canonical name: {col.value!r}")
        colspec = HTML_COLUMN_SPECS[col]
        rename[col.value] = colspec.label
    # logger.debug(f'rename \t= \n{rename}')
    return rename


def get_column_spec_DEPRECATED(
    col: Col,
    *,
    fleet: FleetType,
) -> ColumnSpec:
    """Use this do get a column.
    e.g. 
    get_column_spec(Col.EVENT_VENUE)
    get_column_spec(Col.NET_POINTS, fleet)

    :param col: 
    :param fleet: SCRATCH or HANDICAP
    :returns: 
    """
    entry = HTML_COLUMN_SPECS[col]
    if isinstance(entry, ColumnSpec):
        return entry
    return entry[fleet]


def get_column_specs_DEPRECATED(cols: tuple[Col, ...],
                                fleet: FleetType) -> list[ColumnSpec]:
    """Get ColumnSpecs matching cols.
    :param cols: 
    :param fleet: Scratch or Handicap fleets.
    :returns: 

    """
    return [get_column_spec_DEPRECATED(col, fleet=fleet) for col in cols]
