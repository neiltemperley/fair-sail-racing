from __future__ import annotations

import logging
import sys
from dataclasses import dataclass
from enum import Enum, auto
from typing import Callable, Literal

import pandas as pd

from ..utils import FleetType

# ##############################################################
logger = logging.getLogger(__name__)
handler = logging.StreamHandler(sys.stdout)
formatter_str: str = '%(levelname)-8s:%(filename)-15s:%(lineno)4d: %(funcName)-12s: %(message)s'
formatter = logging.Formatter(formatter_str)
handler.setFormatter(formatter)
logger.addHandler(handler)
logger.setLevel(logging.DEBUG)  # DEBUG, INFO, WARNING, ERROR

# ##############################################################


class Col(Enum):
    """Unique identifiers for all column types from all sheets"""
    BLEND_FACTOR = auto()
    BOAT_NAME = auto()
    CORRECTED_ELAPSED = auto()
    DISCARD = auto()
    ELAPSED = auto()
    ELAPSED_TIME = auto()
    EVENT_TITLE = auto()
    EVENT_SUBTITLE = auto()
    EVENT_VENUE = auto()
    HELM = auto()
    NET_POINTS = auto()
    PERFORMANCE = auto()
    PLACE = auto()
    POINTS = auto()
    POST_RACE_HANDICAP = auto()
    POST_SERIES_HANDICAP = auto()
    PRE_RACE_HANDICAP = auto()
    PROGRESSIVE_POINTS = auto()
    RANK = auto()
    SAIL_NO = auto()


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


@dataclass(frozen=True)
class ColumnSpec:
    """Column names for DataFrame and HTML display."""
    canonical: str  # DataFrame column identifier
    display: str  # HTML column identifier
    kind: ColumnKind | None = None
    fmt: str | Callable | None = None  # for display in HTML
    css_class: str | None = None  # CSS class in table for HTML CSS decoration
    is_visible: bool = True
    is_race_data: bool = True  # race columns tuples e.g. ("R1", "Elapsed Time"), else this form ("Rank", "")

    def display_key(self, race_label: str | None = None) -> ColumnKey:
        """DataFrame column selection key for display
        :param race_no: "R1", "R2"
        :returns: 
        """
        if self.is_race_data and race_label is None:
            raise ValueError("race_no required for race data column")
        if self.is_race_data and race_label is not None:
            return (race_label, self.display)
        else:
            return (self.display, "")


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


def apply_column_kinds(df_display: pd.DataFrame, specs: list[ColumnSpec]):
    """After a pivot a dataframe can lose track of dtypes.
    This can be data dependent, e.g. missing data.
    We use this to coerce them back.
    :param df: 
    :param specs: 
    :returns: 

    """
    for spec in specs:
        if spec.kind is None:
            continue

        cols = [c for c in df_display.columns if c[0] == spec.display]
        # logger.debug(f'cols \t= \n{cols}')

        if not cols:
            continue

        if spec.kind == "timedelta":
            df_display[cols] = df_display[cols].apply(pd.to_timedelta)

        elif spec.kind == "float":
            df_display[cols] = df_display[cols].apply(pd.to_numeric,
                                                      errors="coerce")

        elif spec.kind == "int":
            df_display[cols] = (df_display[cols].apply(
                pd.to_numeric, errors="coerce").astype("Int64"))

        elif spec.kind == "datetime":
            df_display[cols] = df_display[cols].apply(pd.to_datetime)

        elif spec.kind == "bool":
            df_display[cols] = df_display[cols].astype("boolean")

        elif spec.kind == "string":
            df_display[cols] = df_display[cols].astype("string")

