"""Define the different kinds of HTML tables possible."""
from __future__ import annotations

import html
import json
import logging
import sys
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum, auto
from importlib.metadata import PackageNotFoundError, metadata
from typing import Callable, Mapping, cast

import pandas as pd
from fair_sail_racing.annotations import NotesCollector
from fair_sail_racing.schema import (COLUMN_TRANSFORM_SPECS, TRANSFORMS, Col,
                                     ColumnRequest, ColumnSpec, SemanticCol,
                                     TransformKey, canonical,
                                     resolve_column_spec)
from fair_sail_racing.utils import FleetType

# ##############################################################
logger = logging.getLogger(__name__)
handler = logging.StreamHandler(sys.stdout)
formatter_str: str = '%(levelname)-8s:%(filename)-15s:%(lineno)4d: %(funcName)-12s: %(message)s'
formatter = logging.Formatter(formatter_str)
handler.setFormatter(formatter)
logger.addHandler(handler)
logger.setLevel(logging.DEBUG)  # DEBUG, INFO, WARNING, ERROR
# ##############################################################


class Tbl(Enum):
    """Types of output tables (usually HTML)."""
    SCRATCH_MAX_DETAIL = auto()
    SCRATCH_MED_DETAIL = auto()
    SCRATCH_MED_DETAIL_CLUB = auto()
    SCRATCH_MIN_DETAIL = auto()
    #
    HANDICAP_TEST = auto()  # testing only lots of columns
    HANDICAP_MAX_DETAIL = auto()
    HANDICAP_MED_DETAIL_CLUB = auto()
    HANDICAP_MED_DETAIL = auto()
    HANDICAP_MIN_DETAIL_CLUB = auto()
    HANDICAP_MIN_DETAIL = auto()
    # Scoring based on team positions per race:
    TEAM_SCRATCH_MIN_DETAIL = auto()
    TEAM_HANDICAP_MIN_DETAIL = auto()
    # Scoring based on team totals per race:
    TEAM_TOTAL_HANDICAP_MIN_DETAIL = auto()
    TEAM_TOTAL_SCRATCH_MIN_DETAIL = auto()
    # Scoring based on end-of-series scores:
    TEAM_EOS_SCRATCH_MIN_DETAIL = auto()
    TEAM_EOS_HANDICAP_MIN_DETAIL = auto()
    #
    PERFORMANCE_MED_DETAIL = auto()
    RACE_ANALYTICS_MED_DETAIL = auto()
    FLEET_METRICS_BY_RACE = auto()
    FLEET_METRICS_EVENT = auto()
    #
    COMPETITOR_ANALYTICS_MED_DETAIL = auto()
    COMPETITOR_METRICS_EVENT = auto()
    #
    SIGN_ON_OFF_SHEET = auto()
    SAILWAVE_INPUT_FILE = auto()


def html_provenance(package_name: str) -> str:
    """Create HTML provenance metadata for embedding in reports.
    Information is drawn from installation metadata.
    
    To get valid data during development it must be an editable pip install
    e.g. pip install -e .
    Here we provide some hardwired fall-back data.
    
    Note: Don't try to acces git info.  This makes an exe git dependent!
    :param package_name: FairSailRacing
    :returns: html provenance string to embedd in html tables.
    """

    try:
        meta = cast(Mapping[str, str], metadata(package_name))
    except PackageNotFoundError:
        meta = {}

    author_raw = meta.get("Author", "Neil Temperley")
    author = author_raw.split("<")[0].strip() if author_raw else None

    data = {
        "name": meta.get("Name", package_name),
        "version": meta.get("Version", "dev"),
        "author": author,
        "generated_utc": datetime.now(timezone.utc).isoformat(),
    }

    meta_tags: list[str] = []

    if author:
        meta_tags.append(
            f'<meta name="author" content="{html.escape(author)}">')

    if data.get("name") and data.get("version"):
        generator = f'{data["name"]} {data["version"]}'
        meta_tags.append(
            f'<meta name="generator" content="{html.escape(generator)}">')

    meta_json = json.dumps(data, indent=2)

    return ("\n".join(meta_tags) + "\n" +
            '<script type="application/json" id="report-metadata">\n' +
            meta_json + "\n</script>")


# def apply_column_kinds_DEPRECATED(df_display: pd.DataFrame,
#                                   specs: dict[Col, ColumnSpec]):
#     """NOTE: THIS MAY BE USEFUL. DON'T DELETE YET!
#     After a pivot a dataframe can lose track of dtypes.
#     This can be data dependent, e.g. missing data.
#     We use this to coerce them back.
#     :param df:
#     :param specs:
#     :returns:

#     """
#     for col, spec in specs.items():
#         if spec.kind is None:
#             continue

