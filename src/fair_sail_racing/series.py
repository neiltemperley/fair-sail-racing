import logging
import sys
from dataclasses import dataclass
from functools import cached_property
from pathlib import Path

import pandas as pd

from .columns.canonical import Col
from .competitors.competitor_data import CompetitorData
from .ema_handicap import HandicapModel, ProgressiveEMAHandicap
from .excel.models.competitors import CompetitorsSheet
from .excel.models.event import EventSheet
from .excel.models.handicap_settings import HandicapSettingsSheet
from .excel.models.races import RaceSheets
from .excel.models.scratch_settings import ScratchSettingsSheet
from .excel.models.yardsticks import YardsticksSheet
from .excel.specs.competitors import COMPETITORS
from .excel.specs.event import EVENT
from .excel.specs.race import RACE
from .excel.specs.settings import HANDICAP_SETTINGS, SCRATCH_SETTINGS
from .excel.specs.yardsticks import YARDSTICKS
from .excel.workbook import ExcelWorkbook
from .placing.engine import RacePlacings
from .races.races_data import RaceResults
from .runcontext import RunContext
from .scoring.engine import SeriesScorer
from .scoring.scoring_results import ScoreResults, SeriesResults
from .utils import FleetType

# ##############################################################
logger = logging.getLogger(__name__)
handler = logging.StreamHandler(sys.stdout)
formatter_str: str = '%(levelname)-8s:%(pathname)-15s:%(lineno)4d: %(funcName)-12s: %(message)s'
formatter = logging.Formatter(formatter_str)
handler.setFormatter(formatter)
logger.addHandler(handler)
logger.setLevel(logging.DEBUG)  # DEBUG, INFO, WARNING, ERROR
# ##############################################################


@dataclass
class ScoreSeriesResults_DEPRECATED:
    """Value here will be cached if referenced by
    @property see below.
    To force recalc preceed with self.clear_cache()"""
    series_scores_scratch: ScoreResults
    series_scores_handicap: ScoreResults
    df_races_scored: pd.DataFrame  # final scored races DataFrame before presentation.
    df_table_series: pd.DataFrame  # for presentation