COLUMN_SPECS: dict[Col, dict[FleetType, ColumnSpec]] = {
    Col.BLEND_FACTOR: {
        FleetType.SCRATCH:  ColumnSpec(canonical="Blend Factor", display="Blend Factor", kind="float", fmt="{:.2f}"),
        FleetType.HANDICAP: ColumnSpec(canonical="Blend Factor", display="Blend Factor", kind="float", fmt="{:.2f}"),
    },
    Col.CORRECTED_ELAPSED: {
        FleetType.SCRATCH:  ColumnSpec("Corrected Elapsed", "Corrected Elapsed", kind="timedelta", fmt=fmt_timedelta),
        FleetType.HANDICAP: ColumnSpec("Corrected Elapsed", "Corrected Elapsed", kind="timedelta", fmt=fmt_timedelta),
    },
    Col.DISCARD: {
        FleetType.SCRATCH:  ColumnSpec(canonical="Discard",          display="Discard",     kind="bool", is_visible=False),
        FleetType.HANDICAP: ColumnSpec(canonical="Handicap Discard", display="Hcp Discard", kind="bool", is_visible=False),
    },
    Col.NET_POINTS: {
        FleetType.SCRATCH:  ColumnSpec(canonical="Net Points", display="Series Pts",     kind="float", fmt="{:.1f}", is_race_data=False, css_class="highlight"),
        FleetType.HANDICAP: ColumnSpec(canonical="Net Points", display="Hcp Series Pts", kind="float", fmt="{:.1f}", is_race_data=False, css_class="highlight"),
    },
    Col.PERFORMANCE: {
        FleetType.SCRATCH:  ColumnSpec( canonical="Race Performance",     display="Race Performance", kind="float", fmt="{:.3f}"),
        FleetType.HANDICAP: ColumnSpec( canonical="Handicap Performance", display="Hcp Performance",  kind="float", fmt="{:.3f}"),
    },
    Col.POST_RACE_HANDICAP: {
        FleetType.SCRATCH:  ColumnSpec(canonical="Post-Race Handicap", display="Post-Race Handicap", kind="float", fmt="{:.3f}"),
        FleetType.HANDICAP: ColumnSpec(canonical="Post-Race Handicap", display="Post-Race Hcp",      kind="float", fmt="{:.3f}"),
    },
    Col.POST_SERIES_HANDICAP: {
        FleetType.SCRATCH:  ColumnSpec(canonical="Post-Series Handicap", display="Post-Series Handicap", kind="float", fmt="{:.3f}"),
        FleetType.HANDICAP: ColumnSpec(canonical="Post-Series Handicap", display="Post-Series Hcp",      kind="float", fmt="{:.3f}"),
    },
    Col.PRE_RACE_HANDICAP: {
        FleetType.SCRATCH:  ColumnSpec(canonical="Pre-Race Handicap", display="Pre-Race Handicap", kind="float", fmt="{:.3f}"),
        FleetType.HANDICAP: ColumnSpec(canonical="Pre-Race Handicap", display="Pre-Race Hcp",      kind="float", fmt="{:.3f}"),
    },
    Col.PROGRESSIVE_POINTS: {
        FleetType.SCRATCH:  ColumnSpec( canonical="Progressive Points",          display="Prog. Pts",     kind="float", fmt="{:.1f}"),
        FleetType.HANDICAP: ColumnSpec( canonical="Handicap Progressive Points", display="Hcp Prog. Pts", kind="float", fmt="{:.1f}"),
    },
    Col.PLACE: {
        FleetType.SCRATCH:  ColumnSpec( canonical="Place",          display="Place",     kind="string", fmt="{}"), # place is a string e.g. DNF
        FleetType.HANDICAP: ColumnSpec( canonical="Handicap Place", display="Hcp Place", kind="string", fmt="{}"),
    },
    Col.POINTS: {
        FleetType.SCRATCH:  ColumnSpec(canonical="Points",          display="Points",     kind="float", fmt="{}"),
        FleetType.HANDICAP: ColumnSpec(canonical="Handicap Points", display="Hcp Points", kind="float", fmt="{}", css_class="highlight"), # FIXME
    },
    Col.SAIL_NO: {
        FleetType.SCRATCH:  ColumnSpec("Sail No", "Sail No", kind="string", is_race_data=False),
        FleetType.HANDICAP: ColumnSpec("Sail No", "Sail No", kind="string", is_race_data=False),
    },
    Col.BOAT_NAME: {
        FleetType.SCRATCH:  ColumnSpec("Boat Name", "Boat Name", kind="string", is_race_data=False, css_class="left-align"),
        FleetType.HANDICAP: ColumnSpec("Boat Name", "Boat Name", kind="string", is_race_data=False, css_class="left-align"),
    },
    Col.HELM: {
        FleetType.SCRATCH:  ColumnSpec("Skipper", "Helm", kind="string", is_race_data=False, css_class="left-align"),
        FleetType.HANDICAP: ColumnSpec("Skipper", "Helm", kind="string", is_race_data=False, css_class="left-align"),
    },
    Col.RANK: {
        FleetType.SCRATCH:  ColumnSpec("Rank", "Rank", kind="int", is_race_data=False, css_class="highlight"),
        FleetType.HANDICAP: ColumnSpec("Rank", "Rank", kind="int", is_race_data=False, css_class="highlight"),
    },
    Col.ELAPSED: {
        FleetType.SCRATCH:  ColumnSpec("Elapsed", "Elapsed [s]", kind="float", fmt="{:.1f}"),
        FleetType.HANDICAP: ColumnSpec("Elapsed", "Elapsed [s]", kind="float", fmt="{:.1f}"),
    },
    Col.ELAPSED_TIME: {
        FleetType.SCRATCH:  ColumnSpec("Elapsed Time", "Elapsed Time", kind="timedelta", fmt=fmt_timedelta),
        FleetType.HANDICAP: ColumnSpec("Elapsed Time", "Elapsed Time", kind="timedelta", fmt=fmt_timedelta),
    },
   Col.EVENT_TITLE: {
        FleetType.SCRATCH:  ColumnSpec("Event Title", "Event"),
        FleetType.HANDICAP: ColumnSpec("Event Title", "Event"),
    },
   Col.EVENT_SUBTITLE: {
        FleetType.SCRATCH:  ColumnSpec("Subtitle", "Subtitle"),
        FleetType.HANDICAP: ColumnSpec("Subtitle", "Subtitle"),
    },
   Col.EVENT_VENUE: {
        FleetType.SCRATCH:  ColumnSpec("Location", "Location"),
        FleetType.HANDICAP: ColumnSpec("Location", "Location"),
    },
}                               # yapf: disable

