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
    BLEND_FACTOR = auto()
    BOAT_NAME = auto()
    CORRECTED_ELAPSED = auto()
    DISCARD = auto()
    ELAPSED = auto()
    ELAPSED_TIME = auto()
    HELM = auto()
    NET_POINTS = auto()
    PERFORMANCE = auto()
    PLACE = auto()
    POINTS = auto()
    POST_RACE_HANDICAP = auto()
    PRE_RACE_HANDICAP = auto()
    PROGRESSIVE_POINTS = auto()
    RANK = auto()
    SAIL_NO = auto()


# Type alias:
ColumnKey = tuple[str, str]


@dataclass(frozen=True)
class ColumnSpec:
    """Column names for DataFrame and HTML display."""
    canonical: str  # DataFrame column identifier
    display: str  # HTML column identifier
    fmt: str | None = None  # for display in HTML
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
    Col.BLEND_FACTOR: {
        FleetType.SCRATCH:  ColumnSpec(canonical="Blend Factor", display="Blend Factor", fmt="{:.3f}"),
        FleetType.HANDICAP: ColumnSpec(canonical="Blend Factor", display="Blend Factor", fmt="{:.3f}"),
    },
    Col.DISCARD: {
        FleetType.SCRATCH:  ColumnSpec(canonical="Discard",          display="Discard",          is_visible=False),
        FleetType.HANDICAP: ColumnSpec(canonical="Handicap Discard", display="Handicap Discard", is_visible=False),
    },
    Col.NET_POINTS: {
        FleetType.SCRATCH:  ColumnSpec(canonical="Net Points", display="Series Pts",     fmt="{:.1f}", is_race_data=False),
        FleetType.HANDICAP: ColumnSpec(canonical="Net Points", display="Hcp Series Pts", fmt="{:.1f}", is_race_data=False),
    },
    Col.POST_RACE_HANDICAP: {
        FleetType.SCRATCH:  ColumnSpec(canonical="Post-Race Handicap", display="Post-Race Handicap", fmt="{:.3f}"),
        FleetType.HANDICAP: ColumnSpec(canonical="Post-Race Handicap", display="Post-Race Handicap", fmt="{:.3f}"),
    },
    Col.PRE_RACE_HANDICAP: {
        FleetType.SCRATCH:  ColumnSpec(canonical="Pre-Race Handicap", display="Pre-Race Handicap", fmt="{:.4f}"),
        FleetType.HANDICAP: ColumnSpec(canonical="Pre-Race Handicap", display="Pre-Race Handicap", fmt="{:.4f}"),
    },
    Col.PROGRESSIVE_POINTS: {
        FleetType.SCRATCH:  ColumnSpec( canonical="Progressive Points",          display="Prog. Pts", fmt="{:.1f}"),
        FleetType.HANDICAP: ColumnSpec( canonical="Handicap Progressive Points", display="Hcp Prog.", fmt="{:.1f}"),
    },
    Col.PERFORMANCE: {
        FleetType.SCRATCH:  ColumnSpec( canonical="Race Performance",     display="Race Performance", fmt="{:.4f}"),
        FleetType.HANDICAP: ColumnSpec( canonical="Handicap Performance", display="Hcp Performance", fmt="{:.4f}"),
    },
    Col.PLACE: {
        FleetType.SCRATCH:  ColumnSpec( canonical="Place",          display="Place", fmt="{}"),
        FleetType.HANDICAP: ColumnSpec( canonical="Handicap Place", display="Handicap Place", fmt="{}"),
    },
    Col.POINTS: {
        FleetType.SCRATCH:  ColumnSpec(canonical="Points",          display="Pts",     fmt="{:.1f}"),
        FleetType.HANDICAP: ColumnSpec(canonical="Handicap Points", display="Handicap Points", fmt="{}"),
    },
    Col.SAIL_NO: {
        FleetType.SCRATCH:  ColumnSpec("Sail No", "Sail No", is_race_data=False),
        FleetType.HANDICAP: ColumnSpec("Sail No", "Sail No", is_race_data=False),
    },
    Col.BOAT_NAME: {
        FleetType.SCRATCH:  ColumnSpec("Boat Name", "Boat Name", is_race_data=False),
        FleetType.HANDICAP: ColumnSpec("Boat Name", "Boat Name", is_race_data=False),
    },
    Col.HELM: {
        FleetType.SCRATCH:  ColumnSpec("Skipper", "Helm", is_race_data=False),
        FleetType.HANDICAP: ColumnSpec("Skipper", "Helm", is_race_data=False),
    },
    Col.RANK: {
        FleetType.SCRATCH:  ColumnSpec("Rank", "Rank", is_race_data=False),
        FleetType.HANDICAP: ColumnSpec("Rank", "Rank", is_race_data=False),
    },
    Col.ELAPSED: {
        FleetType.SCRATCH:  ColumnSpec("Elapsed", "Elapsed [s]"),
        FleetType.HANDICAP: ColumnSpec("Elapsed", "Elapsed [s]"),
    },
    Col.ELAPSED_TIME: {
        FleetType.SCRATCH:  ColumnSpec("Elapsed Time", "Elapsed Time", fmt="{:%H:%M:%S}"),
        FleetType.HANDICAP: ColumnSpec("Elapsed Time", "Elapsed Time", fmt="{:%H:%M:%S}"),
    },
    Col.CORRECTED_ELAPSED: {
        FleetType.SCRATCH:  ColumnSpec("Corrected Elapsed", "Corrected Elapsed"),
        FleetType.HANDICAP: ColumnSpec("Corrected Elapsed", "Corrected Elapsed"),
    },
}                               # yapf: disable

def colname(col: Col, fleet: FleetType):
    """Helper lookup."""
    return COLUMN_SPECS[col][fleet].canonical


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