#         #cols = [c for c in df_display.columns if c[0] == spec.label]
#         cols = [c for c in df_display.columns if c[0] == col.value]
#         # logger.debug(f'cols \t= \n{cols}')

#         if not cols:
#             continue

#         if spec.kind == "timedelta":
#             df_display[cols] = df_display[cols].apply(pd.to_timedelta)

#         elif spec.kind == "float":
#             df_display[cols] = df_display[cols].apply(pd.to_numeric,
#                                                       errors="coerce")

#         elif spec.kind == "int":
#             df_display[cols] = (df_display[cols].apply(
#                 pd.to_numeric, errors="coerce").astype("Int64"))

#         elif spec.kind == "datetime":
#             df_display[cols] = df_display[cols].apply(pd.to_datetime)

#         elif spec.kind == "bool":
#             df_display[cols] = df_display[cols].astype("boolean")

#         elif spec.kind == "string":
#             df_display[cols] = df_display[cols].astype("string")

# These define the permitted values of css_class in ColumnSpec() for table data (not columns)
# OR put these styles in the template!
# TABLE_STYLES: list[dict] = [
#     # ----------------------------------
#     # ----------------------------------
#     # Left-aligned text
#     # {
#     #     "selector": "td.left-align",  # css_class="left-aligned"
#     #     "props": [
#     #         ("text-align", "left"),
#     #         # ("white-space", "nowrap"),
#     #     ],
#     # },
# ]


@dataclass
class HtmlTableSpec:
    """Define an HTML Table contents.
    Column order is series_cols_lhs + competitor_cols + N races of race_cols + series_cols_rhs
    Note that series_cols_rhs etc are canconical names.
     A typical final table for display is multi-index with 2-levels, (Lvl.GROUP, Lvl.FIELD), e.g. ("R1", "Elapsed Time")
     In a multi-index column dataframe they are Lvl.FIELD names.
    Note: The col lists get converted to ColumnRequests, permitting simple Cols is just for short hand.
    """
    fleet: FleetType = None  # type: ignore
    series_cols_lhs: list[Col | ColumnRequest] = field(
        default_factory=list)  # First columns on table's LHS
    competitor_cols: list[Col | ColumnRequest] | None = None
    race_cols: list[Col | ColumnRequest] | None = None
    series_cols_rhs: list[Col | ColumnRequest] = field(
        default_factory=list)  # Final columns in table.
    filename_core: str = ""
    caption: str | None = None
    is_no_display_cols: bool = False
    table_notes: NotesCollector = field(default_factory=NotesCollector)
    # Quick lookup mapping:
    _column_requests_by_col: dict[Col,
                                  ColumnRequest] = field(init=False,
                                                         default_factory=dict,
                                                         repr=False)
    _column_spec_by_col: dict[Col, ColumnSpec] = field(init=False,
                                                       default_factory=dict,
                                                       repr=False)

    def __post_init__(self):
        all_cols: list = ((self.series_cols_lhs or []) +  #
                          (self.competitor_cols or []) +  #
                          (self.race_cols or []) +  #
                          (self.series_cols_rhs or []))
        self._column_requests_by_col = ColumnRequest.requests(all_cols)
        for col in self._column_requests_by_col.keys():
            _, col_spec, _ = resolve_column_spec(col,
                                                 self._column_requests_by_col)
            self._column_spec_by_col[col] = col_spec  # type: ignore

    def get_column_request(self,
                           col: Col | ColumnRequest) -> ColumnRequest | None:
        """Return the ColumnRequest for a column, if present."""
        if isinstance(col, ColumnRequest):
            col = col.col
        return self._column_requests_by_col.get(col)

    def get_column_spec(self, col: Col | ColumnRequest) -> ColumnSpec | None:
        """Return the ColumnRequest for a column, if present."""
        if isinstance(col, ColumnRequest):
            col = col.col
        return self._column_spec_by_col.get(col)

    # Canonical names of requested columns:
    # all_crs = self.all_col_requests()
    # from pprint import pformat
    # logger.debug(f'all_crs \t= \n{pformat(all_crs, width=140, sort_dicts=False)}') # yapf: disable
    # for cr in all_crs.values():
    #     colspec = COLUMN_SPECS.get(cr.col, None)
    #     if colspec is None:
    #         colspec = COLUMN_TRANSFORM_SPECS.get(cr.col)
    #     self.map_grp_display_to_canonical[(colspec.group,
    #                                        colspec.display_name)] = cr.col

    def all_col_requests(self) -> dict[Col, ColumnRequest]:
        """Provide all columns in spec in nominal order.
        :returns: dict ColumnRequest
        """
        all_cols: list = ((self.series_cols_lhs or []) +  #
                          (self.competitor_cols or []) +  #
                          (self.race_cols or []) +  #
                          (self.series_cols_rhs or []))
        return ColumnRequest.requests(all_cols)

    @property
    def all_mixed_cols(self) -> list[Col | ColumnRequest]:
        """Provide all columns in spec in nominal order.
        :returns: list
        """
        all_cols: list = ((self.series_cols_lhs or []) +  #
                          (self.competitor_cols or []) +  #
                          (self.race_cols or []) +  #
                          (self.series_cols_rhs or []))
        return all_cols

    def add_compulsory_cols(self, spec_cols: list[Col | ColumnRequest],
                            compulsory_cols: list[Col | ColumnRequest]):
        """Safely add compulsory columns if missing.
        :param spec_cols: e.g. race_cols
        :param compulsory_cols: e.g. [Col.ID, Col.RACE_NO]
        :returns: updated spec_cols

        """
        for col in compulsory_cols:
            if not spec_cols is None and col not in spec_cols:
                spec_cols.append(col)
        return spec_cols


