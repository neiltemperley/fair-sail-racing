"""Define the different kinds of HTML tables possible."""
from __future__ import annotations

import json
import logging
import re
import sys
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import datetime, timezone
from importlib.metadata import PackageNotFoundError, metadata
from typing import cast

import numpy as np
import pandas as pd

from ..columns.canonical import Col  # , ColumnKey, ColumnKind, canonical
from ..columns.html import ColumnSpec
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


def match_labels(labels: pd.Index, spec: ColumnSpec) -> np.ndarray:
    """
    Vectorized mask for Index or MultiIndex.
    Works on hierachical columns, or rows depending on labels.
    - parent_group_pattern matches the parent of the leaf (label_str[-2])
    - display_name matches the leaf (label_str[-1])
    :param labels:
    :param spec: 
    Returns a boolean numpy array aligned with the original labels.
    """
    if isinstance(labels, pd.MultiIndex):
        # Convert to DataFrame of strings
        df_labels = labels.to_frame(index=False).astype(str)
        leaf = df_labels.iloc[:, -1]
        parent = df_labels.iloc[:,
                                -2] if df_labels.shape[1] > 1 else pd.Series(
                                    [""] * len(labels))
    else:
        leaf = pd.Series(labels.astype(str))
        parent = pd.Series([""] * len(labels))

    # Start mask all True
    mask = np.ones(len(labels), dtype=bool)

    # Match leaf
    # logger.debug(f'spec.display_name \t= {spec.display_name}')
    # logger.debug(f'leaf \t= \n{leaf}')
    if spec.display_name is not None:
        mask &= (leaf.to_numpy() == spec.display_name)

    # Match parent group using regex
    # if spec.group == "_Race" and parent is not None:
    if parent is not None:
        regex = re.compile(RACE_AND_SERIES_PATTERN)
        # Vectorized match using str.match
        mask &= parent.str.match(regex).to_numpy()

    return mask


def match_labels_OLD1(labels: pd.Index, spec: ColumnSpec) -> np.ndarray:
    """
    Vectorized mask for Index or MultiIndex.
    - parent_group_pattern matches the parent of the leaf (label_str[-2])
    - display_name matches the leaf (label_str[-1])
    Returns a boolean numpy array.
    Usage: match_labels(df.index, ...) OR match_labels(df.columns, ...)
    Works on multi-index columns ("Race", "R1", "Elapsed Time")
    OR rows ("Race Chaos")
    :param labels: column or row headers.
    :param spec: specification for display names and groups. 
    """
    if isinstance(labels, pd.MultiIndex):
        # Convert MultiIndex to a DataFrame of strings
        df = labels.to_frame(index=False).astype(str)
        # Leaf = last column
        leaf = df.iloc[:, -1].to_numpy()
        # Parent = second-to-last column if exists, else None
        parent = df.iloc[:, -2].to_numpy() if df.shape[1] > 1 else None
    else:
        # Single-level Index
        leaf = labels.astype(str).to_numpy()
        parent = None

    # Start mask with all True
    mask = np.ones(len(labels), dtype=bool)

    # Apply leaf match
    if spec.display_name is not None:
        mask &= leaf == spec.display_name

    # Apply parent group regex match
    if spec.group == "_Race":
        # if spec.parent_group_pattern and parent is not None:
        #regex = re.compile(spec.parent_group_pattern)
        regex = re.compile(RACE_AND_SERIES_PATTERN)
        # vectorized_match = np.array([bool(regex.match(x))
        #                              for x in parent])  # pyright: ignore
        # mask &= vectorized_match
        mask &= parent.str.match(regex).to_numpy()  # pyright: ignore

        # logger.debug(f'labels \t= \n{labels}')
    return mask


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


