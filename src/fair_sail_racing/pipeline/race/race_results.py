# Copyright (c) 2025-2026 Neil Temperley
# SPDX-License-Identifier: MIT
# See the LICENSE file in the project root for full license text.
# https://github.com/neiltemperley/fair-sail-racing
"""Storage for races data."""
import logging
import sys
from dataclasses import dataclass, field

import pandas as pd
from fair_sail_racing.annotations import NotesCollector
from fair_sail_racing.schema import Col, Val
from fair_sail_racing.utils import FleetType

# ##############################################################
logger = logging.getLogger(__name__)
handler = logging.StreamHandler(sys.stdout)
formatter_str: str = '%(levelname)-8s:%(pathname)-15s:%(lineno)4d: %(funcName)-12s: %(message)s'
formatter = logging.Formatter(formatter_str)
handler.setFormatter(formatter)
logger.addHandler(handler)
logger.setLevel(logging.INFO)  # DEBUG, INFO, WARNING, ERROR
# ##############################################################


@dataclass
class RacesData:
    """These are various stages in Race Data for all races
    up to scoring ready data.
    Holds division and team race data.
    
    Note:
    * There are separate scratch and handicap versions of this class.
    * All DataFrames are Single RangeIndex (Pandas Default) x (Pandas Default) long format
    * Most frames share an index with the spreadsheet raw DataFrame
    * DataFrames are created by a pipeline ready for next stage.
    * Set DataFrames using the "set_for..." methods!
    """
    # 1. Validated basic data.
    # Note: handicap version has some extra columns:
    df_base: pd.DataFrame = None  # type: ignore

    # 2. Minimal time data, READY FOR analysis or to add divisions:
    # Note: Doesn't hold HANDICAP_POST_SERIES.
    df_for_analysis: pd.DataFrame = None  # type: ignore

    # 3. Divisions added, READY FOR placing (i.e. race scoring and rank)
    df_for_placing: pd.DataFrame = None  # type: ignore

    # 4. Placing done, READY FOR series scoring (i.e. series scoring with discards and rank). Has discard column.
    df_for_series_scoring: pd.DataFrame = None  # type: ignore
    # If teams exist the team races data is here:
    df_for_team_series_scoring: pd.DataFrame | None = None

    # Safety. When True DataFrame is read-only.
    _frozen: bool = field(default=False, init=False, repr=False)

    # Keep track race-related notes specific to scratch or handicap.
    notes: NotesCollector = field(default_factory=NotesCollector)
    team_notes: NotesCollector = field(default_factory=NotesCollector)

    def __repr__(self):
        max_rows = 20
        s = f"\nClass: {self.__class__.__name__} >>>>\n"
        s += (">> df_base         \t=\n" + self.df_base.to_string(        max_rows=max_rows, float_format=lambda x: f"{x:.3f}") + "\n") # yapf: disable
        s += (">> df_for_analysis \t=\n" + self.df_for_analysis.to_string(max_rows=max_rows, float_format=lambda x: f"{x:.3f}") + "\n") # yapf: disable
        s += (">> df_for_placing  \t=\n" + self.df_for_placing.to_string( max_rows=max_rows, float_format=lambda x: f"{x:.3f}") + "\n") # yapf: disable
        s += (">> df_for_scoring  \t=\n" + self.df_for_series_scoring.to_string( max_rows=max_rows, float_format=lambda x: f"{x:.3f}") + "\n") # yapf: disable
        if self.df_for_team_series_scoring is not None:
            s += (">> df_for_team_series_scoring  \t=\n" + self.df_for_team_series_scoring.to_string( max_rows=max_rows, float_format=lambda x: f"{x:.3f}") + "\n") # yapf: disable
        return s

    # def __post_init__(self):
    #     self.notes = NotesCollector()

    def set_for_analysis(self, df: pd.DataFrame,
                         fleet: FleetType) -> "RacesData":
        """Sets the core race data and analysis-ready dataframe.
        No Divisions.
        Handicap version has all handicap-related derived data, performances etc.
        :param df: Has complete data for analysis. Index levels (Col.RACE_NO, Col.ID) x (Pandas Default)
        :param fleet: 
        :returns: 

        """
        if self._frozen:
            raise RuntimeError("Cannot modify frozen RacesData!")
        if self.df_base is None:
            raise ValueError(
                "Cannot add divisions and set df_core without raw data!")
        self.df_for_analysis = df.copy()
        # Embed to make clear:
        self.df_for_analysis[Col.FLEET] = fleet
        self.df_for_analysis.attrs[
            "name"] = "df_for_analysis"  # for simple tracking
        with pd.option_context("display.max_rows", 10, "display.max_columns", None, "display.width", 0, "display.max_colwidth", None, "display.precision", 3, "display.expand_frame_repr", False): # yapf: disable
            logger.debug(f'SETTING: Fleet = {fleet.value}: self.df_analysis \t= \n{self.df_for_analysis}') # yapf: disable
        return self

    def set_for_placing(self, df: pd.DataFrame):
        """Sets the placing-ready dataframe.
        Has Divisions added.
        :param df: Essentials for placings calcs for all races. Index levels (Pandas Integers) x (Pandas Default)
        :returns: self

        """
        if self._frozen:
            raise RuntimeError("Cannot modify frozen RacesData!")
        if self.df_for_analysis is None:
            raise ValueError(
                "Cannot add divisions and set df_placing without core data!")
        self.df_for_placing = df
        logger.debug('SETTING: self.df_for_placing \t= \n%s', df.to_string(max_rows=14, float_format=lambda x: f"{x:.3f}")) # yapf: disable
        return self

    def set_for_scoring(self, race_data: tuple[pd.DataFrame,
                                               pd.DataFrame | None]):
        """Sets the scoring-ready dataframe
        :param race_data: (df_for_series_scoring, df_for_team_series_scoring) Essentials for series scoring all races. Has all placings. Index levels (Pandas Integers) x (Pandas Default)
        :returns: self
        """
        if self._frozen:
            raise RuntimeError("Cannot modify frozen RacesData!")
        if self.df_for_placing is None:
            raise ValueError("Cannot set df_for_scoring before df_placing!")

        self.df_for_series_scoring, self.df_for_team_series_scoring = race_data

        logger.debug('SETTING: df_for_series_scoring \t= \n%s', self.df_for_series_scoring.to_string(max_rows=14, float_format=lambda x: f"{x:.3f}")) # yapf: disable
        if self.df_for_team_series_scoring is not None:
            logger.debug('SETTING: self.df_for_team_series_scoring \t= \n%s', self.df_for_team_series_scoring.to_string(max_rows=14, float_format=lambda x: f"{x:.3f}")) # yapf: disable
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
    Pipeline data for scratch and handicap racing results.
    """
    scratch: RacesData
    # Computed later from scratch results.
    handicap: RacesData = None  # type: ignore

    # Shared notes common to scratch and handicap:
    notes: NotesCollector = field(default_factory=NotesCollector)

    @classmethod
    def from_scratch_df_base(cls, df_base: pd.DataFrame) -> "RaceResults":
        return cls(scratch=RacesData(df_base=df_base), )

    @property
    def fleet_size(self):
        """Size of registered fleet.
        e.g. DNC penalty is fleet_size + 1
        :returns: fleet_size
        """
        mask = (  #
            (self.scratch.df_for_placing[Col.DIVISION_TYPE].eq(
                Val.DIVISION_TYPE_FLEET))
            & (self.scratch.df_for_placing[Col.DIVISION].eq(
                Val.DIVISION_VALUE_ALL)))
        fleet_size = self.scratch.df_for_placing.loc[mask,
                                                     Col.GROUP_SIZE].iloc[0]
        # fleet_size = (
        #     self.scratch.df_for_placing  #
        #     .groupby([Col.DIVISION_TYPE, Col.DIVISION])[Col.GROUP_SIZE]  #
        #     .first()  #
        #     .loc[(Col.DIVISION_TYPE_FLEET, Col.DIVISION_VALUE_ALL)])
        return fleet_size

    @property
    def n_races_gross(self) -> int:
        """Total number of races without discards.
        """
        return int(self.scratch.df_base[Col.RACE_NO].nunique())  # type: ignore

    # def __setattr__(self, name, value):
    #     """
    #     Prints whenever a value is set!
    #     ##############################################################
    #     COMMENT OUT WHOLE FUNCTION WHEN NOT NEEDED!
    #     :param name: Attribute name
    #     :param value:
    #     :returns:

    #     """
    #     with pd.option_context("display.max_rows", 10, "display.max_columns", None, "display.width", 0, "display.max_colwidth", None, "display.precision", 3, "display.expand_frame_repr", False): # yapf: disable
    #         logger.debug(f'SETTING: {name} \t= \n{value}') # yapf: disable
    #         # logger.debug(f'{name} = {type(value)}') # yapf: disable
    #     super().__setattr__(name, value) # set it
    # # ##############################################################
