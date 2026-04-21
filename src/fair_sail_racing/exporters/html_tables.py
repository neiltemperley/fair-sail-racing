"""Define the different kinds of HTML tables possible."""
from __future__ import annotations

import json
import logging
import re
import sys
from collections.abc import Mapping
from dataclasses import dataclass, field
from datetime import datetime, timezone
from importlib.metadata import PackageNotFoundError, metadata
from typing import cast

import numpy as np
import pandas as pd

from ..columns.canonical import Col  # , ColumnKey, ColumnKind, canonical
from ..columns.column_spec import ColumnSpec
from ..columns.semantic import SemanticCol, canonical
from ..exporters.footnotes import Footnotes
from ..utils import FleetType

# from .html_tables import TABLE_STYLES, HtmlResultTableSpec

# ##############################################################
logger = logging.getLogger(__name__)
handler = logging.StreamHandler(sys.stdout)
formatter_str: str = '%(levelname)-8s:%(filename)-15s:%(lineno)4d: %(funcName)-12s: %(message)s'
formatter = logging.Formatter(formatter_str)
handler.setFormatter(formatter)
logger.addHandler(handler)
logger.setLevel(logging.DEBUG)  # DEBUG, INFO, WARNING, ERROR

# ##############################################################

# Used to detect Race and Series columns for styling:
# Matches "R1", "R2", "Race 1", etc. OR Series
RACE_AND_SERIES_PATTERN = r"^(?:(?:R|Race)\s*\d+|Series)"

# def match_labels(labels: pd.Index, spec: ColumnSpec) -> np.ndarray:
#     """
#     Vectorized mask for Index or MultiIndex.
#     Works on hierachical columns, or rows depending on labels.
#     - parent_group_pattern matches the parent of the leaf (label_str[-2])
#     - display_name matches the leaf (label_str[-1])
#     :param labels:
#     :param spec:
#     Returns a boolean numpy array aligned with the original labels.
#     """
#     if isinstance(labels, pd.MultiIndex):
#         # Convert to DataFrame of strings
#         df_labels = labels.to_frame(index=False).astype(str)
#         leaf = df_labels.iloc[:, -1]
#         parent = df_labels.iloc[:,
#                                 -2] if df_labels.shape[1] > 1 else pd.Series(
#                                     [""] * len(labels))
#     else:
#         leaf = pd.Series(labels.astype(str))
#         parent = pd.Series([""] * len(labels))

#     # Start mask all True
#     mask = np.ones(len(labels), dtype=bool)

#     # Match leaf
#     # logger.debug(f'spec.display_name \t= {spec.display_name}')
#     # logger.debug(f'leaf \t= \n{leaf}')
#     if spec.display_name is not None:
#         mask &= (leaf.to_numpy() == spec.display_name)

#     # Match parent group using regex
#     # if spec.group == Level.RACE and parent is not None:
#     if parent is not None:
#         regex = re.compile(RACE_AND_SERIES_PATTERN)
#         # Vectorized match using str.match
#         mask &= parent.str.match(regex).to_numpy()

#     return mask

# # def match_labels_OLD1(labels: pd.Index, spec: ColumnSpec) -> np.ndarray:
# #     """
# #     Vectorized mask for Index or MultiIndex.
# #     - parent_group_pattern matches the parent of the leaf (label_str[-2])
# #     - display_name matches the leaf (label_str[-1])
# #     Returns a boolean numpy array.
# #     Usage: match_labels(df.index, ...) OR match_labels(df.columns, ...)
# #     Works on multi-index columns ("Race", "R1", "Elapsed Time")
# #     OR rows ("Race Chaos")
# #     :param labels: column or row headers.
# #     :param spec: specification for display names and groups.
# #     """
# #     if isinstance(labels, pd.MultiIndex):
# #         # Convert MultiIndex to a DataFrame of strings
# #         df = labels.to_frame(index=False).astype(str)
# #         # Leaf = last column
# #         leaf = df.iloc[:, -1].to_numpy()
# #         # Parent = second-to-last column if exists, else None
# #         parent = df.iloc[:, -2].to_numpy() if df.shape[1] > 1 else None
# #     else:
# #         # Single-level Index
# #         leaf = labels.astype(str).to_numpy()
# #         parent = None

