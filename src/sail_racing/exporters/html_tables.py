import logging
import sys
from dataclasses import dataclass
from enum import Enum, auto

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
    """Column types"""
    PLACE = auto()
    POINTS = auto()
    PROG_POINTS = auto()
    SAIL_NO = auto()
    BOAT_NAME = auto()
    HELM = auto()
    NET_POINTS = auto()
    RANK = auto()
    ELAPSED_TIME = auto()


@dataclass(frozen=True)
class ColumnSpec:
    """Column names for DataFrame and HTML display."""
    canonical: str  # DataFrame
    display: str  # HTML table name
    fmt: str | None = None  # for display in HTML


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


def get_formats(cols: tuple[Col, ...],
                fleet: FleetType) -> list[tuple[str, str | None]]:
    """Get formats matching canonical names.
    :param column_specs: 
    :param fleet: Scratch or Handicap fleets.
    :returns: 

    """
    fmts = []
    for col in cols:
        spec = COLUMN_SPECS[col][fleet]
        fmts.append((spec.canonical, spec.fmt))
    return fmts


def apply_formats(df: pd.DataFrame, formats: dict[str, str]) -> None:
    """Apply to Multi-Index df_races

    :param df: 
    :param formats: 
    :returns: 

    """
    for (race, canonical) in df.columns:
        if canonical in formats:
            df[(race, canonical)] = df[(
                race, canonical)].map(lambda v: format(v, formats[canonical]))



COLUMN_SPECS: dict[Col, dict[FleetType, ColumnSpec]] = {
    Col.POINTS: {
        FleetType.SCRATCH:  ColumnSpec(canonical="Points",          display="Pts", fmt=".1f"),
        FleetType.HANDICAP: ColumnSpec(canonical="Handicap Points", display="Hcp Pts", fmt=".1f"),
    },
    Col.NET_POINTS: {
        FleetType.SCRATCH:  ColumnSpec(canonical="Net Points", display="Series Pts", fmt=".1f"),
        FleetType.HANDICAP: ColumnSpec(canonical="Net Points", display="Hcp Series Pts", fmt=".1f"),
    },
    Col.PROG_POINTS: {
        FleetType.SCRATCH:  ColumnSpec( canonical="Progressive Points",          display="Prog. Pts", fmt=".1f"),
        FleetType.HANDICAP: ColumnSpec( canonical="Handicap Progressive Points", display="Hcp Prog.", fmt=".1f"),
    },
    Col.PLACE: {
        FleetType.SCRATCH:  ColumnSpec( canonical="Place",          display="Place", fmt=".0f"),
        FleetType.HANDICAP: ColumnSpec( canonical="Handicap Place", display="Place", fmt=".0f"),
    },
    Col.SAIL_NO: {
        FleetType.SCRATCH:  ColumnSpec("Sail No", "Sail No"),
        FleetType.HANDICAP: ColumnSpec("Sail No", "Sail No"),
    },
    Col.BOAT_NAME: {
        FleetType.SCRATCH:  ColumnSpec("Boat Name", "Boat Name"),
        FleetType.HANDICAP: ColumnSpec("Boat Name", "Boat Name"),
    },
    Col.HELM: {
        FleetType.SCRATCH:  ColumnSpec("Skipper", "Helm"),
        FleetType.HANDICAP: ColumnSpec("Skipper", "Helm"),
    },
    Col.RANK: {
        FleetType.SCRATCH:  ColumnSpec("Rank", "Rank"),
        FleetType.HANDICAP: ColumnSpec("Rank", "Rank"),
    },
    Col.ELAPSED_TIME: {
        FleetType.SCRATCH:  ColumnSpec("Elapsed Time", "Elapsed Time"),
        FleetType.HANDICAP: ColumnSpec("Elapsed Time", "Elapsed Time"),
    },
}                               # yapf: disable


@dataclass(frozen=True)
class HtmlTableSpec:
    fleet: FleetType
    race_columns: tuple[Col, ...]
    competitor_columns: tuple[Col, ...]
    caption: str | None = None
    is_no_display_cols: bool = False


HTML_TABLES: dict[str, HtmlTableSpec] = {
    "scratch_points":
    HtmlTableSpec(
        fleet=FleetType.SCRATCH,
        competitor_columns=(Col.SAIL_NO, Col.BOAT_NAME),
        race_columns=(Col.PLACE, Col.POINTS, Col.ELAPSED_TIME),
        caption="Scratch – Points",
    ),
    "handicap_points":
    HtmlTableSpec(
        fleet=FleetType.HANDICAP,
        competitor_columns=(Col.SAIL_NO, Col.BOAT_NAME),
        race_columns=(Col.PLACE, Col.POINTS),
        caption="Handicap – Points",
    ),
}
