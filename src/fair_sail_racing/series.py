import logging
import sys
import warnings
from functools import cached_property
from pathlib import Path

import numpy as np
import pandas as pd

from fair_sail_racing.adapters.excel import (
    COMPETITORS, EVENT, HANDICAP_SETTINGS, RACE, SCRATCH_SETTINGS,
    TEAM_SETTINGS, YARDSTICKS, CompetitorsSheet, EventSheet, ExcelWorkbook,
    HandicapSettingsSheet, RaceSheets, ScratchSettingsSheet, TeamSettingsSheet,
    YardsticksSheet)
from fair_sail_racing.annotations import NoteType
from fair_sail_racing.domain import (CompetitorData, HandicapModel,
                                     ProgressiveEMAHandicap)
from fair_sail_racing.pipeline import (EventAnalysis, RacePlacings,
                                       RaceResults, RacesData,
                                       SeriesDivisionResults,
                                       SeriesDivisionScorer, SeriesTeamResults,
                                       SeriesTeamScorer, analysis)
from fair_sail_racing.runcontext import RunContext
from fair_sail_racing.schema import Code, Col
from fair_sail_racing.utils import FleetType, SheetWarning, issue_table

# ##############################################################
logger = logging.getLogger(__name__)
handler = logging.StreamHandler(sys.stdout)
formatter_str: str = '%(levelname)-8s:%(pathname)-15s:%(lineno)4d: %(funcName)-12s: %(message)s'
formatter = logging.Formatter(formatter_str)
handler.setFormatter(formatter)
logger.addHandler(handler)
logger.setLevel(logging.INFO)  # DEBUG, INFO, WARNING, ERROR
#logger.setLevel(logging.DEBUG)  # DEBUG, INFO, WARNING, ERROR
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
        # self.df_competitors: pd.DataFrame
        # Cache with placings and scoring columns for all divs:
        self._df_races_scoring: pd.DataFrame | None = None  # race placings
        # --------------------------------------------------------------
        wb = ExcelWorkbook(self.race_series_workbook)
        # Sheet list (excluding Races):
        # Check that these can be found:
        wb.check_sheet_names(sheets_specs=[
            EVENT,
            SCRATCH_SETTINGS,
            HANDICAP_SETTINGS,
            TEAM_SETTINGS,
            YARDSTICKS,
            COMPETITORS,
        ])
        wb.resolve_race_sheet_names(race_spec=RACE)

        self.event = EventSheet.from_workbook(wb)
        self.scratch_settings = ScratchSettingsSheet.from_workbook(wb)
        self.handicap_settings = HandicapSettingsSheet.from_workbook(wb)
        self.yardsticks = YardsticksSheet.from_workbook(wb)
        self.competitors = CompetitorsSheet.from_workbook(
            wb, yardsticks=self.yardsticks)

        self.races_raw = RaceSheets.from_workbook(wb, self.competitors)
        self.races_raw.report_missing_registered_competitors()

        # --------------------------------------------------------------
        # Search and update participants then apply yardstick corrections.
        # Pipeline to reconcile competitor lists to participants in races
        # and deal with yardsticks copied across:
        df_races = self.races_raw.df_races
        df_competitors = self.competitors.df_validated
        df_races, df_competitors = self.find_new_participants(
            df_races, df_competitors)
        df_races = self.races_raw.calc_yardstick_times(df_races,
                                                       df_competitors)
        self.competitor_data = CompetitorData.from_dataframe(df_competitors)
        # Update final value:
        self.competitors.df_validated = df_competitors
        # --------------------------------------------------------------
        # Read TeamSettingssheet if TEAMS are specified in
        # COMPETITORS sheet.
        if not self.competitor_data.df_teams.empty:
            # Check and report if missing:
            wb.check_sheet_names(sheets_specs=[TEAM_SETTINGS])
            self.team_settings = TeamSettingsSheet.from_workbook(wb)
        # --------------------------------------------------------------

        # logger.debug('df_races                      \t= \n%s', df_races.to_string(max_rows=40, float_format=lambda x: f"{x:.3f}")) # yapf: disable
        # logger.debug('self.competitors.df_validated \t= \n%s', self.competitors.df_validated.to_string(max_rows=14, float_format=lambda x: f"{x:.3f}")) # yapf: disable
        # --------------------------------------------------------------
        # This contains all race data up until series scoring.
        # Initialise RaceResults pipeline:
        self._race_results = RaceResults.from_scratch_df_base(df_base=df_races)

        return

    def find_new_participants(
            self, df_races: pd.DataFrame,
            df_competitors: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
        """Analyse race participants to find all new competitors
        and add them to competitors.
        This ensures we can score each race.
        Also reports problems across the series of races.
        :param df_races: long form of all races.
        :param df_competitors: all competitors validated
        :returns: tuple of df_races with participants added, modified df_competitors

        """
        logger.warning('FIXME: 2026-10-27 10:38 May be redundant.')
        # df_competitors = self.competitors.df_validated
        # df_races = self._race_results.scratch.df_base
        race_nos = df_races[Col.RACE_NO].unique()
        # --------------------------------------------------------------
        race_participant_ids = set(df_races[Col.ID].dropna().unique())

        known_ids = set(df_competitors[Col.ID].dropna().unique())
        registered_ids = set(df_competitors.loc[df_competitors[Col.REGISTERED],
                                                Col.ID])

        unknown_ids = race_participant_ids - known_ids
        known_unregistered_ids = (race_participant_ids
                                  & known_ids) - registered_ids

        # ==============================================================
        # Unregistered unknown participants (new competitors found in races):
        #  Add them to competitor list as unregistered participants;
        #  Give them DNC entries in races they missed (below).
        if unknown_ids:
            df_competitors = self.competitors.add_competitors(
                df_races, df_competitors, list(unknown_ids))
        # ==============================================================
        # Unregistered known particpants (found on competitor list):
        #  Change status as participants on competitor list;
        #  Give them DNC entries in races they missed (below).

        # from pprint import pformat
        # logger.debug(f'known_unregistered_ids \t= \n{pformat(known_unregistered_ids, width=140, sort_dicts=False)}') # yapf: disable

        if known_unregistered_ids:
            df_competitors = self.competitors.update_participants(
                df_competitors, list(known_unregistered_ids))

        # ==============================================================
        # For newly discovered participants, create DNC entries in races they missed.
        #
        # Competitors that have been discovered as participants but were not
        # registered or previously known.
        new_participant_ids = unknown_ids | known_unregistered_ids

        # from pprint import pformat
        # logger.debug(f'new_participant_ids \t= \n{pformat(new_participant_ids, width=140, sort_dicts=False)}') # yapf: disable

        if new_participant_ids:
            # All race/competitor combinations that would exist if these competitors
            # participated throughout the event.
            expected_combinations = pd.MultiIndex.from_product(
                [race_nos, new_participant_ids],
                names=[Col.RACE_NO, Col.ID],
            )

            # Actual race/competitor combinations found in the raw race data.
            new_participant_combinations = (df_races.set_index(
                [Col.RACE_NO, Col.ID]).index)

            # Competitor/race combinations that are missing from the raw data.
            # These become derived DNC entries.
            missing_combinations = expected_combinations.difference(
                new_participant_combinations)

            # Add missing and report:
            df_races = self.add_missing_unexpected_participants_to_races(
                df_races, df_competitors, missing_combinations)

        return df_races, df_competitors

    def add_missing_unexpected_participants_to_races(
            self, df_races: pd.DataFrame, df_competitors: pd.DataFrame,
            missing_combinations) -> pd.DataFrame:
        """Create race entries from competitor data for competitors missing from this race!
        The resulting long form races DataFrame features all participants in all races.
        Reports the problems.
        :param missing_combinations: Multiindex combinations of RACE_NO, IDs where ID is missing
        from RACE_NO
        :returns: df_races with missing entries added.

        """
        df_races = df_races.copy()

        if missing_combinations.empty:
            return df_races

        # Get one metadata row per race.
        race_metadata = (df_races.drop_duplicates(Col.RACE_NO)[[
            Col.RACE_NO,
            Col.SHEET,
            Col.RACE_NAME,
            Col.START_DATE,
            Col.TIME_START_HMS,
        ]])

        # Convert missing (RACE_NO, ID) combinations to a DataFrame.
        df_missing = missing_combinations.to_frame(index=False)

        # Add race metadata.
        df_missing = df_missing.merge(
            race_metadata,
            on=Col.RACE_NO,
            how="left",
            validate="many_to_one",
        )
        # logger.debug('df_missing \t= \n%s', df_missing.to_string(max_rows=14, float_format=lambda x: f"{x:.3f}")) # yapf: disable

        # Add competitor information.
        df_missing = df_missing.merge(
            df_competitors[[Col.ID, Col.SAIL_NO]],
            on=Col.ID,
            how="left",
            validate="many_to_one",
        )

        # --------------------------------------------------------------
        # BEWARE: Don't accidentally add extra columns here!
        # Add the derived DNC fields.
        df_missing[Col.TIME_ELAPSED_HMS] = pd.Series(
            pd.NaT,
            index=df_missing.index,
            dtype="timedelta64[ns]",
        )
        df_missing[Col.SCORING_CODE] = Code.DID_NOT_COMPETE
        df_missing[Col.TIME_ELAPSED_RAW] = np.nan
        df_missing[Col.COMMENT] = (
            "Missing race entry for this unregistered participant added!")
        df_missing[Col.EXCEL_ROW_NO] = pd.NA
        # --------------------------------------------------------------

        # Append missing competitor entries:
        df_races = pd.concat(
            [df_races, df_missing],
            ignore_index=True,
        )
        # logger.debug('df_missing \t= \n%s', df_missing.to_string(max_rows=14, float_format=lambda x: f"{x:.3f}")) # yapf: disable
        # logger.debug('df_races   \t= \n%s', df_races.to_string(max_rows=14, float_format=lambda x: f"{x:.3f}")) # yapf: disable

        # ==============================================================
        # Report warning:
        df_missing_info = df_missing.assign(
            **{Col.ISSUE: "Unexpected participant in other races but missing in this race!"}
        )
        ERROR_COLS = [
            Col.SHEET, Col.RACE_NO, Col.RACE_NAME, Col.SAIL_NO,
            Col.SCORING_CODE, Col.ISSUE
        ]
        table_str, _ = issue_table(
            pd.DataFrame(
                df_missing_info[ERROR_COLS].sort_values(
                    by=[Col.SAIL_NO, Col.RACE_NO]))
        )
        logger.debug("Unexpected participants missing from some races.")
        warnings.warn(
            SheetWarning(
                f'Note: Entries for unexpected/unregistered participants in other races are missing from these races.\n'
                f'  They have been added as shown:\n{table_str}\n'
                f'  They will be awarded "{Code.DID_NOT_COMPETE}" for this race.\n'
                f'  Check the "{Col.SAIL_NO}s" entered in this race sheet are correct and match those of expected competitors.\n'
                f'  Have you missed someone?',
                workbook_name=None,  #self.workbook_name,
                sheet_name=None,  #self.sheet_name),
            ),
            stacklevel=2,
        )
        return df_races

    def _raw_to_analysis(
        self,
        df_races: pd.DataFrame,
        fleet: FleetType,
    ) -> pd.DataFrame:
        """
        Reduced view for handicapping, analysis and statistics.
        :param df_races: validated "raw". Long form default index (Pandas Default) x (Pandas Default)
        :param fleet: 
        :returns: df ready for analysis. Long form default index (Pandas Default) x (Pandas Default)
        """
        # These are copies across to the analysis pipeline frame:
        # Note: We want copies of relevant immutable data for later possible display.
        # Data for Analysis columns:
        if fleet is FleetType.HANDICAP:
            keep = [
                Col.ID,
                Col.RACE_NO,
                Col.RACE_NAME,
                Col.SAIL_NO,
                Col.REGISTERED,
                Col.TIME_ELAPSED_RAW,
                Col.TIME_YARDSTICK_SCRATCH,
                Col.TIME_YARDSTICK_HANDICAP_POST_REDRESS,
                Col.TIME_PLACING_HANDICAP,
                Col.SCORING_CODE,
                Col.SCORING_PENALTY_OR_REDRESS,
            ]
        else:
            keep = [
                Col.ID,
                Col.RACE_NO,
                Col.RACE_NAME,
                Col.SAIL_NO,
                Col.REGISTERED,
                Col.TIME_ELAPSED_RAW,
                Col.TIME_YARDSTICK_SCRATCH,
                Col.TIME_PLACING_SCRATCH,
                Col.SCORING_CODE,
                Col.SCORING_PENALTY_OR_REDRESS,
            ]
        return df_races[keep].copy()  # type: ignore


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
        df_races_handicapping = self._race_results.handicap.df_base

        _, n_her_required = self.handicap_settings.get_discards_allowed(
            race_count=self._race_results.n_races_gross)
        df_races_handicapping = handicap_model.assign_blend_factors(
            df_races_handicapping, n_her_required)
        df_races_analysis = (handicap_model.calc_handicap_data(
            self.competitor_data.df, df_races_handicapping))

        return df_races_analysis  # analysis ready

    @cached_property
    def race_results(self) -> RaceResults:
        """Compute race placings using cacheing.
        Results in df_for_scoring are ready for series scoring.
        """

        n_races_gross = self._race_results.n_races_gross
        n_scratch_discards = self.scratch_settings.get_discards_allowed(
            race_count=n_races_gross)
        n_total_handicap_discards, n_her_required = self.handicap_settings.get_discards_allowed(
            race_count=n_races_gross)


        # --------------------------------------------------------------
        # ==============================================================
        # Scratch calc from validated to scoring ready.
        # self.competitor_data = CompetitorData.from_dataframe(
        #     self.competitors.df_validated)

        self._race_results.scratch.set_for_analysis(  #
            self._raw_to_analysis(self._race_results.scratch.df_base,
                                  fleet=FleetType.SCRATCH),
            fleet=FleetType.SCRATCH)

        self._race_results.scratch.set_for_placing(
            self.competitor_data.races_for_placing_with_divisions(
                self._race_results.scratch.df_for_analysis,
                fleet=FleetType.SCRATCH))

        # Read the team size:
        if self.competitor_data.df_teams.empty:
            team_size = 0
            teams_max_points = np.nan
        else:
            team_size = self.team_settings.team_size
            # Max points is the fleet size in this team race:
            teams_max_points = float(team_size * self.team_settings.n_teams_per_race)

        # Scratch race scoring:
        self._race_results.scratch.set_for_scoring(
            RacePlacings.compute_race_placings_and_rank(
                self._race_results.scratch.df_for_placing,
                has_teams=(not self.competitor_data.df_teams.empty),
                team_size=team_size,
                teams_max_points=teams_max_points,
                fleet=FleetType.SCRATCH))

        logger.debug('self._race_results.scratch.df_base         \t= \n%s', self._race_results.scratch.df_base.to_string(max_rows=40, float_format=lambda x: f"{x:.3f}")) # yapf: disable
        logger.debug('self._race_results.scratch.df_for_analysis \t= \n%s', self._race_results.scratch.df_for_analysis.to_string(max_rows=14, float_format=lambda x: f"{x:.3f}")) # yapf: disable
        logger.debug('self._race_results.scratch.df_for_placing  \t= \n%s', self._race_results.scratch.df_for_placing.to_string(max_rows=14, float_format=lambda x: f"{x:.3f}")) # yapf: disable
        logger.debug('self._race_results.scratch.df_for_series_scoring \t= \n%s', self._race_results.scratch.df_for_series_scoring.to_string(max_rows=14, float_format=lambda x: f"{x:.3f}")) # yapf: disable
        logger.debug(f'self._race_results.scratch \t= \n{self._race_results.scratch}') # yapf: disable

        # ==============================================================
        #  Calculate handicap data:

        # Initialise to be a copy of scratch:
        self._race_results.handicap = RacesData(
            df_base=self._race_results.scratch.df_base.copy())

        # --------------------------------------------------------------
        # Add Col.TIME_YARDSTICK_HANDICAP (valid time with redress correction):
        self._race_results.handicap.df_base = RacePlacings.calc_time_yardstick_handicap_redress(
            self._race_results.scratch.df_for_series_scoring,
            self._race_results.handicap.df_base)

        # logger.debug('self._race_results.handicap.df_base \t= \n%s', self._race_results.handicap.df_base.to_string(max_rows=14, float_format=lambda x: f"{x:.3f}")) # yapf: disable
        # --------------------------------------------------------------
        self._race_results.handicap.set_for_analysis(
            self._calc_races_with_handicap(
                ProgressiveEMAHandicap(
                    self.competitor_data.df,
                    self.handicap_settings.df_validated[
                        Col.HANDICAP_BLENDING_BALANCE].iloc[0])),
            fleet=FleetType.HANDICAP)

        self._race_results.handicap.set_for_placing(
            self.competitor_data.races_for_placing_with_divisions(
                self._race_results.handicap.df_for_analysis,
                fleet=FleetType.HANDICAP))

        if self.run_context.is_calc_cross_check:
            ProgressiveEMAHandicap.validate_calculations(
                df_races=self._race_results.handicap.df_for_analysis,
                # df_analysis=self._race_results.handicap.df_for_analysis,
            )

        self._race_results.handicap.set_for_scoring(
            RacePlacings.compute_race_placings_and_rank(
                self._race_results.handicap.df_for_placing,
                has_teams=(not self.competitor_data.df_teams.empty),
                team_size=team_size,
                teams_max_points=teams_max_points,
                fleet=FleetType.HANDICAP))
        # ==============================================================
        # Make notes:
        self._race_results.scratch.notes.add(
            f"Number of races = {n_races_gross}."
            f"  Number of discards = {n_scratch_discards}.",
            note_type=NoteType.INFO_LEVEL1)
        self._race_results.handicap.notes.add(
            f"Number of races = {n_races_gross}."
            f"  Number of Handicap Establishment Races (HERs) required = {n_her_required}."
            f"  Total number of discards = {n_total_handicap_discards}.",
            note_type=NoteType.INFO_LEVEL1)
        # --------------------------------------------------------------
        # Team notes:
        # Notes common to all team scoring methods:
        if not self.competitor_data.df_teams.empty:
            team_number_note = (f"Number of team members = {self.team_settings.team_size}. "
            "Note: Undersized teams score maximum points (last place) per missing member.")
            n_team_scratch_discards = self.team_settings.get_scratch_discards_allowed(
                race_count=n_races_gross)
            self._race_results.scratch.team_notes.add(
                f"Number of races = {n_races_gross}."
                f"  Number of discards = {n_team_scratch_discards}.",
                note_type=NoteType.INFO_LEVEL1)
            self._race_results.scratch.team_notes.add(team_number_note, note_type=NoteType.INFO_LEVEL1)
            # Not needed?
            self._race_results.handicap.team_notes.add(
                f"Number of races = {n_races_gross}."
                f"  Number of discards = {n_team_scratch_discards}.",
                note_type=NoteType.INFO_LEVEL1)
            self._race_results.handicap.team_notes.add(team_number_note, note_type=NoteType.INFO_LEVEL1)

        logger.debug(f'self._race_results \t= \n{self._race_results}') # yapf: disable

        return self._race_results  # scoring ready

    @cached_property
    def division_series_results(self) -> SeriesDivisionResults:
        """Calculate series results using cacheing.
        :returns: Complete scoring results.
        """
        ss = SeriesDivisionScorer()
        ea = EventAnalysis()
        # Note: Reference to self.race_results triggers the placing calc.
        ss_scratch = ss.compute_series_scores(
            self,
            self.race_results.scratch.df_for_series_scoring,
            fleet=FleetType.SCRATCH)

        ss_handicap = ss.compute_series_scores(
            self,
            self.race_results.handicap.df_for_series_scoring,
            fleet=FleetType.HANDICAP)
        df_fleet_stats = ea.compute_series_statistics(
            self.race_results.handicap.df_for_analysis)
        df_competitor_stats_event = ea.compute_competitor_statistics_event(
            self.race_results.handicap.df_for_analysis)
        analysis_results = ea.calc_performance_data(
            self.race_results.handicap.df_for_analysis)

        logger.debug(f'DIVISION: ss_scratch \t= \n{ss_scratch}') # yapf: disable

        series_results = SeriesDivisionResults(
            ss_scratch,
            ss_handicap,
            analysis_results,
            df_event_stats_by_competitor=df_competitor_stats_event,
            df_fleet_stats_by_race=df_fleet_stats)
        return series_results

    @cached_property
    def team_series_results(self) -> SeriesTeamResults:
        """Calculate series results using cacheing.
        :returns: Complete scoring results.
        """
        # Test for no teams:
        if self.competitor_data.df_teams.empty:
            return None         # type: ignore
        sts = SeriesTeamScorer()

        n_races_gross = self._race_results.n_races_gross
        n_scratch_discards = self.scratch_settings.get_discards_allowed(
            race_count=n_races_gross)
        n_total_handicap_discards, _ = (
            self.handicap_settings.get_discards_allowed(
            race_count=n_races_gross))

        # logger.info('self._race_results.scratch.df_for_placing \t= \n%s', self._race_results.scratch.df_for_placing.to_string(max_rows=14, float_format=lambda x: f"{x:.3f}")) # yapf: disable
        # logger.warning('FIXME: Remove breakpoint()!')
        # breakpoint()  #### FIXME BREAKPOINT #### yapf: disable

        # --------------------------------------------------------------
        # End-of-series scoring for team members combined.
        logger.warning('FIXME: 2026-10-15 13:12 TEST!!!')
        df_scratch_eos = sts.compute_end_of_series_scores(
            self,
            self.division_series_results.scratch.final.df_series_scores,
            n_races_net=(n_races_gross - n_scratch_discards), # after discards
            max_points=self._race_results.fleet_size,
            team_size=self.team_settings.team_size,
            fleet=FleetType.SCRATCH,
        )
        df_handicap_eos = sts.compute_end_of_series_scores(
            self,
            self.division_series_results.handicap.final.df_series_scores,
            n_races_net=(n_races_gross - n_total_handicap_discards), # after discards
            max_points=self._race_results.fleet_size,
            team_size=self.team_settings.team_size,
            fleet=FleetType.HANDICAP,
        )
        # --------------------------------------------------------------

        # Note: Reference to self.race_results triggers the placing calc.
        ss_scratch = sts.compute_series_scores(
            self,
            self.race_results.scratch.df_for_team_series_scoring, # type: ignore 
            fleet=FleetType.SCRATCH)

        ss_handicap = sts.compute_series_scores(
            self,
            self.race_results.handicap.df_for_team_series_scoring, # type: ignore 
            fleet=FleetType.HANDICAP)



        # logger.debug(f'TEAM: ss_scratch \t= \n{ss_scratch}') # yapf: disable
        # logger.debug(f'TEAM: ss_handicap \t= \n{ss_handicap}') # yapf: disable

        series_results = SeriesTeamResults(ss_scratch, ss_handicap,
                                           df_scratch_eos, df_handicap_eos)
        return series_results