@dataclass(frozen=True)
class HtmlTableSpec:
    """Define an HTML Table contents."""
    fleet: FleetType
    competitor_cols: list[Col] | None = None
    race_cols: list[Col] | None = None
    series_cols: list[Col] | None = None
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
                  competitor_cols=[Col.SAIL_NO, Col.BOAT_NAME, Col.HELM, Col.CREW, Col.CLUB],
                  race_cols=[#
                      Col.TIME_ELAPSED_HMS,
                      # resolve_col(SemanticCol.RACE_PLACE, fleet=FleetType.SCRATCH),
                      # resolve_col(SemanticCol.CORRECTED_RACE_POINTS, fleet=FleetType.SCRATCH),
                      canonical(SemanticCol.COMPACT_RACE_POINTS, fleet=FleetType.SCRATCH),
                      canonical(SemanticCol.RACE_DISCARD, fleet=FleetType.SCRATCH), # MUST BE PRESENT!
                      canonical(SemanticCol.RANK_RACE, fleet=FleetType.SCRATCH),
                  ],
                  caption="Scratch",
    ),
   "scratch_med_detail":
    HtmlTableSpec(fleet=FleetType.SCRATCH,
                  competitor_cols=[Col.SAIL_NO, Col.BOAT_NAME, Col.HELM, Col.CREW],
                  race_cols=[#
                      Col.TIME_ELAPSED_HMS,
                      # resolve_col(SemanticCol.RACE_PLACE, fleet=FleetType.SCRATCH),
                      # resolve_col(SemanticCol.CORRECTED_RACE_POINTS, fleet=FleetType.SCRATCH),
                      canonical(SemanticCol.COMPACT_RACE_POINTS, fleet=FleetType.SCRATCH),
                      canonical(SemanticCol.RACE_DISCARD, fleet=FleetType.SCRATCH), # MUST BE PRESENT!
                      canonical(SemanticCol.RANK_RACE, fleet=FleetType.SCRATCH),
                  ],
                  caption="Scratch",
    ),
    "scratch_min_detail":
    HtmlTableSpec(fleet=FleetType.SCRATCH,
                  competitor_cols=[Col.SAIL_NO, Col.BOAT_NAME, Col.HELM, Col.CREW],
                  race_cols=[#
                      canonical(SemanticCol.COMPACT_RACE_POINTS, fleet=FleetType.SCRATCH),
                      canonical(SemanticCol.RACE_DISCARD, fleet=FleetType.SCRATCH), # MUST BE PRESENT!
                      canonical(SemanticCol.RANK_RACE, fleet=FleetType.SCRATCH),
                  ],
                  caption="Scratch",
    ),
    "handicap_max_detail":
    HtmlTableSpec(
        fleet=FleetType.HANDICAP,
        competitor_cols=[Col.SAIL_NO, Col.BOAT_NAME, Col.HANDICAP_PRE_SERIES, Col.HANDICAP_CONFIDENCE_PRE_SERIES],
        race_cols=[             #
            Col.TIME_YARDSTICK,
            Col.TIME_HANDICAP,
            canonical(SemanticCol.PLACE_RACE, fleet=FleetType.HANDICAP),
            # resolve_col(SemanticCol.RACE_POINTS, fleet=FleetType.HANDICAP),
            # resolve_col(SemanticCol.CORRECTED_RACE_POINTS, fleet=FleetType.HANDICAP),
            canonical(SemanticCol.COMPACT_RACE_POINTS, fleet=FleetType.HANDICAP),
            Col.PERFORMANCE_RACE_SCRATCH,
            Col.BLEND_FACTOR,
            Col.HANDICAP_POST_RACE,
            canonical(SemanticCol.RANK_RACE, fleet=FleetType.HANDICAP),
            canonical(SemanticCol.RACE_DISCARD, fleet=FleetType.HANDICAP), # MUST BE PRESENT!
        ],
        series_cols=[canonical(SemanticCol.RANK_SERIES, fleet=FleetType.HANDICAP),],
        caption="Handicap",
    ),
    "handicap_club_med_detail":
    HtmlTableSpec(
        fleet=FleetType.HANDICAP,
        competitor_cols=[Col.SAIL_NO, Col.BOAT_NAME, Col.HELM, Col.CREW, Col.CLUB, Col.HANDICAP_PRE_SERIES, Col.HANDICAP_CONFIDENCE_PRE_SERIES],
        race_cols=[             #
            canonical(SemanticCol.COMPACT_RACE_POINTS, fleet=FleetType.HANDICAP),
            #Col.RACE_PERFORMANCE,
            #Col.BLEND_FACTOR,
            Col.HANDICAP_POST_RACE,
            canonical(SemanticCol.RANK_RACE, fleet=FleetType.HANDICAP),
            canonical(SemanticCol.RACE_DISCARD, fleet=FleetType.HANDICAP), # MUST BE PRESENT!
        ],
        caption="Handicap",
    ),
    "handicap_med_detail":
    HtmlTableSpec(
        fleet=FleetType.HANDICAP,
        competitor_cols=[Col.SAIL_NO, Col.BOAT_NAME, Col.HELM, Col.CREW, Col.HANDICAP_PRE_SERIES, Col.HANDICAP_CONFIDENCE_PRE_SERIES],
        race_cols=[             #
            canonical(SemanticCol.COMPACT_RACE_POINTS, fleet=FleetType.HANDICAP),
            #Col.RACE_PERFORMANCE,
            #Col.BLEND_FACTOR,
            Col.HANDICAP_POST_RACE,
            canonical(SemanticCol.RANK_RACE, fleet=FleetType.HANDICAP),
            canonical(SemanticCol.RACE_DISCARD, fleet=FleetType.HANDICAP), # MUST BE PRESENT!
        ],
        caption="Handicap",
    ),
    "handicap_min_detail":
    HtmlTableSpec(
        fleet=FleetType.HANDICAP,
        competitor_cols=[Col.SAIL_NO, Col.BOAT_NAME, Col.HELM, Col.CREW],
        #competitor_cols=[Col.SAIL_NO, Col.BOAT_NAME],
        race_cols=[#
            canonical(SemanticCol.COMPACT_RACE_POINTS, fleet=FleetType.HANDICAP),
            canonical(SemanticCol.RANK_RACE, fleet=FleetType.HANDICAP),
            canonical(SemanticCol.RACE_DISCARD, fleet=FleetType.HANDICAP), # MUST BE PRESENT!
        ],
        caption="Handicap",
    ),
    "performance_med_detail":
    HtmlTableSpec(fleet=FleetType.HANDICAP,
                  competitor_cols=[Col.SAIL_NO, Col.BOAT_NAME, Col.HELM, Col.CREW],
                  race_cols=[#
                      Col.PERFORMANCE_RACE_SCRATCH,
                      Col.HANDICAP_POST_RACE,
                      # resolve_col(SemanticCol.RACE_PLACE, fleet=FleetType.HANDICAP),
                      # resolve_col(SemanticCol.CORRECTED_RACE_POINTS, fleet=FleetType.HANDICAP),
                      # resolve_col(SemanticCol.COMPACT_RACE_POINTS, fleet=FleetType.HANDICAP),
                      canonical(SemanticCol.RANK_RACE, fleet=FleetType.HANDICAP),
                      canonical(SemanticCol.RACE_DISCARD, fleet=FleetType.HANDICAP), # MUST BE PRESENT!
                  ],
                  series_cols=[Col.HANDICAP_POST_SERIES,Col.RISK_APPETITE],
                  caption="Performance",
    ),
    "competitor_analytics_med_detail":
    HtmlTableSpec(fleet=FleetType.HANDICAP,
                  competitor_cols=[Col.SAIL_NO, Col.BOAT_NAME, Col.HELM, Col.CREW],
                  race_cols=[], # FIXME: SHould be blank
                  series_cols=[Col.HANDICAP_POST_SERIES_MEAN, Col.HANDICAP_POST_SERIES, Col.RISK_APPETITE],
                  caption="Analytics", # window title
    ),
    "race_analytics_med_detail":
    HtmlTableSpec(fleet=FleetType.HANDICAP,
                  competitor_cols=[],
                  race_cols=[Col.RACE_CHAOS, Col.PERFORMANCE_FLEET_RACE],
                  series_cols=[],
                  caption="Analytics", # window title
    ),
}                               # yapf: disable