# These define the permitted values of css_class.
TABLE_STYLES: list[dict] = [
    # ----------------------------------
    # Discard styling
    {
        "selector": "td.discard",  # css_class="discard"
        "props": [
            ("color", "#955"),
            ("text-decoration", "line-through"),
        ],
    },
    {
        "selector": "td.discard::before",
        "props": [("content", "'('")],
    },
    {
        "selector": "td.discard::after",
        "props": [("content", "')'")],
    },

    # ----------------------------------
    # Left-aligned text
    {
        "selector": "td.left-align",  # css_class="left-aligned"
        "props": [
            ("text-align", "left"),
            # ("white-space", "nowrap"),
        ],
    },

    # ----------------------------------
    # Emphasised values
    {
        "selector": "td.highlight",
        "props": [
            ("font-weight", "bold"),
            ("color", "#003366"),
        ],
    },
]


def resolve_column(col: Col,
                   fleet: FleetType,
                   is_no_display: bool = False) -> ColumnSpec:
    """Get canonical (lookup) and display column names.
    In some cases no display is required because the title gives the column data,
    and the headings are R1, R2, etc.
    Usage:
     specs = [resolve_column(c, table_spec.fleet) for c in table_spec.columns]
     df = df[[spec.canonical for spec in specs]]
     df.columns = [spec.display for spec in specs]
    :param col: enum generic name
    :param fleet: Scratch or Handicap
    :param is_no_display: blank colum if True, i.e. column name might be R1 and title might give other details.
    :returns: ColumnSpec

    """
    try:
        spec = COLUMN_SPECS[col][fleet]
        if is_no_display:
            spec = ColumnSpec(spec.canonical, "")
        return spec  # COLUMN_SPECS[col][fleet]
    except KeyError:
        raise KeyError(f"No column spec for {col} / {fleet}")


def get_col_specs(cols: tuple[Col, ...], fleet: FleetType) -> list[ColumnSpec]:
    """Get ColumnSpecs matching cols.
    :param cols: 
    :param fleet: Scratch or Handicap fleets.
    :returns: 

    """
    return [COLUMN_SPECS[col][fleet] for col in cols]


# def get_formats(cols: tuple[Col, ...],
#                 fleet: FleetType) -> list[tuple[str, str | None]]:
#     """Get formats matching canonical names.
#     :param column_specs:
#     :param fleet: Scratch or Handicap fleets.
#     :returns:

#     """
#     fmts = []
#     for col in cols:
#         spec = COLUMN_SPECS[col][fleet]
#         fmts.append((spec.canonical, spec.fmt))
#     return fmts

# # def apply_formats(df: pd.DataFrame, formats: dict[str, str]) -> None:
# #     """Apply to Multi-Index df_races

# #     :param df:
# #     :param formats:
# #     :returns:

# #     """
# #     for (race, canonical) in df.columns:
# #         if canonical in formats:
# #             df[(race, canonical)] = df[(
# #                 race, canonical)].map(lambda v: format(v, formats[canonical]))


def colcanonical(col: Col, fleet: FleetType):
    """Helper lookup."""
    return COLUMN_SPECS[col][fleet].canonical


def coldisplay(col: Col, fleet: FleetType):
    """Helper lookup."""
    return COLUMN_SPECS[col][fleet].display


def rename_canonical_to_display(specs: list[ColumnSpec]) -> dict[str, str]:
    """Create a column rename map for DataFrame.rename.

    Maps canonical column names to display names.
    Intended for use with DataFrame.rename(..., level="Metric").
    Usage: df.rename( columns=rename_dict(col_specs), level="Metric")

    :param specs: ColumnSpec definitions
    :returns: dict mapping canonical -> display names
    """
    rename: dict[str, str] = {}
    for spec in specs:
        if spec.canonical in rename:
            raise ValueError(f"Duplicate canonical name: {spec.canonical!r}")
        rename[spec.canonical] = spec.display
    # logger.debug(f'rename \t= \n{rename}')
    return rename


@dataclass(frozen=True)
class HtmlTableSpec:
    fleet: FleetType
    race_columns: tuple[Col, ...]
    competitor_columns: tuple[Col, ...]
    caption: str | None = None
    is_no_display_cols: bool = False


HTML_TABLES: dict[str, HtmlTableSpec] = {
    "scratch_points":
    HtmlTableSpec(fleet=FleetType.SCRATCH,
                  competitor_columns=(Col.SAIL_NO, Col.BOAT_NAME),
                  race_columns=(Col.PLACE, Col.POINTS, Col.ELAPSED_TIME, Col.DISCARD),
                  caption="Scratch – Points",
    ),
    "handicap_points":
    HtmlTableSpec(
        fleet=FleetType.HANDICAP,
        competitor_columns=(Col.SAIL_NO, Col.BOAT_NAME, Col.HELM),
        race_columns=(Col.PLACE, Col.POINTS, Col.BLEND_FACTOR,
                      Col.PRE_RACE_HANDICAP, Col.POST_RACE_HANDICAP,
                      Col.DISCARD),
        caption="Handicap – Points",
    ),
}                               # yapf: disable
