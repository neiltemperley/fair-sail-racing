from __future__ import annotations

import logging
import sys
from dataclasses import dataclass
from enum import Enum, auto
from typing import Callable, Literal

import pandas as pd

from ..utils import FleetType
from ..columns.canonical import Col  # , ColumnKey, ColumnKind, canonical
from ..columns.html import HTML_COLUMN_SPECS, ColumnSpec, fmt_timedelta, ColumnSpecDEPRECATED
from ..columns.semantic import SemanticCol, resolve_col

# ##############################################################
logger = logging.getLogger(__name__)
handler = logging.StreamHandler(sys.stdout)
formatter_str: str = '%(levelname)-8s:%(filename)-15s:%(lineno)4d: %(funcName)-12s: %(message)s'
formatter = logging.Formatter(formatter_str)
handler.setFormatter(formatter)
logger.addHandler(handler)
logger.setLevel(logging.DEBUG)  # DEBUG, INFO, WARNING, ERROR

# ##############################################################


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

        cols = [c for c in df_display.columns if c[0] == spec.label]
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

COLUMN_SPECS: dict[Col, dict[FleetType, ColumnSpecDEPRECATED]] = {
    Col.BLEND_FACTOR: {
        FleetType.SCRATCH:  ColumnSpecDEPRECATED(canonical="Blend Factor", display=("Race", "Blend Factor"), kind="float", fmt="{:.2f}"),
        FleetType.HANDICAP: ColumnSpecDEPRECATED(canonical="Blend Factor", display=("Race", "Blend Factor"), kind="float", fmt="{:.2f}"),
    },
    Col.CORRECTED_ELAPSED: {
        FleetType.SCRATCH:  ColumnSpecDEPRECATED("Corrected Elapsed", ("Race", "Corrected Elapsed"), kind="timedelta", fmt=fmt_timedelta),
        FleetType.HANDICAP: ColumnSpecDEPRECATED("Corrected Elapsed", ("Race", "Corrected Elapsed"), kind="timedelta", fmt=fmt_timedelta),
    },
    Col.DISCARD: {
        FleetType.SCRATCH:  ColumnSpecDEPRECATED(canonical="Discard",          display=("Race", "Discard"),     kind="bool", is_visible=False),
        FleetType.HANDICAP: ColumnSpecDEPRECATED(canonical="Handicap Discard", display=("Race", "Hcp Discard"), kind="bool", is_visible=False),
    },
    Col.ELAPSED: {
        FleetType.SCRATCH:  ColumnSpecDEPRECATED("Elapsed", ("Race", "Elapsed [s]"), kind="float", fmt="{:.1f}"),
        FleetType.HANDICAP: ColumnSpecDEPRECATED("Elapsed", ("Race", "Elapsed [s]"), kind="float", fmt="{:.1f}"),
    },
    Col.ELAPSED_TIME: {
        FleetType.SCRATCH:  ColumnSpecDEPRECATED("Elapsed Time", ("Race", "Elapsed Time"), kind="timedelta", fmt=fmt_timedelta),
        FleetType.HANDICAP: ColumnSpecDEPRECATED("Elapsed Time", ("Race", "Elapsed Time"), kind="timedelta", fmt=fmt_timedelta),
    },
    Col.NET_POINTS: {
        FleetType.SCRATCH:  ColumnSpecDEPRECATED(canonical="Net Points", display=("Series", "Points"),     kind="float", fmt="{:.1f}", css_class="highlight"),
        FleetType.HANDICAP: ColumnSpecDEPRECATED(canonical="Net Points", display=("Series", "Hcp Points"), kind="float", fmt="{:.1f}", css_class="highlight"),
    },
    Col.RACE_PERFORMANCE: {
        FleetType.SCRATCH:  ColumnSpecDEPRECATED("Race Performance", ("Race", "Race Performance"), kind="float", fmt="{:.3f}"),
        FleetType.HANDICAP: ColumnSpecDEPRECATED("Race Performance", ("Race", "Race Performance"), kind="float", fmt="{:.3f}"),
    },
    Col.HANDICAP_PERFORMANCE: {
        FleetType.SCRATCH:  ColumnSpecDEPRECATED("Handicap Performance", ("Race", "Hcp Performance"), kind="float", fmt="{:.3f}"),
        FleetType.HANDICAP: ColumnSpecDEPRECATED("Handicap Performance", ("Race", "Hcp Performance"), kind="float", fmt="{:.3f}"),
    },
    Col.PLACE: {
        FleetType.SCRATCH:  ColumnSpecDEPRECATED( canonical="Place",          display=("Race", "Place"),     kind="string", fmt="{}"), # place is a string e.g. DNF
        FleetType.HANDICAP: ColumnSpecDEPRECATED( canonical="Handicap Place", display=("Race", "Hcp Place"), kind="string", fmt="{}"),
    },
    Col.POINTS: {
        FleetType.SCRATCH:  ColumnSpecDEPRECATED(canonical="Points",          display=("Race", "Points"),     kind="float", fmt="{:.1f}"),
        FleetType.HANDICAP: ColumnSpecDEPRECATED(canonical="Handicap Points", display=("Race", "Hcp Points"), kind="float", fmt="{:.1f}", css_class="highlight"), # FIXME
    },
    Col.POST_RACE_HANDICAP: {
        FleetType.SCRATCH:  ColumnSpecDEPRECATED(canonical="Post-Race Handicap", display=("Race", "Post-Race Handicap"), kind="float", fmt="{:.3f}"),
        FleetType.HANDICAP: ColumnSpecDEPRECATED(canonical="Post-Race Handicap", display=("Race", "Post-Race Hcp"),      kind="float", fmt="{:.3f}"),
    },
    Col.POST_SERIES_HANDICAP: {
        FleetType.SCRATCH:  ColumnSpecDEPRECATED(canonical="Post-Series Handicap", display=("Race", "Post-Series Handicap"), kind="float", fmt="{:.3f}"),
        FleetType.HANDICAP: ColumnSpecDEPRECATED(canonical="Post-Series Handicap", display=("Race", "Post-Series Hcp"),      kind="float", fmt="{:.3f}"),
    },
    Col.PRE_RACE_HANDICAP: {
        FleetType.SCRATCH:  ColumnSpecDEPRECATED(canonical="Pre-Race Handicap", display=("Race", "Pre-Race Handicap"), kind="float", fmt="{:.3f}"),
        FleetType.HANDICAP: ColumnSpecDEPRECATED(canonical="Pre-Race Handicap", display=("Race", "Pre-Race Hcp"),      kind="float", fmt="{:.3f}"),
    },
    Col.PROGRESSIVE_POINTS: {
        FleetType.SCRATCH:  ColumnSpecDEPRECATED( canonical="Progressive Points",          display=("Race", "Prog. Pts"),     kind="float", fmt="{:.1f}"),
        FleetType.HANDICAP: ColumnSpecDEPRECATED( canonical="Handicap Progressive Points", display=("Race", "Hcp Prog. Pts"), kind="float", fmt="{:.1f}"),
    },
    Col.SAIL_NO: {
        FleetType.SCRATCH:  ColumnSpecDEPRECATED("Sail No", ("Competitor", "Sail No"), kind="string"),
        FleetType.HANDICAP: ColumnSpecDEPRECATED("Sail No", ("Competitor", "Sail No"), kind="string"),
    },
    Col.BOAT_NAME: {
        FleetType.SCRATCH:  ColumnSpecDEPRECATED("Boat Name", ("Competitor", "Boat Name"), kind="string", css_class="left-align"),
        FleetType.HANDICAP: ColumnSpecDEPRECATED("Boat Name", ("Competitor", "Boat Name"), kind="string", css_class="left-align"),
    },
    Col.HELM: {
        FleetType.SCRATCH:  ColumnSpecDEPRECATED("Skipper", ("Competitor", "Helm"), kind="string", css_class="left-align"),
        FleetType.HANDICAP: ColumnSpecDEPRECATED("Skipper", ("Competitor", "Helm"), kind="string", css_class="left-align"),
    },
    Col.RANK: {
        FleetType.SCRATCH:  ColumnSpecDEPRECATED("Rank", ("Series", "Rank"), kind="int", css_class="highlight"),
        FleetType.HANDICAP: ColumnSpecDEPRECATED("Rank", ("Series", "Rank"), kind="int", css_class="highlight"),
    },
   Col.EVENT_TITLE: {
        FleetType.SCRATCH:  ColumnSpecDEPRECATED("Event Title", ("Event", "Event")),
        FleetType.HANDICAP: ColumnSpecDEPRECATED("Event Title", ("Event", "Event")),
    },
   Col.EVENT_SUBTITLE: {
        FleetType.SCRATCH:  ColumnSpecDEPRECATED("Subtitle", ("Event", "Subtitle")),
        FleetType.HANDICAP: ColumnSpecDEPRECATED("Subtitle", ("Event", "Subtitle")),
    },
   Col.EVENT_VENUE: {
        FleetType.SCRATCH:  ColumnSpecDEPRECATED("Location", ("Event", "Location")),
        FleetType.HANDICAP: ColumnSpecDEPRECATED("Location", ("Event", "Location")),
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
                   is_no_display: bool = False) -> ColumnSpecDEPRECATED:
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
    :returns: ColumnSpecDEPRECATED

    """
    logger.warning('FIXME: DEPRECATED!')
    try:
        spec = COLUMN_SPECS[col][fleet]
        if is_no_display:
            spec = ColumnSpecDEPRECATED(spec.canonical, ("", ""))
        return spec  # COLUMN_SPECS[col][fleet]
    except KeyError:
        raise KeyError(f"No column spec for {col} / {fleet}")


def get_col_specs(cols: tuple[Col, ...],
                  fleet: FleetType) -> list[ColumnSpecDEPRECATED]:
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


@dataclass(frozen=True)
class HtmlTableSpec:
    fleet: FleetType
    race_cols: tuple[Col, ...]
    competitor_cols: tuple[Col, ...]
    caption: str | None = None
    is_no_display_cols: bool = False


HTML_TABLES: dict[str, HtmlTableSpec] = {
    "scratch_points":
    HtmlTableSpec(fleet=FleetType.SCRATCH,
                  competitor_cols=(Col.SAIL_NO, Col.BOAT_NAME),
                  race_cols=(resolve_col(SemanticCol.PLACE, fleet=FleetType.SCRATCH),
                                resolve_col(SemanticCol.POINTS, fleet=FleetType.SCRATCH),
                                Col.ELAPSED_TIME,
                                resolve_col(SemanticCol.DISCARD, fleet=FleetType.SCRATCH),
                                ),
                  caption="Scratch",
    ),
    "handicap_points":
    HtmlTableSpec(
        fleet=FleetType.HANDICAP,
        competitor_cols=(Col.SAIL_NO, Col.BOAT_NAME, Col.HELM),
        race_cols=(resolve_col(SemanticCol.PLACE, fleet=FleetType.HANDICAP),
                      resolve_col(SemanticCol.POINTS, fleet=FleetType.HANDICAP),
                      Col.BLEND_FACTOR,
                      Col.PRE_RACE_HANDICAP, Col.POST_RACE_HANDICAP,
                      resolve_col(SemanticCol.DISCARD, fleet=FleetType.HANDICAP)),
        caption="Handicap",
    ),
}                               # yapf: disable