def rank_style_OLD(rank) -> str:
    """Return the CSS class to style 1st, 2nd, 3rd.
    Works if there is an equal 1st or 2nd.
    :param rank: 
    :returns: CSS class name

    """
    logger.debug(f'rank \t= {rank}')
    if rank in [1]:
        return "race-1st"
    elif rank in [2]:
        return "race-2nd"
    elif rank in [3]:
        return "race-3rd"
    return ""


# def rename_and_build_styler_OLD(
#     df: pd.DataFrame,
#     table_spec: HtmlResultTableSpec,
#     axis: Literal["columns", "rows"],
#     is_discard_brackets=True,
# ) -> tuple[pd.DataFrame, Styler]:
#     """
#     Rename the ``df``Frame columns for display and
#     build a Pandas Styler for a display DataFrame.
#     This is a universal styler that works on columns-based OR rows-based dataframes.
#     Automatically detects race columns using regex.
#     We rename columns here.  You can't rename styled columns.
#     :param df:
#     :param table_spec:
#     :param axis: Whether main labels are "columns", e.g. Race results or "rows" e.g. Race analytics.
#     :param is_discard_brackets: if True add real brackets to discard columns which are objects or sting types (not timedeltas)
#     :returns: df_display and styler
#     """
#     # --------------------------------------------------------------
#     # Only these columns get the discard style applied:
#     discard_label_specs: list[ColumnSpec] = [
#         # HTML_COLUMN_SPECS[canonical(SemanticCol.RACE_POINTS,
#         #                             fleet=table_spec.fleet)],
#         # HTML_COLUMN_SPECS[canonical(SemanticCol.CORRECTED_RACE_POINTS,
#         #                             fleet=table_spec.fleet)],
#         HTML_COLUMN_SPECS[canonical(SemanticCol.COMPACT_RACE_POINTS,
#                                     fleet=table_spec.fleet)],
#         # HTML_COLUMN_SPECS[canonical(Col.ELAPSED_TIME)],
#     ]
#     # --------------------------------------------------------------
#     place_col = canonical(Col.RACE_POINTS, table_spec.fleet)
#     all_cols: list[Col] = ((table_spec.competitor_cols or []) +
#                            (table_spec.race_cols or []) +
#                            (table_spec.series_cols or []))

