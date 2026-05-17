import logging
import sys
from functools import cached_property
from pathlib import Path

import pandas as pd

from fair_sail_racing.adapters.excel import (
    COMPETITORS, EVENT, HANDICAP_SETTINGS, RACE, SCRATCH_SETTINGS, YARDSTICKS,
    CompetitorsSheet, EventSheet, ExcelWorkbook, HandicapSettingsSheet,
    RaceSheets, ScratchSettingsSheet, YardsticksSheet)
from fair_sail_racing.annotations import NoteType
from fair_sail_racing.columns import Col
from fair_sail_racing.domain import (CompetitorData, HandicapModel,
                                     ProgressiveEMAHandicap, RaceResults)
from fair_sail_racing.domain.races.race_results import RacesData
from fair_sail_racing.pipeline import (EventAnalysis, RacePlacings,
                                       SeriesResults, SeriesScorer)
from fair_sail_racing.runcontext import RunContext
from fair_sail_racing.utils import FleetType

from fair_sail_racing.pipeline.scratch.artifacts import RaceInput, ScratchAnalysisReady, ScratchPlaced, ScratchPlacingReady

# ##############################################################
logger = logging.getLogger(__name__)
handler = logging.StreamHandler(sys.stdout)
formatter_str: str = '%(levelname)-8s:%(pathname)-15s:%(lineno)4d: %(funcName)-12s: %(message)s'
formatter = logging.Formatter(formatter_str)
handler.setFormatter(formatter)
logger.addHandler(handler)
logger.setLevel(logging.DEBUG)  # DEBUG, INFO, WARNING, ERROR
# ##############################################################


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
        # Cache with placings and scoring columns for all divs:
        self._df_races_scoring: pd.DataFrame | None = None  # race placings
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
        self.df_competitors = self.competitors.df_validated
        self.races_raw = RaceSheets.from_workbook(wb, self.competitors)

        # Initialise RaceResults pipeline:
        self._race_results = RaceResults.from_scratch_df_base(
            df_base=self._join_races())
        return

    def test_chain_OLD(self):
        # ri = RaceInput(self._race_results.scratch._df_raw,
        #                           fleet=FleetType.SCRATCH)
        competitor_data = CompetitorData.from_dataframe(
            self.competitors.df_validated)
        sar = ScratchAnalysisReady.from_raw(self._race_results.scratch.df_base)
        spr = ScratchPlacingReady.from_analysis_ready(sar.df, competitor_data)
        sp = ScratchPlaced.from_placing_ready(spr.df)

    def _raw_to_analysis(
        self,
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
                Col.TIME_YARDSTICK_REDRESS,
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
                Col.SCORING_CODE,
                Col.SCORING_PENALTY_OR_REDRESS,
                Col.VALID,
            ]
        return df_races[keep].copy()  # type: ignore

    def _join_races(self) -> pd.DataFrame:
        dfs_races = [
            race.df_validated
            # .join(self.competitors.df[COMPETITOR_COLS], on=Col.ID)
            for race in self.races_raw.races
        ]
        df_races = pd.concat(dfs_races).sort_index()
        return df_races

    # def clear_cache(self):
    #     """Clear all cached properties.
    #     Call this before any chaning any inputs to series
    #     that require a recalc.  See the @property values that will
    #     use cache or trigger a recalc.
    #     Usage:
    #     series.clear_cache()
    #     df_races_scored = series.df_races_scored # triggers recalc.
    #     """
    #     for k in list(self.__dict__):
    #         if k.startswith("_") and "cache" in k:
    #             del self.__dict__[k]

    # def _get_races_with_handicap_cached(
    #     self,
    #     handicap_model: HandicapModel,
    # ):
    #     """Calc or get the cached handicap results.
    #     Works for different handicap models.
    #     Doesn't do placings or score the series.
    #     :param handicap_model:
    #     :returns: df_races_analysis from cache if available.
    #     """
    #     if not hasattr(self, "_races_cache"):
    #         self._races_cache = {}
    #     key = type(handicap_model)
    #     if key not in self._races_cache:
    #         # logger.debug(f'Calculating handicaps and creating cache!')
    #         self._races_cache[key] = self._calc_races_with_handicap(
    #             handicap_model)
    #     return self._races_cache[key]

    def _calc_races_with_handicap(
        self,
        handicap_model: HandicapModel,
    ) -> pd.DataFrame:
        """Raw race data with performance and handicap calcs added.
        Applies the correct handicap model.
        No placing or scoring!
        :param handicap_model: 
        :returns: df_races ready for analysis
         """
        # Start with base data:
        df_races_handicapping = self._raw_to_analysis(
            self._race_results.handicap.df_base, fleet=FleetType.HANDICAP)
        n_races = df_races_handicapping.index.get_level_values(
            Col.RACE_NO).nunique()
        _, n_her_required = self.handicap_settings.get_discards_allowed(
            race_count=n_races)
        df_races_handicapping = handicap_model.assign_blend_factors(
            df_races_handicapping, n_her_required)
        df_races_analysis = (handicap_model.calc_handicap_data(
            self.df_competitors, df_races_handicapping))

        return df_races_analysis  # analysis ready

    @cached_property
    def race_results(self) -> RaceResults:
        """Compute placings using cacheing.
        Results in df_scoring are ready for series scoring.
        """

        n_races = self._race_results.scratch.df_base.index.get_level_values(
            Col.RACE_NO).nunique()
        n_scratch_discards = self.scratch_settings.get_discards_allowed(
            race_count=n_races)
        n_total_handicap_discards, n_her_required = self.handicap_settings.get_discards_allowed(
            race_count=n_races)
        # --------------------------------------------------------------
        # ==============================================================
        # Scratch calc from validated to scoring ready.
        competitor_data = CompetitorData.from_dataframe(
            self.competitors.df_validated)

        self._race_results.scratch.set_analysis(  #
            self._raw_to_analysis(self._race_results.scratch.df_base,
                                  fleet=FleetType.SCRATCH),
            fleet=FleetType.SCRATCH)

        self._race_results.scratch.set_placing(
            competitor_data.races_placing_with_divisions(
                self._race_results.scratch.df_analysis,
                fleet=FleetType.SCRATCH))

        # Scratch race scoring:
        #if self._race_results.scratch.df_scoring is None:
        self._race_results.scratch.set_scoring(
            RacePlacings.compute_race_placings_and_rank(
                self._race_results.scratch.df_placing,
                fleet=FleetType.SCRATCH))

        # ==============================================================
        #  Calculate handicap data:

        # Initialise to be a copy of scratch:
        self._race_results.handicap = RacesData(
            df_base=self._race_results.scratch.df_base.copy())
        # Update with Col.TIME_YARDSTICK_REDRESS:
        self._race_results.handicap.df_base = RacePlacings.calc_redress_yardstick_time(
            self._race_results.scratch.df_scoring,
            self._race_results.handicap.df_base)

        self._race_results.handicap.set_analysis(
            self._calc_races_with_handicap(
                ProgressiveEMAHandicap(
                    self.df_competitors, self.handicap_settings.df_validated[
                        Col.HANDICAP_BLENDING_BALANCE].iloc[0])),
            fleet=FleetType.HANDICAP)

        # self._race_results.handicap.set_analysis(
        #     self._get_races_with_handicap_cached(
        #         ProgressiveEMAHandicap(
        #             self.df_competitors, self.handicap_settings.df_validated[
        #                 Col.HANDICAP_BLENDING_BALANCE].iloc[0])),
        #     fleet=FleetType.HANDICAP)

        self._race_results.handicap.set_placing(
            competitor_data.races_placing_with_divisions(
                self._race_results.handicap.df_analysis,
                fleet=FleetType.HANDICAP))

        self._race_results.handicap.set_scoring(
            RacePlacings.compute_race_placings_and_rank(
                self._race_results.handicap.df_placing,
                fleet=FleetType.HANDICAP))
        # ==============================================================

        # Make notes:
        self._race_results.scratch.notes.add(
            f"Number of races = {n_races}."
            f"  Number of discards = {n_scratch_discards}.",
            note_type=NoteType.INFO)
        self._race_results.handicap.notes.add(
            f"Number of races = {n_races}."
            f"  Number of Handicap Establishment Races (HERs) required = {n_her_required}."
            f"  Total number of discards = {n_total_handicap_discards}.",
            note_type=NoteType.INFO)

        return self._race_results  # scoring ready

    @cached_property
    def results(self) -> SeriesResults:
        """Calculate results using cacheing.
        :returns: Complete scoring results.
        """
        ss = SeriesScorer()
        ea = EventAnalysis()
        # Note: Reference to self.race_results triggers the placing calc.
        ss_scratch = ss.compute_series_scores(
            self,
            self.race_results.scratch.df_scoring,
            fleet=FleetType.SCRATCH)
        ss_handicap = ss.compute_series_scores(
            self,
            self.race_results.handicap.df_scoring,
            fleet=FleetType.HANDICAP)
        df_fleet_stats = ea.compute_series_statistics(
            self.race_results.handicap.df_analysis)
        df_competitor_stats_event = ea.compute_competitor_statistics_event(
            self.race_results.handicap.df_analysis)
        analysis_results = ea.calc_performance_data(
            self.race_results.handicap.df_analysis)
        series_results = SeriesResults(
            ss_scratch,
            ss_handicap,
            analysis_results,
            df_competitor_stats_event=df_competitor_stats_event,
            df_fleet_stats_by_race=df_fleet_stats)
        return series_results