# #     # Start mask with all True
# #     mask = np.ones(len(labels), dtype=bool)

# #     # Apply leaf match
# #     if spec.display_name is not None:
# #         mask &= leaf == spec.display_name

# #     # Apply parent group regex match
# #     if spec.group == Level.RACE:
# #         # if spec.parent_group_pattern and parent is not None:
# #         #regex = re.compile(spec.parent_group_pattern)
# #         regex = re.compile(RACE_AND_SERIES_PATTERN)
# #         # vectorized_match = np.array([bool(regex.match(x))
# #         #                              for x in parent])  # pyright: ignore
# #         # mask &= vectorized_match
# #         mask &= parent.str.match(regex).to_numpy()  # pyright: ignore

# #         # logger.debug(f'labels \t= \n{labels}')
# #     return mask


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
# OR put these styles in the template!
TABLE_STYLES: list[dict] = [
    # ----------------------------------
    # Discard styling
    # {
    #     "selector": "td.discard",  # css_class="discard"
    #     "props": [
    #         ("color", "#955"),
    #         ("text-decoration", "line-through"),
    #     ],
    # },
    # {
    #     "selector": "td.discard::before",
    #     "props": [("content", "'('")],
    # },
    # {
    #     "selector": "td.discard::after",
    #     "props": [("content", "')'")],
    # },

    # ----------------------------------
    # Left-aligned text
    # {
    #     "selector": "td.left-align",  # css_class="left-aligned"
    #     "props": [
    #         ("text-align", "left"),
    #         # ("white-space", "nowrap"),
    #     ],
    # },

    # ----------------------------------
    # Sign On or Off left-aligned text with 'more fixed' width
    # {
    #     "selector":
    #     "td.sign-on-off",
    #     "props": [
    #         ("text-align", "left"),
    #         ("width", "30mm"),
    #         ("min-width", "20mm"),
    #         ("max-width", "40mm"),
    #         ("white-space", "normal"),
    #     ],
    # },

    # ----------------------------------
    # # Emphasised values
    # {
    #     "selector": "td.highlight",
    #     "props": [
    #         ("font-weight", "bold"),
    #         ("color", "#003366"),
    #     ],
    # },
    # {
    #     "selector":
    #     "td.highlight_low",
    #     "props": [
    #         # ("font-weight", "bold"),
    #         ("font-style", "italic"),
    #         ("color", "#003366"),
    #     ],
    # },
]


@dataclass(frozen=True, slots=True)
class HtmlTableSpec:
    """Define an HTML Table contents.
    Column order is series_cols_lhs + competitor_cols + N races of race_cols + series_cols_rhs
    Note that series_cols_rhs etc are canconical names.
     A typical final table for display is multi-index with 2-levels, (Lvl.GROUP, Lvl.FIELD), e.g. ("R1", "Elapsed Time")
     In a multi-index column dataframe they are Lvl.FIELD names.
    """
    fleet: FleetType
    series_cols_lhs: list[Col] = field(
        default_factory=list)  # First columns on table's LHS
    competitor_cols: list[Col] | None = None
    race_cols: list[Col] | None = None
    series_cols_rhs: list[Col] = field(
        default_factory=list)  # Final columns in table.
    caption: str | None = None
    footnote: Footnotes = Footnotes()
    is_no_display_cols: bool = False

    # def __post_init__(self):
    #     self.footnote = Footnotes()


