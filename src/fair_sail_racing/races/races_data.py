"""Storage for races data."""
import logging
import sys
from dataclasses import dataclass, field

import pandas as pd

from ..columns.canonical import Col
from ..utils import FleetType

# ##############################################################
logger = logging.getLogger(__name__)
handler = logging.StreamHandler(sys.stdout)
formatter_str: str = '%(levelname)-8s:%(filename)-15s:%(lineno)4d: %(funcName)-12s: %(message)s'
formatter = logging.Formatter(formatter_str)
handler.setFormatter(formatter)
logger.addHandler(handler)
logger.setLevel(logging.INFO)  # DEBUG, INFO, WARNING, ERROR
# ##############################################################


@dataclass
class RacesData:
    # 1. Validated Note: normally access via RaceResults:
    _df_raw: pd.DataFrame = None  # type: ignore

    # 2. Minimal time data, ready for analysis or to add divisions:
    df_analysis: pd.DataFrame = None  # type: ignore

    # 3. Divisions added, ready for placing
    df_placing: pd.DataFrame = None  # type: ignore

    # 4. Placing done, ready for series scoring. Has discard column.
    df_scoring: pd.DataFrame = None  # type: ignore

    # Safety. When True data is read-only.
    _frozen: bool = field(default=False, init=False, repr=False)

    # def set_raw(self, df: pd.DataFrame):
    #     logger.warning('FIXME: DEPRECATED')
    #     if self._frozen:
    #         raise RuntimeError("Cannot modify frozen RacesData!")
    #     self._df_raw = df
    #     with pd.option_context("display.max_rows", 10, "display.max_columns", None, "display.width", 0, "display.max_colwidth", None, "display.precision", 3, "display.expand_frame_repr", False): # yapf: disable
    #         logger.debug(f'df_raw \t= \n{self._df_raw}') # yapf: disable
    #     return self

    def set_analysis(self, df: pd.DataFrame, fleet: FleetType) -> "RacesData":
        """Sets the core race data and analysis-ready dataframe.
        No Divisions.
        Handicap version has all handicap-related derived data, performances etc.
        :param df: Has complete data for analysis. Index levels (Col.RACE_NO, Col.ID) x (Pandas Default)
        :param fleet: 
        :returns: 

        """
        if self._frozen:
            raise RuntimeError("Cannot modify frozen RacesData!")
        if self._df_raw is None:
            raise ValueError(
                "Cannot add divisions and set df_core without raw data!")
        self.df_analysis = df.copy()
        # Embed to make clear:
        self.df_analysis[Col.FLEET] = fleet
        with pd.option_context("display.max_rows", 10, "display.max_columns", None, "display.width", 0, "display.max_colwidth", None, "display.precision", 3, "display.expand_frame_repr", False): # yapf: disable
            logger.debug(f'Fleet = {fleet.value}: self.df_analysis \t= \n{self.df_analysis}') # yapf: disable
        return self

    def set_placing(self, df: pd.DataFrame):
        """Sets the placing-ready dataframe.
        Has Divisions added.
        :param df: Essentials for placings calcs for all races. Index levels (Pandas Integers) x (Pandas Default)
        :returns: self

        """
        if self._frozen:
            raise RuntimeError("Cannot modify frozen RacesData!")
        if self.df_analysis is None:
            raise ValueError(
                "Cannot add divisions and set df_placing without core data!")
        self.df_placing = df
        with pd.option_context("display.max_rows", 10, "display.max_columns", None, "display.width", 0, "display.max_colwidth", None, "display.precision", 3, "display.expand_frame_repr", False): # yapf: disable
            logger.debug(f'self.df_placing \t= \n{df}') # yapf: disable
        return self

    def set_scoring(self, df: pd.DataFrame):
        """Sets the scoring-ready dataframe
        :param df: Essentials for series scoring all races. Has all placings. Index levels (Pandas Integers) x (Pandas Default)
        :returns: self
        """
        if self._frozen:
            raise RuntimeError("Cannot modify frozen RacesData!")
        if self.df_placing is None:
            raise ValueError("Cannot set df_scoring before df_placing!")
        self.df_scoring = df
        with pd.option_context("display.max_rows", 10, "display.max_columns", None, "display.width", 0, "display.max_colwidth", None, "display.precision", 3, "display.expand_frame_repr", False): # yapf: disable
            logger.debug(f'self.df_scoring \t= \n{df}') # yapf: disable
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
    # Validated input race data common to scratch and handicap (mininal derived data):
    df_raw: pd.DataFrame  # MultiIndex level (Col.RACES_NO, Col.ID) x (Pandas Default)
    scratch: RacesData = field(init=False)
    handicap: RacesData = field(init=False)

    def __post_init__(self):
        # Ready for filling:
        self.scratch = RacesData(_df_raw=self.df_raw)
        self.handicap = RacesData(_df_raw=self.df_raw)

    def __setattr__(self, name, value):
        """Comment out when not needed.
        :param name: Attribute name
        :param value: 
        :returns: 

        """
        with pd.option_context("display.max_rows", 10, "display.max_columns", None, "display.width", 0, "display.max_colwidth", None, "display.precision", 3, "display.expand_frame_repr", False): # yapf: disable
            logger.debug(f'SETTING: {name} \t= \n{value}') # yapf: disable
            # logger.debug(f'{name} = {type(value)}') # yapf: disable
        super().__setattr__(name, value) # set it
