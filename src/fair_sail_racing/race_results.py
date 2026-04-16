"""Storage for race data."""
# from __future__ import annotations

import logging
import sys
from dataclasses import dataclass, field

import pandas as pd
from .utils import FleetType

from .columns.canonical import Col

# ##############################################################
logger = logging.getLogger(__name__)
handler = logging.StreamHandler(sys.stdout)
formatter_str: str = '%(levelname)-8s:%(filename)-15s:%(lineno)4d: %(funcName)-12s: %(message)s'
formatter = logging.Formatter(formatter_str)
handler.setFormatter(formatter)
logger.addHandler(handler)
logger.setLevel(logging.DEBUG)  # DEBUG, INFO, WARNING, ERROR
# ##############################################################


@dataclass
class RacesData:
    # Validated:
    df_raw: pd.DataFrame = None  # type: ignore

    # Minimal time data, ready to add divisions:
    df_core: pd.DataFrame = None  # type: ignore

    # Divisions added, ready for placing
    df_placing: pd.DataFrame = None  # type: ignore

    # Placing done, ready for series scoring. Has discard column.
    df_scoring: pd.DataFrame = None  # type: ignore

    # Safety. When True data is read-only.
    _frozen: bool = field(default=False, init=False, repr=False)

    def set_raw_DEPRECATED(self, df: pd.DataFrame):
        if self._frozen:
            raise RuntimeError("Cannot modify frozen RacesData!")
        self.df_raw = df
        return self

    def set_core(self, df: pd.DataFrame, fleet: FleetType) -> "RacesData":
        """Sets the core race data for scratch or handicap.
        In particular handicap data has extra columns.
        :param df: 
        :param fleet: 
        :returns: 

        """
        if self._frozen:
            raise RuntimeError("Cannot modify frozen RacesData!")
        # if self.df_raw is None:
        #     raise ValueError(
        #         "Cannot add divisions and set df_core without raw data!")
        self.df_core = df.copy()
        # Embed to make clear:
        self.df_core[Col.FLEET] = fleet
        with pd.option_context("display.max_rows", 10, "display.max_columns", None, "display.width", 0, "display.max_colwidth", None, "display.precision", 3, "display.expand_frame_repr", False): # yapf: disable
            logger.debug(f'self.df_core \t= \n{self.df_core}') # yapf: disable
        return self

    def set_placing(self, df: pd.DataFrame):
        """Sets the placing-ready dataframe
        :param df: 
        :returns: self

        """
        if self._frozen:
            raise RuntimeError("Cannot modify frozen RacesData!")
        if self.df_core is None:
            raise ValueError(
                "Cannot add divisions and set df_placing without core data!")
        self.df_placing = df
        # with pd.option_context("display.max_rows", 10, "display.max_columns", None, "display.width", 0, "display.max_colwidth", None, "display.precision", 3, "display.expand_frame_repr", False): # yapf: disable
        #     logger.debug(f'df \t= \n{df}') # yapf: disable
        return self

    def set_scoring(self, df: pd.DataFrame):
        """Sets the scoring-ready dataframe
        :param df: 
        :returns: self
        """
        if self._frozen:
            raise RuntimeError("Cannot modify frozen RacesData!")
        if self.df_placing is None:
            raise ValueError("Cannot set df_scoring before df_placing!")
        self.df_scoring = df
        with pd.option_context("display.max_rows", 10, "display.max_columns", None, "display.width", 0, "display.max_colwidth", None, "display.precision", 3, "display.expand_frame_repr", False): # yapf: disable
            logger.debug(f'df \t= \n{df}') # yapf: disable
        return self

    def freeze(self):
        """Call this to make this class data read only
        :returns: RacesData
        """
        self._frozen = True
        return self


@dataclass
class RaceResults:
    """
    Data for scratch and handicap
    """
    scratch: RacesData = field(init=False)
    handicap: RacesData = field(init=False)

    def __post_init__(self):
        # Ready for filling:
        self.scratch = RacesData()
        self.handicap = RacesData()