# These are the different types of tables.
HTML_TABLES: dict[str, HtmlTableSpec] = {
   "sign_on_off_sheet":
    HtmlTableSpec(fleet=FleetType.SCRATCH,
                  competitor_cols=[Col.SAIL_NO, Col.BOAT_NAME, Col.HELM, Col.CREW, Col.CLUB],
                  caption="Sign On/Off",
    ),
    "scratch_club_med_detail":
    HtmlTableSpec(fleet=FleetType.SCRATCH,
                  series_cols_lhs = [canonical(SemanticCol.RANK_SERIES, fleet=FleetType.SCRATCH)],
                  competitor_cols=[Col.SAIL_NO, Col.BOAT_NAME, Col.HELM, Col.CREW, Col.CLUB],
                  race_cols=[#
                      canonical(SemanticCol.DISCARD_RACE, fleet=FleetType.SCRATCH), # MUST BE PRESENT!
                      Col.TIME_ELAPSED_HMS,
                      # resolve_col(SemanticCol.RACE_PLACE, fleet=FleetType.SCRATCH),
                      # resolve_col(SemanticCol.CORRECTED_RACE_POINTS, fleet=FleetType.SCRATCH),
                      canonical(SemanticCol.POINTS_RACE_COMPACT, fleet=FleetType.SCRATCH),
                      canonical(SemanticCol.RANK_RACE, fleet=FleetType.SCRATCH),
                  ],
                  series_cols_rhs = [canonical(SemanticCol.POINTS_SERIES_TOTAL, fleet=FleetType.SCRATCH),
                                     canonical(SemanticCol.POINTS_SERIES_NET, fleet=FleetType.SCRATCH)],
                  caption="Scratch",
    ),
   "scratch_med_detail":
   HtmlTableSpec(fleet=FleetType.SCRATCH,
                  series_cols_lhs = [canonical(SemanticCol.RANK_SERIES, fleet=FleetType.SCRATCH)],
                  competitor_cols=[Col.SAIL_NO, Col.BOAT_NAME, Col.HELM, Col.CREW, Col.CLUB],
                  race_cols=[#
                      canonical(SemanticCol.DISCARD_RACE, fleet=FleetType.SCRATCH), # MUST BE PRESENT!
                      #     #     # Col.TIME_ELAPSED_HMS,
                      canonical(SemanticCol.POINTS_RACE_COMPACT, fleet=FleetType.SCRATCH),
                      # canonical(SemanticCol.RANK_RACE, fleet=FleetType.SCRATCH),
                  ],
                  series_cols_rhs = [canonical(SemanticCol.POINTS_SERIES_NET, fleet=FleetType.SCRATCH)],
                  caption="Scratch",
    ),
   "scratch_med_detail_CORRECT":
   HtmlTableSpec(fleet=FleetType.SCRATCH,
                  series_cols_lhs = [canonical(SemanticCol.RANK_SERIES, fleet=FleetType.SCRATCH)],
                  competitor_cols=[Col.SAIL_NO, Col.BOAT_NAME, Col.HELM, Col.CREW],
                  race_cols=[#
                      canonical(SemanticCol.DISCARD_RACE, fleet=FleetType.SCRATCH), # MUST BE PRESENT!
                      Col.TIME_ELAPSED_HMS,
                      # resolve_col(SemanticCol.RACE_PLACE, fleet=FleetType.SCRATCH),
                      # resolve_col(SemanticCol.CORRECTED_RACE_POINTS, fleet=FleetType.SCRATCH),
                      canonical(SemanticCol.POINTS_RACE_COMPACT, fleet=FleetType.SCRATCH),
                      canonical(SemanticCol.RANK_RACE, fleet=FleetType.SCRATCH),
                  ],
                  series_cols_rhs = [canonical(SemanticCol.POINTS_SERIES_NET, fleet=FleetType.SCRATCH)],
                  caption="Scratch",
                  ),
    "scratch_min_detail":
    HtmlTableSpec(fleet=FleetType.SCRATCH,
                  series_cols_lhs = [canonical(SemanticCol.RANK_SERIES, fleet=FleetType.SCRATCH)],
                  competitor_cols=[Col.SAIL_NO, Col.BOAT_NAME, Col.HELM, Col.CREW],
                  race_cols=[   #
                      canonical(SemanticCol.POINTS_RACE_COMPACT, fleet=FleetType.SCRATCH),
                      canonical(SemanticCol.DISCARD_RACE, fleet=FleetType.SCRATCH), # MUST BE PRESENT!
                      canonical(SemanticCol.RANK_RACE, fleet=FleetType.SCRATCH),
                  ],
                  series_cols_rhs = [canonical(SemanticCol.POINTS_SERIES_NET, fleet=FleetType.SCRATCH)],
                  caption="Scratch",
    ),
    # --------------------------------------------------------------
    "handicap_max_detail":
    HtmlTableSpec(
        fleet=FleetType.HANDICAP,
        series_cols_lhs = [canonical(SemanticCol.RANK_SERIES, fleet=FleetType.HANDICAP)],
        competitor_cols=[Col.SAIL_NO, Col.BOAT_NAME, Col.HANDICAP_PRE_SERIES, Col.HANDICAP_CONFIDENCE_PRE_SERIES],
        race_cols=[             #
            canonical(SemanticCol.DISCARD_RACE, fleet=FleetType.HANDICAP), # MUST BE PRESENT!
            Col.TIME_YARDSTICK,
            Col.TIME_HANDICAP,
            canonical(SemanticCol.PLACE_RACE, fleet=FleetType.HANDICAP),
            # resolve_col(SemanticCol.RACE_POINTS, fleet=FleetType.HANDICAP),
            # resolve_col(SemanticCol.CORRECTED_RACE_POINTS, fleet=FleetType.HANDICAP),
            canonical(SemanticCol.POINTS_RACE_COMPACT, fleet=FleetType.HANDICAP),
            Col.PERFORMANCE_RACE_SCRATCH,
            Col.BLEND_FACTOR,
            Col.HANDICAP_POST_RACE,
            canonical(SemanticCol.RANK_RACE, fleet=FleetType.HANDICAP),
        ],
        series_cols_rhs = [canonical(SemanticCol.POINTS_SERIES_NET, fleet=FleetType.HANDICAP)],
        caption="Handicap",
    ),
    "handicap_club_med_detail":
    HtmlTableSpec(
        fleet=FleetType.HANDICAP,
        series_cols_lhs = [canonical(SemanticCol.RANK_SERIES, fleet=FleetType.HANDICAP)],
        competitor_cols=[Col.SAIL_NO, Col.BOAT_NAME, Col.HELM, Col.CREW, Col.CLUB, Col.HANDICAP_PRE_SERIES, Col.HANDICAP_CONFIDENCE_PRE_SERIES],
        race_cols=[             #
            canonical(SemanticCol.DISCARD_RACE, fleet=FleetType.HANDICAP), # MUST BE PRESENT!
            canonical(SemanticCol.POINTS_RACE_COMPACT, fleet=FleetType.HANDICAP),
            #Col.RACE_PERFORMANCE,
            #Col.BLEND_FACTOR,
            Col.HANDICAP_POST_RACE,
            canonical(SemanticCol.RANK_RACE, fleet=FleetType.HANDICAP),
        ],
        series_cols_rhs = [canonical(SemanticCol.POINTS_SERIES_NET, fleet=FleetType.HANDICAP)],
        caption="Handicap",
    ),
    "handicap_med_detail":
    HtmlTableSpec(
        fleet=FleetType.HANDICAP,
        series_cols_lhs = [canonical(SemanticCol.RANK_SERIES, fleet=FleetType.HANDICAP)],
        competitor_cols=[Col.SAIL_NO, Col.BOAT_NAME, Col.HELM, Col.CREW, Col.HANDICAP_PRE_SERIES, Col.HANDICAP_CONFIDENCE_PRE_SERIES],
        race_cols=[             #
            canonical(SemanticCol.DISCARD_RACE, fleet=FleetType.HANDICAP), # MUST BE PRESENT!
            canonical(SemanticCol.POINTS_RACE_COMPACT, fleet=FleetType.HANDICAP),
            #Col.RACE_PERFORMANCE,
            #Col.BLEND_FACTOR,
            Col.HANDICAP_POST_RACE,
            canonical(SemanticCol.RANK_RACE, fleet=FleetType.HANDICAP),
        ],
        series_cols_rhs = [canonical(SemanticCol.POINTS_SERIES_NET, fleet=FleetType.HANDICAP)],
        caption="Handicap",
    ),
    "handicap_min_detail":
    HtmlTableSpec(
        fleet=FleetType.HANDICAP,
        series_cols_lhs = [canonical(SemanticCol.RANK_SERIES, fleet=FleetType.HANDICAP)],
        #competitor_cols=[Col.SAIL_NO, Col.BOAT_NAME, Col.HELM, Col.CREW],
        competitor_cols=[Col.SAIL_NO],
        race_cols=[#
            canonical(SemanticCol.DISCARD_RACE, fleet=FleetType.HANDICAP), # MUST BE PRESENT!
            canonical(SemanticCol.POINTS_RACE_COMPACT, fleet=FleetType.HANDICAP),
            canonical(SemanticCol.RANK_RACE, fleet=FleetType.HANDICAP),
        ],
        series_cols_rhs = [canonical(SemanticCol.POINTS_SERIES_NET, fleet=FleetType.HANDICAP)],
        caption="Handicap",
    ),
    "performance_med_detail":
    HtmlTableSpec(fleet=FleetType.HANDICAP,
                  series_cols_lhs = [canonical(SemanticCol.RANK_SERIES, fleet=FleetType.HANDICAP)],
                  competitor_cols=[Col.SAIL_NO, Col.BOAT_NAME, Col.HELM, Col.CREW],
                  race_cols=[#
                      Col.PERFORMANCE_RACE_SCRATCH,
                      Col.HANDICAP_POST_RACE,
                      # resolve_col(SemanticCol.RACE_PLACE, fleet=FleetType.HANDICAP),
                      # resolve_col(SemanticCol.CORRECTED_RACE_POINTS, fleet=FleetType.HANDICAP),
                      # resolve_col(SemanticCol.COMPACT_RACE_POINTS, fleet=FleetType.HANDICAP),
                      canonical(SemanticCol.RANK_RACE, fleet=FleetType.HANDICAP),
                      canonical(SemanticCol.DISCARD_RACE, fleet=FleetType.HANDICAP), # MUST BE PRESENT!
                  ],
                  series_cols_rhs=[Col.HANDICAP_POST_SERIES,Col.RISK_APPETITE],
                  caption="Performance",
    ),
    "competitor_analytics_med_detail":
    HtmlTableSpec(fleet=FleetType.HANDICAP,
                  # series_cols_lhs = [canonical(SemanticCol.RANK_SERIES, fleet=FleetType.HANDICAP)],
                  competitor_cols=[Col.SAIL_NO, Col.BOAT_NAME, Col.HELM, Col.CREW],
                  race_cols=[], # FIXME: SHould be blank
                  series_cols_rhs=[Col.HANDICAP_POST_SERIES_MEAN, Col.HANDICAP_POST_SERIES, Col.RISK_APPETITE],
                  caption="Analytics", # window title
    ),
    "race_analytics_med_detail":
    HtmlTableSpec(fleet=FleetType.HANDICAP,
                  competitor_cols=[],
                  race_cols=[Col.RACE_CHAOS, Col.PERFORMANCE_FLEET_RACE],
                  series_cols_rhs=[],
                  caption="Analytics", # window title
    ),
}                               # yapf: disable