def colreq(col: Col,
           trnsfrm_key: TransformKey = "identity",
           description: str | None = None) -> ColumnRequest:
    """Shorthand helper to ColumnRequest with an optional transform and optional description.

    :param col: 
    :param transform: transform the data on display. "identity" means no transformation.
    :param description: Column description for table notes.
       None means use default in ColumnSpec if available, else override.
    :returns: ColumnRequest
    :raises: ValueError: If the column or transform configuration is missing.
    """
    return ColumnRequest(col,
                         transform_key=trnsfrm_key,
                         description=description)  # type: ignore


# ##############################################################
# These are the different types of tables for presentation/printouts:
HTML_TABLES: dict[str | Tbl, HtmlTableSpec] = {
   Tbl.SAILWAVE_INPUT_FILE:
   HtmlTableSpec(fleet=FleetType.SCRATCH,
       competitor_cols=[Col.CLASS, Col.YARDSTICK, Col.SAIL_NO, Col.BOAT_NAME, Col.HELM, Col.CREW, Col.CLUB],
       race_cols=[ #
           Col.FLEET, Col.START_DATE, Col.TIME_START_HMS, Col.TIME_FINISH_HMS, Col.SCORING_CODE,
           Col.SCORING_PENALTY_OR_REDRESS],
       filename_core="SailWave_Input"),
    # ==============================================================
   Tbl.SIGN_ON_OFF_SHEET:
    HtmlTableSpec(fleet=None,   # type: ignore 
                  competitor_cols=[Col.SAIL_NO, Col.BOAT_NAME, Col.HELM, Col.CREW, Col.CLUB],
                  filename_core="Sign_On_Off",
                  caption="Sign On/Off",
    ),
    # ==============================================================
    Tbl.SCRATCH_MAX_DETAIL:
    HtmlTableSpec(fleet=FleetType.SCRATCH,
                  series_cols_lhs = [canonical(SemanticCol.RANK_SERIES, fleet=FleetType.SCRATCH)],
                  competitor_cols=[Col.CLASS, Col.SAIL_NO, Col.BOAT_NAME, Col.HELM, Col.CREW, Col.YARDSTICK],
                  race_cols=[ #
                      canonical(SemanticCol.DISCARD_RACE, fleet=FleetType.SCRATCH), # MUST BE PRESENT!
                      Col.RACE_NAME, # MUST BE PRESENT!
                      # trfrm(Col.TIME_ELAPSED_RAW, "identity"),
                      colreq(Col.TIME_ELAPSED_HMS, trnsfrm_key="identity"), # "identity"), # race_cols must be unique so we can't trfrm(Col.TIME_ELAPSED_RAW, "s2hms"),
                      colreq(Col.TIME_YARDSTICK_SCRATCH, trnsfrm_key="s2hms"),
                      Col.SCORING_CODE,
                      Col.SCORING_PENALTY_OR_REDRESS,
                      canonical(SemanticCol.POINTS_RACE_COMPACT, fleet=FleetType.SCRATCH),
                      canonical(SemanticCol.RANK_RACE, fleet=FleetType.SCRATCH),
                  ],
                  series_cols_rhs = [canonical(SemanticCol.POINTS_SERIES_NET, fleet=FleetType.SCRATCH)],
                  filename_core="Scratch_Results-Max_Detail",
                  caption="Scratch Results",
    ),
    Tbl.SCRATCH_MED_DETAIL:
   HtmlTableSpec(fleet=FleetType.SCRATCH,
                  series_cols_lhs = [canonical(SemanticCol.RANK_SERIES, fleet=FleetType.SCRATCH)],
                  competitor_cols=[Col.CLASS, Col.SAIL_NO, Col.BOAT_NAME, Col.HELM, Col.CREW, Col.CLUB, Col.YARDSTICK],
                  race_cols=[ #
                      canonical(SemanticCol.DISCARD_RACE, fleet=FleetType.SCRATCH), # MUST BE PRESENT!
                      Col.RACE_NAME, # MUST BE PRESENT!
                      colreq(Col.TIME_ELAPSED_RAW, "s2hms"),
                      colreq(Col.TIME_YARDSTICK_SCRATCH, "s2hms"),
                      canonical(SemanticCol.POINTS_RACE_COMPACT, fleet=FleetType.SCRATCH),
                      canonical(SemanticCol.RANK_RACE, fleet=FleetType.SCRATCH),
                  ],
                  series_cols_rhs = [canonical(SemanticCol.POINTS_SERIES_NET, fleet=FleetType.SCRATCH)],
                  filename_core="Scratch_Results-Med_Detail",
                  caption="Scratch Results",
    ),
    Tbl.SCRATCH_MED_DETAIL_CLUB:
    HtmlTableSpec(fleet=FleetType.SCRATCH,
                  series_cols_lhs = [canonical(SemanticCol.RANK_SERIES, fleet=FleetType.SCRATCH)],
                  competitor_cols=[Col.CLASS, Col.SAIL_NO, Col.BOAT_NAME, Col.HELM, Col.CREW, Col.CLUB, Col.YARDSTICK],
                  race_cols=[#
                      canonical(SemanticCol.DISCARD_RACE, fleet=FleetType.SCRATCH), # MUST BE PRESENT!
                      Col.RACE_NAME, # MUST BE PRESENT!
                      colreq(Col.TIME_ELAPSED_RAW, "s2hms"),
                      colreq(Col.TIME_YARDSTICK_SCRATCH, "s2hms"),
                      # resolve_col(SemanticCol.RACE_PLACE, fleet=FleetType.SCRATCH),
                      # resolve_col(SemanticCol.CORRECTED_RACE_POINTS, fleet=FleetType.SCRATCH),
                      canonical(SemanticCol.POINTS_RACE_COMPACT, fleet=FleetType.SCRATCH),
                      canonical(SemanticCol.RANK_RACE, fleet=FleetType.SCRATCH),
                  ],
                  series_cols_rhs = [canonical(SemanticCol.POINTS_SERIES_GROSS, fleet=FleetType.SCRATCH),
                                     canonical(SemanticCol.POINTS_SERIES_NET, fleet=FleetType.SCRATCH)],
                  filename_core="Scratch_Results-Club_Med_Detail",
                  caption="Scratch Results",
    ),
   Tbl.SCRATCH_MIN_DETAIL:
    HtmlTableSpec(fleet=FleetType.SCRATCH,
                  series_cols_lhs = [canonical(SemanticCol.RANK_SERIES, fleet=FleetType.SCRATCH)],
                  competitor_cols=[Col.CLASS, Col.SAIL_NO, Col.BOAT_NAME, Col.HELM, Col.CREW],
                  race_cols=[   #
                      canonical(SemanticCol.DISCARD_RACE, fleet=FleetType.SCRATCH), # MUST BE PRESENT!
                      Col.RACE_NAME, # MUST BE PRESENT!
                      canonical(SemanticCol.POINTS_RACE_COMPACT, fleet=FleetType.SCRATCH),
                      canonical(Col.PERFORMANCE_RACE_SCRATCH),
                      canonical(SemanticCol.RANK_RACE, fleet=FleetType.SCRATCH),
                  ],
                  series_cols_rhs = [canonical(SemanticCol.POINTS_SERIES_NET, fleet=FleetType.SCRATCH),
                                     #canonical(Col.HANDICAP_POST_SERIES),
                                     ],
                  filename_core="Scratch_Results-Min_Detail",
                  caption="Scratch Results",
    ),
    # ==============================================================
    Tbl.HANDICAP_TEST:
    HtmlTableSpec(
        fleet=FleetType.HANDICAP,
        series_cols_lhs = [canonical(SemanticCol.RANK_SERIES, fleet=FleetType.HANDICAP)],
        competitor_cols=[Col.CLASS, Col.SAIL_NO, Col.YARDSTICK, Col.HANDICAP_PRE_SERIES, Col.HANDICAP_CONFIDENCE_PRE_SERIES],
        race_cols=[             #
            canonical(SemanticCol.DISCARD_RACE, fleet=FleetType.HANDICAP), # MUST BE PRESENT!
            Col.RACE_NAME, # MUST BE PRESENT!
            colreq(Col.TIME_ELAPSED_RAW, "identity"),
            colreq(Col.TIME_YARDSTICK_SCRATCH, "identity"),
            colreq(Col.TIME_PLACING_HANDICAP, "identity"),
            Col.SCORING_CODE,
            Col.SCORING_PENALTY_OR_REDRESS,
            canonical(SemanticCol.PLACE_RACE, fleet=FleetType.HANDICAP),
            canonical(SemanticCol.POINTS_RACE, fleet=FleetType.HANDICAP),
            canonical(SemanticCol.POINTS_RACE_ADJUSTED, fleet=FleetType.HANDICAP),
            canonical(SemanticCol.POINTS_RACE_COMPACT, fleet=FleetType.HANDICAP),
            Col.PERFORMANCE_RACE_SCRATCH,
            Col.BLEND_FACTOR,
            Col.HANDICAP_POST_RACE,
            canonical(SemanticCol.RANK_RACE, fleet=FleetType.HANDICAP),
        ],
        series_cols_rhs = [canonical(SemanticCol.POINTS_SERIES_NET, fleet=FleetType.HANDICAP)],
        filename_core="Handicap_Results-TestOnly",
        caption="Hcp Test Results",
    ),
    Tbl.HANDICAP_MAX_DETAIL:
    HtmlTableSpec(
        fleet=FleetType.HANDICAP,
        series_cols_lhs = [canonical(SemanticCol.RANK_SERIES, fleet=FleetType.HANDICAP)],
        competitor_cols=[Col.CLASS, Col.SAIL_NO, Col.BOAT_NAME, Col.YARDSTICK, Col.HANDICAP_PRE_SERIES, Col.HANDICAP_CONFIDENCE_PRE_SERIES],
        race_cols=[             #
            canonical(SemanticCol.DISCARD_RACE, fleet=FleetType.HANDICAP), # MUST BE PRESENT!
            Col.RACE_NAME, # MUST BE PRESENT!
            colreq(Col.TIME_ELAPSED_RAW, trnsfrm_key="s2hms"),
            colreq(Col.TIME_YARDSTICK_SCRATCH, trnsfrm_key="s2hms"),
            colreq(Col.TIME_PLACING_HANDICAP, trnsfrm_key="s2hms"),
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
        filename_core="Handicap_Results-Max_Detail",
        caption="Handicap Results",
    ),
    Tbl.HANDICAP_MED_DETAIL_CLUB:
    HtmlTableSpec(
        fleet=FleetType.HANDICAP,
        series_cols_lhs = [canonical(SemanticCol.RANK_SERIES, fleet=FleetType.HANDICAP)],
        competitor_cols=[Col.CLASS, Col.SAIL_NO, Col.BOAT_NAME, Col.HELM, Col.CREW, Col.CLUB, Col.HANDICAP_PRE_SERIES, Col.HANDICAP_CONFIDENCE_PRE_SERIES],
        race_cols=[             #
            canonical(SemanticCol.DISCARD_RACE, fleet=FleetType.HANDICAP), # MUST BE PRESENT!
            Col.RACE_NAME, # MUST BE PRESENT!
            canonical(SemanticCol.POINTS_RACE_COMPACT, fleet=FleetType.HANDICAP),
            #Col.RACE_PERFORMANCE,
            #Col.BLEND_FACTOR,
            Col.HANDICAP_POST_RACE,
            canonical(SemanticCol.RANK_RACE, fleet=FleetType.HANDICAP),
        ],
        series_cols_rhs = [canonical(SemanticCol.POINTS_SERIES_NET, fleet=FleetType.HANDICAP)],
        filename_core="Handicap_Results-Club_Med_Detail",
        caption="Handicap Results",
    ),
    Tbl.HANDICAP_MED_DETAIL:
    HtmlTableSpec(
        fleet=FleetType.HANDICAP,
        series_cols_lhs = [canonical(SemanticCol.RANK_SERIES, fleet=FleetType.HANDICAP)],
        competitor_cols=[Col.CLASS, Col.SAIL_NO, Col.BOAT_NAME, Col.HELM, Col.CREW, Col.HANDICAP_PRE_SERIES, Col.HANDICAP_CONFIDENCE_PRE_SERIES],
        race_cols=[             #
            canonical(SemanticCol.DISCARD_RACE, fleet=FleetType.HANDICAP), # MUST BE PRESENT!
            Col.RACE_NAME, # MUST BE PRESENT!
            canonical(SemanticCol.POINTS_RACE_COMPACT, fleet=FleetType.HANDICAP),
            #Col.RACE_PERFORMANCE,
            #Col.BLEND_FACTOR,
            Col.HANDICAP_POST_RACE,
            canonical(SemanticCol.RANK_RACE, fleet=FleetType.HANDICAP),
        ],
        series_cols_rhs = [canonical(SemanticCol.POINTS_SERIES_NET, fleet=FleetType.HANDICAP)],
        filename_core="Handicap_Results-Med_Detail",
        caption="Handicap Results",
    ),
    Tbl.HANDICAP_MIN_DETAIL_CLUB:
    HtmlTableSpec(
        fleet=FleetType.HANDICAP,
        series_cols_lhs = [canonical(SemanticCol.RANK_SERIES, fleet=FleetType.HANDICAP)],
        competitor_cols=[Col.CLASS, Col.SAIL_NO, Col.BOAT_NAME, Col.HELM, Col.CREW, Col.CLUB],
        race_cols=[#
            canonical(SemanticCol.DISCARD_RACE, fleet=FleetType.HANDICAP), # MUST BE PRESENT!
            Col.RACE_NAME, # MUST BE PRESENT!
            canonical(SemanticCol.POINTS_RACE_COMPACT, fleet=FleetType.HANDICAP),
            # canonical(SemanticCol.RANK_RACE, fleet=FleetType.HANDICAP),
        ],
        series_cols_rhs = [canonical(SemanticCol.POINTS_SERIES_NET, fleet=FleetType.HANDICAP)],
        filename_core="Handicap_Results-Club_Min_Detail",
        caption="Handicap Results",
    ),
    Tbl.HANDICAP_MIN_DETAIL:
    HtmlTableSpec(
        fleet=FleetType.HANDICAP,
        series_cols_lhs = [canonical(SemanticCol.RANK_SERIES, fleet=FleetType.HANDICAP)],
        competitor_cols=[Col.CLASS, Col.SAIL_NO, Col.BOAT_NAME, Col.HELM, Col.CREW],
        race_cols=[#
            canonical(SemanticCol.DISCARD_RACE, fleet=FleetType.HANDICAP), # MUST BE PRESENT!
            Col.RACE_NAME, # MUST BE PRESENT!
            canonical(SemanticCol.POINTS_RACE_COMPACT, fleet=FleetType.HANDICAP),
            # canonical(SemanticCol.RANK_RACE, fleet=FleetType.HANDICAP),
        ],
        series_cols_rhs = [canonical(SemanticCol.POINTS_SERIES_NET, fleet=FleetType.HANDICAP)],
        filename_core="Handicap_Results-Min_Detail",
        caption="Handicap Results",
    ),
    # ==============================================================
    Tbl.TEAM_SCRATCH_MIN_DETAIL:
    HtmlTableSpec(
        fleet=FleetType.SCRATCH,
        series_cols_lhs = [canonical(SemanticCol.RANK_SERIES_TEAM, fleet=FleetType.SCRATCH)],
        competitor_cols=[Col.TEAM_NAME, Col.SAIL_NOS_TEAM, Col.BOAT_NAMES_TEAM, Col.HELMS_TEAM, Col.CREWS_TEAM, Col.CLUBS_TEAM], # Col.CLUBS_TEAM],
        race_cols=[#
            canonical(SemanticCol.DISCARD_RACE_TEAM, fleet=FleetType.SCRATCH), # MUST BE PRESENT!
            Col.RACE_NAME, # MUST BE PRESENT!
            canonical(SemanticCol.POINTS_RACE_TEAM_TOTAL_LIST, fleet=FleetType.SCRATCH),
            canonical(SemanticCol.RANK_RACE_TEAM, fleet=FleetType.SCRATCH),
            canonical(SemanticCol.POINTS_RACE_TEAM, fleet=FleetType.SCRATCH),
        ],
        series_cols_rhs = [canonical(SemanticCol.POINTS_SERIES_TEAM_NET, fleet=FleetType.SCRATCH)],
        filename_core="Team-Scratch_Results-Min_Detail",
        caption="Team: Scratch Results",
    ),
    # --------------------------------------------------------------
    Tbl.TEAM_TOTAL_SCRATCH_MIN_DETAIL:
    HtmlTableSpec(
        fleet=FleetType.SCRATCH,
        series_cols_lhs = [canonical(SemanticCol.RANK_SERIES_TEAM, fleet=FleetType.SCRATCH)],
        competitor_cols=[Col.TEAM_NAME, Col.SAIL_NOS_TEAM, Col.BOAT_NAMES_TEAM, Col.HELMS_TEAM, Col.CREWS_TEAM, Col.CLUBS_TEAM], # Col.CLUBS_TEAM],
        race_cols=[#
            canonical(SemanticCol.DISCARD_RACE_TEAM, fleet=FleetType.SCRATCH), # MUST BE PRESENT!
            Col.RACE_NAME, # MUST BE PRESENT!
            canonical(SemanticCol.POINTS_RACE_TEAM_TOTAL_LIST, fleet=FleetType.SCRATCH),
            canonical(SemanticCol.POINTS_RACE_TEAM_TOTAL, fleet=FleetType.SCRATCH),
            canonical(SemanticCol.RANK_RACE_TEAM, fleet=FleetType.SCRATCH),
            canonical(SemanticCol.POINTS_RACE_TEAM, fleet=FleetType.SCRATCH),
        ],
        series_cols_rhs = [canonical(SemanticCol.POINTS_SERIES_TEAM_TOTAL_NET, fleet=FleetType.SCRATCH)],
        filename_core="Team-Scratch_Results-Min_Detail",
        caption="Team: Scratch Results",
    ),
    Tbl.TEAM_TOTAL_HANDICAP_MIN_DETAIL:
    HtmlTableSpec(
        fleet=FleetType.HANDICAP,
        series_cols_lhs = [canonical(SemanticCol.RANK_SERIES_TEAM, fleet=FleetType.HANDICAP)],
        competitor_cols=[Col.TEAM_NAME, Col.SAIL_NOS_TEAM, Col.CLUBS_TEAM],
        race_cols=[#
            canonical(SemanticCol.DISCARD_RACE_TEAM, fleet=FleetType.HANDICAP), # MUST BE PRESENT!
            Col.RACE_NAME, # MUST BE PRESENT!
            canonical(SemanticCol.POINTS_RACE_TEAM_TOTAL_LIST, fleet=FleetType.HANDICAP),
            canonical(SemanticCol.POINTS_RACE_TEAM_TOTAL, fleet=FleetType.HANDICAP),
            canonical(SemanticCol.RANK_RACE_TEAM, fleet=FleetType.HANDICAP),
            canonical(SemanticCol.POINTS_RACE_TEAM, fleet=FleetType.HANDICAP),
        ],
        series_cols_rhs = [canonical(SemanticCol.POINTS_SERIES_TEAM_TOTAL_NET, fleet=FleetType.HANDICAP)],
        filename_core="Team-Handicap_Results-Min_Detail",
        caption="Team: Handicap Results",
    ),
    # --------------------------------------------------------------
    Tbl.TEAM_EOS_SCRATCH_MIN_DETAIL:
    HtmlTableSpec(
        fleet=FleetType.SCRATCH,
        series_cols_lhs = [canonical(SemanticCol.RANK_SERIES_TEAM, fleet=FleetType.SCRATCH)],
        competitor_cols=[Col.TEAM_NAME, Col.SAIL_NOS_TEAM, Col.BOAT_NAMES_TEAM, Col.HELMS_TEAM, Col.CREWS_TEAM, Col.CLUBS_TEAM], # Col.CLUBS_TEAM],
        race_cols=[#
            # canonical(SemanticCol.DISCARD_RACE_TEAM, fleet=FleetType.SCRATCH), # MUST BE PRESENT!
            Col.RACE_NAME, # MUST BE PRESENT!
            canonical(SemanticCol.POINTS_RACE_TEAM_TOTAL_LIST, fleet=FleetType.SCRATCH),
            canonical(SemanticCol.POINTS_RACE_TEAM, fleet=FleetType.SCRATCH),
            canonical(SemanticCol.RANK_RACE, fleet=FleetType.SCRATCH),
            canonical(SemanticCol.POINTS_RACE, fleet=FleetType.SCRATCH),
        ],
        series_cols_rhs = [canonical(SemanticCol.POINTS_SERIES_TEAM_NET, fleet=FleetType.SCRATCH)],
        filename_core="Team-EndOfSeries-Scratch_Results-Min_Detail",
        caption="Team: End-of-Series Scratch Results",
    ),

    # ==============================================================
    Tbl.PERFORMANCE_MED_DETAIL:
    HtmlTableSpec(fleet=FleetType.HANDICAP,
                  series_cols_lhs = [canonical(SemanticCol.RANK_SERIES, fleet=FleetType.HANDICAP)],
                  competitor_cols=[Col.SAIL_NO, Col.BOAT_NAME, Col.HELM, Col.CREW],
                  race_cols=[#
                      Col.RACE_NAME, # MUST BE PRESENT!
                      Col.PERFORMANCE_RACE_SCRATCH,
                      Col.HANDICAP_POST_RACE,
                      # resolve_col(SemanticCol.RACE_PLACE, fleet=FleetType.HANDICAP),
                      # resolve_col(SemanticCol.CORRECTED_RACE_POINTS, fleet=FleetType.HANDICAP),
                      # resolve_col(SemanticCol.COMPACT_RACE_POINTS, fleet=FleetType.HANDICAP),
                      canonical(SemanticCol.RANK_RACE, fleet=FleetType.HANDICAP),
                      canonical(SemanticCol.DISCARD_RACE, fleet=FleetType.HANDICAP), # MUST BE PRESENT!
                  ],
                  series_cols_rhs=[],
                  filename_core="Competitor_Performance_By_Race-Med_Detail",
                  caption="Performance",
    ),
    Tbl.COMPETITOR_ANALYTICS_MED_DETAIL:
    HtmlTableSpec(fleet=FleetType.HANDICAP,
                  # series_cols_lhs = [canonical(SemanticCol.RANK_SERIES, fleet=FleetType.HANDICAP)],
                  competitor_cols=[Col.SAIL_NO, Col.BOAT_NAME, Col.HELM, Col.CREW],
                  race_cols=[], # Should be blank
                  series_cols_rhs=[Col.HANDICAP_POST_SERIES_MEAN, Col.HANDICAP_POST_SERIES, Col.RISK_APPETITE],
                  filename_core="Event-Competitor_Analysis",
                  caption="Analytics", # window title
    ),
    Tbl.RACE_ANALYTICS_MED_DETAIL:
    HtmlTableSpec(fleet=FleetType.HANDICAP,
                  competitor_cols=[],
                  race_cols=[Col.RACE_CHAOS, Col.PERFORMANCE_FLEET_RACE],
                  series_cols_rhs=[],
                  filename_core="Race-Race_Metrics",
                  caption="Analytics", # window title
    ),

    Tbl.FLEET_METRICS_BY_RACE:
    # Rows = Fleet Metrics, Columns = R1, R2 etc.
    HtmlTableSpec(fleet=FleetType.HANDICAP,
                  series_cols_lhs = [
                      colreq(Col.RACE_CHAOS, trnsfrm_key="pct"),
                      # trfrm(Col.PERFORMANCE_FIT_IMPROVEMENT_PER_RACE_LOG, transform="log2pct"),
                      colreq(Col.RACE_RANDOMNESS, trnsfrm_key="pct"),
                      Col.PERFORMANCE_RACE_SCRATCH_MEAN,
                      Col.PERFORMANCE_RACE_HANDICAP_MEAN,
                      Col.PERFORMANCE_RACE_SCRATCH_STD_DEV,
                      Col.PERFORMANCE_RACE_HANDICAP_STD_DEV,
                  ],
                  competitor_cols=[],
                  race_cols=[],
                  series_cols_rhs=[],
                  filename_core="Race-Fleet_Metrics",
                  caption="Fleet-Race", # window title
    ),
    Tbl.FLEET_METRICS_EVENT:
    # Table: Rows = Fleet Event Metrics, Columns = Values
    HtmlTableSpec(fleet=FleetType.HANDICAP,
                  series_cols_lhs = [
                      Col.PERFORMANCE_FLEET_FIT_IMPROVEMENT_LOG_STD_DEV,
                      Col.PERFORMANCE_FLEET_FIT_LUCK_LOG_STD_DEV,
                  ],
                  competitor_cols=[],
                  race_cols=[],
                  series_cols_rhs=[],
                  filename_core="Event-Fleet_Metrics",
                  caption="Fleet: Event", # window title
    ),
    Tbl.COMPETITOR_METRICS_EVENT:
    # Table: Rows = Competitors, Columns = Metrics for the whole event/series.
    HtmlTableSpec(fleet=FleetType.HANDICAP,
                  series_cols_lhs = [],
                  competitor_cols=[Col.SAIL_NO, Col.BOAT_NAME],
                  race_cols=[],
                  series_cols_rhs=[
                      # Col.PERFORMANCE_FIT_INITIAL_CAPABILITY_LOG,
                      colreq(Col.PERFORMANCE_FIT_IMPROVEMENT_PER_RACE_LOG, trnsfrm_key="log2pct"),
                      # col(Col.PERFORMANCE_FIT_IMPROVEMENT_PER_RACE_LOG, transform="log2exp"),
                      colreq(Col.PERFORMANCE_FIT_IMPROVEMENT_PER_RACE_LOG_STD_DEV, trnsfrm_key="log2pct"),
                      colreq(Col.PERFORMANCE_FIT_RESIDUAL_LOG_RSE, trnsfrm_key="log2pct"),
                      colreq(Col.PERFORMANCE_FIT_RESIDUAL_LOG_VARIANCE, trnsfrm_key="log2pct"),
                      colreq(Col.RISK_APPETITE, trnsfrm_key="pct"),
                      Col.HANDICAP_POST_SERIES,
                  ],
                  filename_core="Event-Competitor_Metrics",
                  caption="Competitor: Event", # window title
    ),
    # --------------------------------------------------------------
}                               # yapf: disable
