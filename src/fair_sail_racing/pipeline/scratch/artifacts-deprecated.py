"""State approach to managing data.
TEST CODE OF A PIPELINE ELEMENTS"""
import logging
import sys

import pandas as pd
from fair_sail_racing.schema import Col
from fair_sail_racing.domain.competitors.competitor_data import CompetitorData
from fair_sail_racing.utils import FleetType

from ..placing.race_placings import RacePlacings

#from functools import cached_property

# ##############################################################
logger = logging.getLogger(__name__)
handler = logging.StreamHandler(sys.stdout)
formatter_str: str = '%(levelname)-8s:%(pathname)-15s:%(lineno)4d: %(funcName)-12s: %(message)s'
formatter = logging.Formatter(formatter_str)
handler.setFormatter(formatter)
logger.addHandler(handler)
logger.setLevel(logging.DEBUG)  # DEBUG, INFO, WARNING, ERROR
# ##############################################################


class Artifact:
    dependencies = ()


class Input(Artifact):
    """Used to get graph started.
    
    def run(target, raw_df):
    ctx = {}
    ctx[Input] = Input(raw_df)
    return _build(target, ctx)
    
    """

    def __init__(self, df):
        self.df = df


class RaceInput(Artifact):

    def __init__(self, df_raw: pd.DataFrame, fleet: FleetType):
        self.df: pd.DataFrame = df_raw
        self.fleet: FleetType = fleet


class ScratchAnalysisReady(Artifact):
    dependencies: tuple = (RaceInput, )

    def __init__(self, df_raw: pd.DataFrame):
        self.df = df_raw

    @classmethod
    def from_raw(cls, df_races: pd.DataFrame):
        """
        Reduced view for handicapping, analysis and statistics.
        :param df_races: Levels (Col.RACE_NO, Col.ID) x (Pandas Default)
        :param fleet: 
        :returns: MultiIndex levels (Col.RACE_NO, Col.ID) x (Pandas Default)
        """
        fleet = FleetType.SCRATCH

        if fleet is FleetType.HANDICAP:
            keep = [
                Col.SAIL_NO,
                Col.REGISTERED,
                Col.TIME_ELAPSED_RAW,
                Col.TIME_YARDSTICK_SCRATCH,
                Col.TIME_PLACING_HANDICAP,
                Col.SCORING_CODE,
                Col.SCORING_PENALTY_OR_REDRESS,
                #Col.VALID_PLACING_TIME,
            ]
        else:
            keep = [
                Col.SAIL_NO,
                Col.REGISTERED,
                Col.TIME_ELAPSED_RAW,
                Col.TIME_YARDSTICK_SCRATCH,
                Col.TIME_PLACING_SCRATCH,
                Col.SCORING_CODE,
                Col.SCORING_PENALTY_OR_REDRESS,
                #Col.VALID_PLACING_TIME,
            ]
        return cls(df_races[keep].copy().df)  # type: ignore


class ScratchPlacingReady(Artifact):
    # dependencies: tuple = (ScratchAnalysis, CompetitorInput, DivisionCounts)

    def __init__(self, df):
        self.df = df

    @classmethod
    def from_analysis_ready(cls, df_races: pd.DataFrame,
                            competitor_data: CompetitorData):
        """
        Returns df_races reduced to data required for placings
        with all divisions added and fleet sizes and teams attached.
        
        # Columns now include:
        # ['RACE_NO', 'ID', 'Team', 'division_type', 'division', 'fleet_size', ...]
        :param df_races: multi-index, validated without division data.
        :param competitor_data: contains division information
        :returns: single index, all races with division data ready for placing calcs.
        """
        df_placing = competitor_data.races_for_placing_with_divisions(
            df_races, fleet=FleetType.SCRATCH)
        return cls(df_placing)  # not multi-index


class ScratchPlaced(Artifact):
    # dependencies: tuple = (ScratchAnalysis, CompetitorInput, DivisionCounts)

    def __init__(self, df):
        self.df = df

    @classmethod
    def from_placing_ready(
        cls,
        df_races_placing: pd.DataFrame,
    ):
        """
        :param df_races_placings: long format (many rows) for all division types
        :return: Multi-index DataFrame matching shape of df_races with placings and points.
        """

        df_scratch = RacePlacings.compute_race_placings_and_rank(
            df_races_placing,
            fleet=FleetType.SCRATCH,
        )
        return cls(df_scratch)
        # self._race_results.handicap.set_scoring(df_handicap)