class Series:
    """
    Total number of boats determines penalty points for DSQ etc.
    Also manages Performance and Handicapping:
      Harmonic Mean of Corrected Elapsed times is the reference Elapsed Time
      used for handicapping.
    Also contains progressive series scores.
    Note: Series focusses on managing drops and proper scoring using RRS A8.
    """

    def __init__(self, race_series_workbook: str, run_context: RunContext):
        """
        To get one race: race1 = self.df_races.loc[2] # Race 2
        # To look at all races:
        for race_no, df_race in df.groupby(level=Col.RACE_NO):
          pass
        
        :param name: series name
        :param race_series_workbook: 
        :param run_context: overrides etc.

        """
        # self.name = name
        self.race_series_workbook = Path(race_series_workbook)
        self.run_context = run_context
        # --------------------------------------------------------------
        self.df_competitors: pd.DataFrame
        # self.df_races: pd.DataFrame  # raw race input data.
        # All series race data (handicaps and placings) without scoring:
        # Validated all races multi-index [Col.RACE_NO, Col.ID] with handicap data.
        # self.df_races: pd.DataFrame = None  # type: ignore

        # Cache with placings and scoring columns for all divs:
        self._df_races_scoring: pd.DataFrame | None = None  # race placings
        # self._df_races_scored: pd.DataFrame | None = None  # With discard columns added.

        # self.group_specs = [
        #     GroupSpec(col=Col.CLUB, min_size=5, name="club"),
        #     # GroupSpec(col=Col.TEAM, min_size=3, name="team"),
        # ]
        # NOTES: Sat 21 Feb 2026 09:51:31 AEDT #############################
        # for spec in self.series.group_specs:
        #     df_group_scores = self.compute_group_scores(
        #         df,
        #         group_col=spec.col,
        #         max_points=max_points,
        #         min_group_number=spec.min_size,
        #     )
        # group_results[spec.name] = df_group_scores
        # self.group_races: dict[str, pd.DataFrame] = {
        # }  # something like this to hold groups.
        # All group results by race:
        # self.all_groups_races: dict[FleetType, dict[GroupType,
        #                                             pd.DataFrame]] = {}

        # --------------------------------------------------------------
        wb = ExcelWorkbook(self.race_series_workbook)
        wb.resolve_sheets(sheets_specs=[
            EVENT, SCRATCH_SETTINGS, HANDICAP_SETTINGS, YARDSTICKS, COMPETITORS
        ])
        wb.resolve_race_sheets(race_spec=RACE)

        self.event = EventSheet.from_workbook(wb)
        self.scratch_settings = ScratchSettingsSheet.from_workbook(wb)
        self.handicap_settings = HandicapSettingsSheet.from_workbook(wb)
        self.yardsticks = YardsticksSheet.from_workbook(wb)
        self.competitors = CompetitorsSheet.from_workbook(
            wb, yardsticks=self.yardsticks)
        competitor_data = CompetitorData.from_dataframe(
            self.competitors.df_validated)

        # with pd.option_context("display.max_rows", 10, "display.max_columns", None, "display.width", 0, "display.max_colwidth", None, "display.precision", 3, "display.expand_frame_repr", False): # yapf: disable
        #     logger.debug(f'self.competitors.df \t= \n{self.competitors.df}')

        #self.discards = DiscardsSheet.from_workbook(wb)
        #self.handicapping = HandicappingSheet.from_workbook(wb)
        self.races_raw = RaceSheets.from_workbook(wb, self.competitors)
        #
        self.df_competitors = self.competitors.df_validated
        # for Divisions and Teams
        # self.df_group_memberships: pd.DataFrame = self.competitors.group_tracker.to_dataframe(self.df_competitors)

        # Empty container for scratch and handicap races dataframes:
        self.races = RaceResults(df_raw=self._join_races())

        self.races.scratch.set_analysis( #
            self.raw_to_analysis(self.races.scratch._df_raw, fleet=FleetType.SCRATCH), fleet=FleetType.SCRATCH)
        self.races.handicap.set_analysis(
            self.calc_races_with_handicap(
                ProgressiveEMAHandicap(
                    self.df_competitors,
                    self.handicap_settings.df_validated[Col.HANDICAP_BLENDING_BALANCE].iloc[0])),
            fleet=FleetType.HANDICAP)

        # Races ready for placing; widened with division/team membership counts etc.
        self.races.scratch.set_placing(competitor_data.races_placing_with_divisions(
             self.races.scratch.df_analysis, fleet=FleetType.SCRATCH))
        self.races.handicap.set_placing(competitor_data.races_placing_with_divisions(
            self.races.handicap.df_analysis, fleet=FleetType.HANDICAP))

        self.df_table_performance: pd.DataFrame = pd.DataFrame() # Series performance results.

        # self.df_table_series: see property
        # --------------------------------------------------------------
        return

    def raw_to_analysis(self,
        df_races: pd.DataFrame,
        fleet: FleetType,
    ) -> pd.DataFrame:
        """
        Reduced view for handicapping, analysis and statistics.
        :param df_races: Levels (Col.RACE_NO, Col.ID) x (Pandas Default)
        :param fleet: 
        :returns: MultiIndex levels (Col.RACE_NO, Col.ID) x (Pandas Default)
        """
        if fleet is FleetType.HANDICAP:
            keep = [
                Col.SAIL_NO,
                Col.REGISTERED,
                Col.TIME_ELAPSED,
                Col.TIME_YARDSTICK,
                Col.SCORING_CODE,
                Col.SCORING_PENALTY_OR_REDRESS,
                Col.VALID,
            ]
        else:
            keep = [
                Col.SAIL_NO,
                Col.REGISTERED,
                Col.TIME_ELAPSED,
                Col.TIME_YARDSTICK,
                # Col.TIME_HANDICAP,
                Col.SCORING_CODE,
                Col.SCORING_PENALTY_OR_REDRESS,
                Col.VALID,
            ]
        return df_races[keep].copy() # type: ignore


    def clear_cache(self):
        """Clear all cached properties.
        Call this before any chaning any inputs to series
        that require a recalc.  See the @property values that will
        use cache or trigger a recalc.
        Usage:
        series.clear_cache()
        df_races_scored = series.df_races_scored # triggers recalc.
        """
        for k in list(self.__dict__):
            if k.startswith("_") and "cache" in k:
                del self.__dict__[k]


    def _join_races(self) -> pd.DataFrame:
        dfs_races = [
            race.df_validated
            # .join(self.competitors.df[COMPETITOR_COLS], on=Col.ID)
            for race in self.races_raw.races
        ]
        df_races = pd.concat(dfs_races).sort_index()
        return df_races

    # def _placer(self, fleet: FleetType) -> RacePlacings:
    #     """Factory: always create the correct placer."""
    #     if fleet == FleetType.HANDICAP:
    #         return HandicapPlacings(series=self)
    #     else:
    #         return ScratchPlacings(series=self)

    def calc_races_with_handicap(
        self,
        handicap_model: HandicapModel,
    ) -> pd.DataFrame:

        """Calcs all race related results
        but doesn't do placings or score the series.
        Results are cached. But is usually only called once anyway!

        :param handicap_model: 
        :returns: 

        """
        df_races, df_table_performance = self._get_races_with_handicap_cached(handicap_model)
        # self.df_races = df_races
        self.df_table_performance = df_table_performance
        # with pd.option_context("display.max_rows", 10, "display.max_columns", None, "display.width", 0, "display.max_colwidth", None, "display.precision", 3, "display.expand_frame_repr", False): # yapf: disable
        #     logger.debug(f'df_table_performance \t= \n{df_table_performance}')
        return df_races

    def _get_races_with_handicap_cached(
        self,
        handicap_model: HandicapModel,
    ):

        """Calc or get the cached handicap results.
        Works for different handicap models.

        :param handicap_model: 
        :returns: 

        """
        if not hasattr(self, "_races_cache"):
            self._races_cache = {}
        key = type(handicap_model)
        if key not in self._races_cache:
            # logger.debug(f'Calculating handicaps and creating cache!')
            self._races_cache[key] = self._calc_races_with_handicap(handicap_model)
        return self._races_cache[key]

    def _calc_races_with_handicap(
            self,
            handicap_model: HandicapModel,
    ) -> tuple[pd.DataFrame, pd.DataFrame]:
        """Raw race data with performance and handicap calcs added.
        Applies the correct handicap model.
        No scoring!
        Must CALL THIS AFTER CREATING A SERIES.
        """
        # Start with raw data:
        df_races = self.raw_to_analysis(self.races.handicap._df_raw, fleet=FleetType.HANDICAP)
        n_races = df_races.index.get_level_values(Col.RACE_NO).nunique()
        _, n_her_required = self.handicap_settings.get_discards_allowed(race_count=n_races)
        df_races = handicap_model.assign_blend_factors(df_races, n_her_required)

        _, df_races, df_performance = handicap_model.calc_handicap_data(self.df_competitors, df_races)
        # with pd.option_context("display.max_rows", 10, "display.max_columns", None, "display.width", 0, "display.max_colwidth", None, "display.precision", 3, "display.expand_frame_repr", False): # yapf: disable
        #     logger.debug(f'df_races \t= \n{df_races}') # yapf: disable
        # logger.warning('FIXME: Remove PDB!')
        # import pdb; pdb.set_trace()  #### FIXME PDB #### yapf: disable

        logger.warning('FIXME: TEMPORARILY COMMENTED OUT!!!!!!!!!!!.')
        # df_races, df_performance2 = handicap_model.calc_performance_data(self.df_competitors, df_races)
        # df_performance[Col.RISK_APPETITE] = df_performance2[Col.RISK_APPETITE]
        return df_races, df_performance

    # def calc_races_with_handicapOLD(
    #     self,
    #     handicap_model: HandicapModel,
    # ) -> pd.DataFrame:
    #     """Raw race data with performance and handicap calcs added.
    #     Applies the correct handicap model.
    #     No scoring!
    #     Must CALL THIS AFTER CREATING A SERIES.
    #     :param handicap_model:
    #     :returns:

    #     """
    #     df = self.df_races.copy()

    #     n_races = df.index.get_level_values(Col.RACE_NO).nunique()
    #     _, n_her_required = self.handicap_settings.get_discards_allowed(race_count=n_races)
    #     df = handicap_model.assign_blend_factors(df, n_her_required)
    #     _, _, self.df_table_performance = handicap_model.calc_handicap_data(self.df_competitors, df)

    #     df, df_performance = handicap_model.calc_performance_data(self.df_competitors, df)

    #     self.df_table_performance[Col.RISK_APPETITE] = df_performance[Col.RISK_APPETITE]

    #     self.df_races = df
    #     return self.df_races



    # def aggregate_series_TODO(self, df_results, group_cols):
    #     return (
    #         df_results
    #         .groupby(group_cols + [Col.ID])[Col.POINTS_RACE_ADJUSTED]
    #         .sum()
    #         .to_frame("series_points")
    #     )


    @property
    def race_results(self) -> RaceResults:
        """Compute placings using cacheing.
        Results in self.races are ready for series scoring."""
        if self.races.scratch.df_scoring is None:
            df_scratch = RacePlacings.compute_race_placings_and_rank(
                self.races.scratch.df_placing,
                fleet=FleetType.SCRATCH,
            )
            self.races.scratch.set_scoring(df_scratch)

        if self.races.handicap.df_scoring is None:
            df_handicap = RacePlacings.compute_race_placings_and_rank(
                self.races.handicap.df_placing,
                fleet=FleetType.HANDICAP,
            )
            self.races.handicap.set_scoring(df_handicap)

        return self.races

    @cached_property
    def results(self) -> SeriesResults:
        """Calculate and cache results.
        Called by @property values based on elements of SeriesResults()
        :returns: Complete scoring results.
        """
        ss = SeriesScorer()
        # Note: Reference to self.races_placed triggers the placing calc.
        ss_scratch = ss.compute_series_scores(self, self.race_results.scratch.df_scoring, fleet=FleetType.SCRATCH)
        ss_handicap = ss.compute_series_scores(self, self.race_results.handicap.df_scoring, fleet=FleetType.HANDICAP)
        df_series_stats = ss.compute_series_statistics(self.race_results.handicap.df_analysis)
        df_competitor_stats = ss.compute_competitor_statistics(self.race_results.handicap.df_analysis)
        series_results = SeriesResults(ss_scratch, ss_handicap, df_competitor_stats, df_series_stats)
        return series_results

    @property
    def df_table_series(self):
        """This triggers series calc or uses the cache
        To force recalc preceed with self.clear_cache()
        """
        return self._score_series_results.df_table_series

    # def score_series(self) -> tuple[ScoreResult, ScoreResult, pd.DataFrame, pd.DataFrame]:
    #     """This @properties enable calc and cache"""
    #     logger.debug(f'## Called!')
    #     return (series_scores_scratch, series_scores_handicap,
    #             df_races_scored, df_table_series)

    # def _get_score_series_cached(
    #     self,
    # ):
    #     """Calc or get the cached results.
    #     :returns:
    #     """
    #     if not self._score_series_cache:
    #         logger.debug(f'Calculating handicaps and creating cache!')
    #         self._score_series_cache = self._score_series()
    #     return self._score_series_cache
