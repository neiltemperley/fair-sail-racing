"""Storage for races data."""
import logging
import sys
from dataclasses import dataclass, field

import pandas as pd
from fair_sail_racing.annotations import NotesCollector
from fair_sail_racing.columns import Col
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


@dataclass
class RacesData:
    """These are various stages in Race Data for all races
    up to scoring ready data.
    """
    # 1. Validated Note: normally access via RaceResults:
    # Multi-Index (Col.RACE_NO, Col.ID) x (Pandas Default)
    _df_raw: pd.DataFrame = None  # type: ignore

    # 2. Minimal time data, ready for analysis or to add divisions:
    # Multi-Index (Col.RACE_NO, Col.ID) x (Pandas Default)
    # Note: Doesn't hold HANDICAP_POST_SERIES.
    df_analysis: pd.DataFrame = None  # type: ignore

    # 3. Divisions added, ready for placing
    # Single Index (Pandas Default) x (Pandas Default)
    df_placing: pd.DataFrame = None  # type: ignore

    # 4. Placing done, ready for series scoring. Has discard column.
    # Single Index (Pandas Default) x (Pandas Default)
    df_scoring: pd.DataFrame = None  # type: ignore

    # Safety. When True DataFrame is read-only.
    _frozen: bool = field(default=False, init=False, repr=False)

    notes: NotesCollector = field(init=False)

    def __post_init__(self):
        self.notes = NotesCollector()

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
        self.df_analysis.attrs["name"] = "df_analysis"  # for simple tracking
        with pd.option_context("display.max_rows", 10, "display.max_columns", None, "display.width", 0, "display.max_colwidth", None, "display.precision", 3, "display.expand_frame_repr", False): # yapf: disable
            logger.debug(f'SETTING: Fleet = {fleet.value}: self.df_analysis \t= \n{self.df_analysis}') # yapf: disable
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
        self.df_placing.attrs["name"] = "df_placing"  # for simple tracking
        with pd.option_context("display.max_rows", 10, "display.max_columns", None, "display.width", 0, "display.max_colwidth", None, "display.precision", 3, "display.expand_frame_repr", False): # yapf: disable
            logger.debug(f'SETTING: self.df_placing \t= \n{df}') # yapf: disable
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
        self.df_scoring.attrs["name"] = "df_scoring"  # for simple tracking
        with pd.option_context("display.max_rows", 10, "display.max_columns", None, "display.width", 0, "display.max_colwidth", None, "display.precision", 3, "display.expand_frame_repr", False): # yapf: disable
            logger.debug(f'SETTING: self.df_scoring \t= \n{df}') # yapf: disable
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

    # For notes common to scratch and handicap.
    # notes: NotesCollector = field(init=False)

    def __post_init__(self):
        # Ready for filling:
        self.scratch = RacesData(_df_raw=self.df_raw)
        self.handicap = RacesData(_df_raw=self.df_raw)
        self.notes = NotesCollector()

    @property
    def df_pre_post_series_handicaps_DEPRECATED(self) -> pd.DataFrame:
        """Return a Series of the HANDICAP_POST_RACE for the last race.

        :returns: DataFrame of post series handicaps.

        """
        first_race_no = self.handicap.df_analysis.index.get_level_values(
            Col.RACE_NO).min()
        last_race_no = self.handicap.df_analysis.index.get_level_values(
            Col.RACE_NO).max()

        df_pre = self.handicap.df_analysis.xs(
            first_race_no, level=Col.RACE_NO)[[Col.HANDICAP_PRE_RACE]]
        df_post = self.handicap.df_analysis.xs(
            last_race_no, level=Col.RACE_NO)[[Col.HANDICAP_POST_RACE]]

        df = df_pre.join(df_post)

        df = df.rename(
            columns={
                Col.HANDICAP_PRE_RACE: Col.HANDICAP_PRE_SERIES,
                Col.HANDICAP_POST_RACE: Col.HANDICAP_POST_SERIES,
            })

        with pd.option_context("display.max_rows", 10, "display.max_columns", None, "display.width", 0, "display.max_colwidth", None, "display.precision", 3, "display.expand_frame_repr", False): # yapf: disable
            logger.debug(f'df \t= \n{df}') # yapf: disable
        return df

    # ##############################################################
    # COMMENT WHEN NOT NEEDED!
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
    # ##############################################################
