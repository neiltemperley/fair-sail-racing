"""Define the different kinds of HTML tables possible."""
from __future__ import annotations

import logging
import sys
from dataclasses import dataclass

import pandas as pd

from ..columns.canonical import Col  # , ColumnKey, ColumnKind, canonical
from ..columns.html import ColumnSpec
from ..columns.semantic import SemanticCol, canonical
from ..utils import FleetType
import json
import subprocess
from datetime import datetime, timezone
from importlib.metadata import PackageNotFoundError, metadata

from collections.abc import Mapping
from typing import cast

# ##############################################################
logger = logging.getLogger(__name__)
handler = logging.StreamHandler(sys.stdout)
formatter_str: str = '%(levelname)-8s:%(filename)-15s:%(lineno)4d: %(funcName)-12s: %(message)s'
formatter = logging.Formatter(formatter_str)
handler.setFormatter(formatter)
logger.addHandler(handler)
logger.setLevel(logging.DEBUG)  # DEBUG, INFO, WARNING, ERROR

# ##############################################################


def html_provenance(package_name: str, *, include_git: bool = True) -> str:
    """
    Provenance to embedded in HTML table head.
    Usage:
    html_head_extra = html_provenance("sail-racing")
    Note: Don't try to acces git info.  This makes an exe git dependent!
    :param package_name: 
    :param include_git: 
    :returns: 
    """

    try:
        meta = cast(Mapping[str, str], metadata(package_name))
    except PackageNotFoundError:
        meta = {}

    author_raw = meta.get("Author", "")
    author = author_raw.split("<")[0].strip() if author_raw else None

    data = {
        "name": meta.get("Name"),
        "version": meta.get("Version"),
        "author": author,
        "generated": datetime.now(timezone.utc).isoformat(),
    }

    # if include_git:
    #     try:
    #         data["git"] = subprocess.check_output(
    #             ["git", "rev-parse", "--short", "HEAD"],
    #             text=True,
    #         ).strip()
    #     except Exception:
    #         pass

    meta_tags = []
    if author:
        meta_tags.append(f'<meta name="author" content="{author}">')
    if data.get("name") and data.get("version"):
        meta_tags.append(
            f'<meta name="generator" content="{data["name"]} {data["version"]}">'
        )

    return ("\n".join(meta_tags) + "\n" +
            '<script type="application/json" id="report-metadata">\n' +
            json.dumps(data, indent=2) + "\n</script>")


def apply_column_kinds(df_display: pd.DataFrame, specs: dict[Col, ColumnSpec]):
    """After a pivot a dataframe can lose track of dtypes.
    This can be data dependent, e.g. missing data.
    We use this to coerce them back.
    :param df: 
    :param specs: 
    :returns: 

    """
    for col, spec in specs.items():
        if spec.kind is None:
            continue

        #cols = [c for c in df_display.columns if c[0] == spec.label]
        cols = [c for c in df_display.columns if c[0] == col.value]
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