#     label_specs: list[ColumnSpec] = [
#         HTML_COLUMN_SPECS[col] for col in all_cols
#     ]
#     # --------------------------------------------------------------
#     discard_col: str = html_colspec(SemanticCol.RACE_DISCARD,
#                                     fleet=table_spec.fleet).display_name
#     # ==============================================================
#     # Rename (must rename BEFORE styling)!
#     df_display = df.copy()
#     rename_map = rename_canonical_to_display(all_cols)
#     df_display = rename_labels(df_display, rename_map, axis=axis)

#     styler: Styler = df_display.style
#     hidden_labels: list[tuple[str, str]] = []
#     # --------------------------------------------------------------
#     # IMPORTANT: collect ALL formatters first (Styler.format is NOT additive)
#     formatters: dict[tuple[str, str], str] = {}

#     # Holder for cell (table data) css class strings.
#     df_td_classes = pd.DataFrame("",
#                                  index=df_display.index,
#                                  columns=df_display.columns)
#     labels = df_display.columns if axis == "columns" else df_display.index

#     # ==============================================================
#     # Find which label_specs match DataFrame cols/rows headers/labels:
#     for label_spec in label_specs:
#         mask = match_labels(labels, label_spec)
#         if not mask.any():
#             continue
#         if label_spec.css_class:
#             if axis == "columns":
#                 df_td_classes.loc[:, mask] = (
#                     df_td_classes.loc[:, mask].astype(str) +
#                     f" {label_spec.css_class}")
#             else:
#                 df_td_classes.loc[mask, :] = (
#                     df_td_classes.loc[mask, :].astype(str) +
#                     f" {label_spec.css_class}")

#         if label_spec.fmt:
#             # Apply a format to matching columns/rows:
#             if axis == "columns":
#                 for col in df_display.columns[mask]:
#                     formatters[col] = label_spec.fmt  # type: ignore
#             else:
#                 for row in df_display.index[mask]:
#                     formatters[row] = label_spec.fmt  # type: ignore

#         if not label_spec.is_visible:
#             if axis == "columns":
#                 hidden_labels.extend(df_display.columns[mask])
#             else:
#                 hidden_labels.extend(df_display.index[mask])

#     # ==============================================================
#     if axis == "columns":
#         # Style the top few boats:
#         points_col_name = html_colspec(SemanticCol.COMPACT_RACE_POINTS,
#                                        fleet=table_spec.fleet).display_name
#         points_colspec = html_colspec(SemanticCol.COMPACT_RACE_POINTS,
#                                       fleet=table_spec.fleet)
#         points_mask = match_labels(labels, points_colspec)
#         logger.debug(f'points_mask \t= \n{points_mask}')
#         # points_mask = (df_display.columns.get_level_values(
#         #     Col.GROUP).str.match(RACE_PATTERN) &
#         #                (df_display.columns.get_level_values(Col.FIELD)
#         #                 == points_col_name))

