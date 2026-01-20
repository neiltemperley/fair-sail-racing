from __future__ import annotations

import logging
import sys
from dataclasses import dataclass

import pandas as pd

from ..columns.canonical import Col  # , ColumnKey, ColumnKind, canonical
from ..columns.html import ColumnSpec
from ..columns.semantic import SemanticCol, resolve_col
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


@dataclass(frozen=True)
class HtmlTableSpec:
    """Define an HTML Table contents."""
    fleet: FleetType
    race_cols: tuple[Col, ...]
    competitor_cols: tuple[Col, ...]
    caption: str | None = None
    is_no_display_cols: bool = False


HTML_TABLES: dict[str, HtmlTableSpec] = {
    "scratch_points":
    HtmlTableSpec(fleet=FleetType.SCRATCH,
                  competitor_cols=(Col.SAIL_NO, Col.BOAT_NAME),
                  race_cols=(#
                      Col.ELAPSED_TIME,
                      resolve_col(SemanticCol.RACE_PLACE, fleet=FleetType.SCRATCH),
                      resolve_col(SemanticCol.RACE_POINTS, fleet=FleetType.SCRATCH),
                      resolve_col(SemanticCol.RACE_DISCARD, fleet=FleetType.SCRATCH),
                  ),
                  caption="Scratch",
    ),
    "handicap_points":
    HtmlTableSpec(
        fleet=FleetType.HANDICAP,
        competitor_cols=(Col.SAIL_NO, Col.BOAT_NAME, Col.PRE_SERIES_HANDICAP, Col.PRE_SERIES_HANDICAP_CONFIDENCE),
        race_cols=(#
            Col.BLEND_FACTOR,
            Col.RACE_PERFORMANCE, Col.POST_RACE_HANDICAP,
            resolve_col(SemanticCol.RACE_DISCARD, fleet=FleetType.HANDICAP),
            resolve_col(SemanticCol.RACE_PLACE, fleet=FleetType.HANDICAP),
            resolve_col(SemanticCol.RACE_POINTS, fleet=FleetType.HANDICAP),
        ),
        caption="Handicap",
    ),
}                               # yapf: disable