# These define the permitted values of css_class in ColumnSpec() for table data (not columns)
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
    # Sign On or Off left-aligned text with 'more fixed' width
    {
        "selector":
        "td.sign-on-off",
        "props": [
            ("text-align", "left"),
            ("width", "30mm"),
            ("min-width", "20mm"),
            ("max-width", "40mm"),
            ("white-space", "normal"),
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
    {
        "selector":
        "td.highlight_low",
        "props": [
            # ("font-weight", "bold"),
            ("font-style", "italic"),
            ("color", "#003366"),
        ],
    },
]


@dataclass(frozen=True)
class HtmlResultTableSpec:
    """Define an HTML Table contents."""
    fleet: FleetType
    race_cols: tuple[Col, ...]
    competitor_cols: tuple[Col, ...]
    series_cols: tuple[Col, ...] | None = None
    caption: str | None = None
    footnote: str | None = None
    is_no_display_cols: bool = False


# These are the different types of tables.
HTML_TABLES: dict[str, HtmlResultTableSpec] = {
   "scratch_club_med_detail":
    HtmlResultTableSpec(fleet=FleetType.SCRATCH,
                  competitor_cols=(Col.SAIL_NO, Col.BOAT_NAME, Col.HELM, Col.CREW, Col.CLUB),
                  race_cols=(#
                      Col.ELAPSED_TIME,
                      # resolve_col(SemanticCol.RACE_PLACE, fleet=FleetType.SCRATCH),
                      # resolve_col(SemanticCol.CORRECTED_RACE_POINTS, fleet=FleetType.SCRATCH),
                      canonical(SemanticCol.COMPACT_RACE_POINTS, fleet=FleetType.SCRATCH),
                      canonical(SemanticCol.RACE_DISCARD, fleet=FleetType.SCRATCH), # MUST BE PRESENT!
                  ),
                  caption="Scratch",
    ),
   "scratch_med_detail":
    HtmlResultTableSpec(fleet=FleetType.SCRATCH,
                  competitor_cols=(Col.SAIL_NO, Col.BOAT_NAME, Col.HELM, Col.CREW),
                  race_cols=(#
                      Col.ELAPSED_TIME,
                      # resolve_col(SemanticCol.RACE_PLACE, fleet=FleetType.SCRATCH),
                      # resolve_col(SemanticCol.CORRECTED_RACE_POINTS, fleet=FleetType.SCRATCH),
                      canonical(SemanticCol.COMPACT_RACE_POINTS, fleet=FleetType.SCRATCH),
                      canonical(SemanticCol.RACE_DISCARD, fleet=FleetType.SCRATCH), # MUST BE PRESENT!
                  ),
                  caption="Scratch",
    ),
    "scratch_min_detail":
    HtmlResultTableSpec(fleet=FleetType.SCRATCH,
                  competitor_cols=(Col.SAIL_NO, Col.BOAT_NAME, Col.HELM, Col.CREW),
                  race_cols=(#
                      canonical(SemanticCol.COMPACT_RACE_POINTS, fleet=FleetType.SCRATCH),
                      canonical(SemanticCol.RACE_DISCARD, fleet=FleetType.SCRATCH), # MUST BE PRESENT!
                  ),
                  caption="Scratch",
    ),
    "handicap_max_detail":
    HtmlResultTableSpec(
        fleet=FleetType.HANDICAP,
        competitor_cols=(Col.SAIL_NO, Col.BOAT_NAME, Col.PRE_SERIES_HANDICAP, Col.PRE_SERIES_HANDICAP_CONFIDENCE),
        race_cols=(             #
            Col.ELAPSED,
            Col.CORRECTED_ELAPSED,
            canonical(SemanticCol.RACE_PLACE, fleet=FleetType.HANDICAP),
            # resolve_col(SemanticCol.RACE_POINTS, fleet=FleetType.HANDICAP),
            # resolve_col(SemanticCol.CORRECTED_RACE_POINTS, fleet=FleetType.HANDICAP),
            canonical(SemanticCol.COMPACT_RACE_POINTS, fleet=FleetType.HANDICAP),
            Col.RACE_PERFORMANCE,
            Col.BLEND_FACTOR,
            Col.POST_RACE_HANDICAP,
            canonical(SemanticCol.RACE_DISCARD, fleet=FleetType.HANDICAP), # MUST BE PRESENT!
        ),
        caption="Handicap",
    ),
    "handicap_club_med_detail":
    HtmlResultTableSpec(
        fleet=FleetType.HANDICAP,
        competitor_cols=(Col.SAIL_NO, Col.BOAT_NAME, Col.HELM, Col.CREW, Col.CLUB, Col.PRE_SERIES_HANDICAP, Col.PRE_SERIES_HANDICAP_CONFIDENCE),
        race_cols=(             #
            canonical(SemanticCol.COMPACT_RACE_POINTS, fleet=FleetType.HANDICAP),
            #Col.RACE_PERFORMANCE,
            #Col.BLEND_FACTOR,
            Col.POST_RACE_HANDICAP,
            canonical(SemanticCol.RACE_DISCARD, fleet=FleetType.HANDICAP), # MUST BE PRESENT!
        ),
        caption="Handicap",
    ),
    "handicap_med_detail":
    HtmlResultTableSpec(
        fleet=FleetType.HANDICAP,
        competitor_cols=(Col.SAIL_NO, Col.BOAT_NAME, Col.HELM, Col.CREW, Col.PRE_SERIES_HANDICAP, Col.PRE_SERIES_HANDICAP_CONFIDENCE),
        race_cols=(             #
            canonical(SemanticCol.COMPACT_RACE_POINTS, fleet=FleetType.HANDICAP),
            #Col.RACE_PERFORMANCE,
            #Col.BLEND_FACTOR,
            Col.POST_RACE_HANDICAP,
            canonical(SemanticCol.RACE_DISCARD, fleet=FleetType.HANDICAP), # MUST BE PRESENT!
        ),
        caption="Handicap",
    ),
    "handicap_min_detail":
    HtmlResultTableSpec(
        fleet=FleetType.HANDICAP,
        competitor_cols=(Col.SAIL_NO, Col.BOAT_NAME, Col.HELM, Col.CREW),
        #competitor_cols=(Col.SAIL_NO, Col.BOAT_NAME),
        race_cols=(#
            canonical(SemanticCol.COMPACT_RACE_POINTS, fleet=FleetType.HANDICAP),
            canonical(SemanticCol.RACE_DISCARD, fleet=FleetType.HANDICAP), # MUST BE PRESENT!
        ),
        caption="Handicap",
    ),
    "performance_med_detail":
    HtmlResultTableSpec(fleet=FleetType.HANDICAP,
                  competitor_cols=(Col.SAIL_NO, Col.BOAT_NAME, Col.HELM, Col.CREW),
                  race_cols=(#
                      Col.RACE_PERFORMANCE,
                      Col.POST_RACE_HANDICAP,
                      # resolve_col(SemanticCol.RACE_PLACE, fleet=FleetType.SCRATCH),
                      # resolve_col(SemanticCol.CORRECTED_RACE_POINTS, fleet=FleetType.SCRATCH),
                      # resolve_col(SemanticCol.COMPACT_RACE_POINTS, fleet=FleetType.SCRATCH),
                      canonical(SemanticCol.RACE_DISCARD, fleet=FleetType.HANDICAP), # MUST BE PRESENT!
                  ),
                  series_cols=(Col.POST_SERIES_HANDICAP,Col.RISK_APPETITE),
                  caption="Performance",
    ),
    "competitor_analytics_med_detail":
    HtmlResultTableSpec(fleet=FleetType.HANDICAP,
                  competitor_cols=(Col.SAIL_NO, Col.BOAT_NAME, Col.HELM, Col.CREW),
                  race_cols=(), # FIXME: SHould be blank
                  series_cols=(Col.POST_SERIES_HANDICAP_MEAN, Col.POST_SERIES_HANDICAP, Col.RISK_APPETITE),
                  caption="Analytics", # window title
    ),
}                               # yapf: disable