#         # Kill any html on a condensed score e.g. "1.05<br>DNS""
#         df_points_numeric = (df_display.loc[:,
#                                             points_mask].astype(str).replace(
#                                                 r"<.*", "",
#                                                 regex=True).astype(float))

#         # logger.debug(
#         #     f'df.loc[:, points_mask] \t= \n{df_display.loc[:, points_mask]}')
#         # logger.debug(f'points_numeric \t= \n{df_points_numeric}')
#         if not df_points_numeric.empty:
#             df_td_classes.loc[:, points_mask] += np.select([
#                 df_points_numeric.eq(1),
#                 df_points_numeric.eq(2),
#                 df_points_numeric.eq(3),
#             ], [
#                 " race-1st",
#                 " race-2nd",
#                 " race-3rd",
#             ],
#                                                            default="")

#         # with pd.option_context("display.max_rows", None, "display.max_columns", None, "display.width", 0, "display.max_colwidth", None, "display.precision", 3, "display.expand_frame_repr", False): # yapf: disable
#         #     logger.debug(
#         #         f'df_td_classes.loc[:, points_mask] \t= \n{df_td_classes.loc[:, points_mask]}'
#         #     )

#         # --------------------------------------------------------------
#         # Mark discard columns:
#         all_groups = df_display.columns.get_level_values(Col.GROUP)
#         # Mask of strings and object columns (safe to add discard brackets):
#         df_str_cols = df_display.select_dtypes(include=["object", "string"])
#         str_cols_mask = df_display.columns.isin(df_str_cols.columns)

#         for label_spec in discard_label_specs:
#             # logger.debug(
#             #     f"Looking for display_name = {label_spec.display_name}")
#             # logger.debug(
#             #     f"Available FIELD values = {set(df.columns.get_level_values(Col.FIELD))}"
#             # )
#             labels_mask = match_labels(labels, label_spec)
#             for race in all_groups.unique():
#                 discard_key = (race, discard_col)
#                 if discard_key not in df_display.columns:
#                     continue
#                 row_mask = (df_display[discard_key] == True)
#                 race_col_mask = (all_groups == race)
#                 col_mask = race_col_mask & labels_mask
#                 df_td_classes.loc[row_mask, col_mask] += " discard"
#                 # Maybe add real brackets (better for cut-and-paste of final HTML table):
#                 if is_discard_brackets:
#                     # Only on str columns; don't try and add brackets to timedelta for example:
#                     col_mask_str = col_mask & str_cols_mask
#                     df_display.loc[row_mask,
#                                    col_mask_str] = "(" + df_display.loc[
#                                        row_mask,
#                                        col_mask_str].astype(str) + ")"

#     # ==============================================================
#     # logger.debug("Formatter keys:\n%s", list(formatters.keys()))
#     # logger.debug(f'formatters \t= \n{formatters}')
#     # Apply Formatters ONCE for whole dataframe (critical fix)
#     if axis == "columns":
#         styler.format(formatters, na_rep="")  # type: ignore
#     else:
#         idx = pd.IndexSlice
#         for label, fmt in formatters.items():
#             styler.format(fmt, subset=idx[label, :], na_rep="")

#     # Apply classes:
#     styler.set_td_classes(df_td_classes)

#     if hidden_labels:
#         styler.hide(subset=hidden_labels, axis=1 if axis == "columns" else 0)

#     # Hide the index column in rendered output
#     if axis == "columns":
#         styler.hide(axis="index")

#     # It's probably best to set table styles in each template
#     # instead of this!
#     styler.set_table_styles(TABLE_STYLES)  # type: ignore

#     # with pd.option_context("display.max_rows", None, "display.max_columns", None, "display.width", 0, "display.max_colwidth", None, "display.precision", 3, "display.expand_frame_repr", False): # yapf: disable
#     #     logger.debug(f'Styling Classes: df_td_classes \t= \n{df_td_classes}')
#     #     logger.debug(f'df \t= \n{df_display}')
#     return df_display, styler
