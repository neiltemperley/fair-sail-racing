import logging
import sys
from dataclasses import dataclass
from pathlib import Path

import pandas as pd
from functools import cached_property

from .columns.canonical import Col
from .columns.semantic import SemanticCol, canonical
from .ema_handicap import HandicapModel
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
from .group_spec import GroupType
from .placing.engine import RacePlacings
from .runcontext import RunContext
from .scoring.engine import SeriesScorer
from .scoring.scoring_results import ProgressiveScoreStep, ScoreResults, SeriesResults
from .placing.placing_results import PlacingResults

from .utils import FleetType, order_columns, race_cols_order
from .competitors.competitor_data import CompetitorData
from .ema_handicap import ProgressiveEMAHandicap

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
        self.df_races: pd.DataFrame = None  # type: ignore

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
        self.races = RaceSheets.from_workbook(wb, self.competitors)
        #
        self.df_competitors = self.competitors.df_validated
        # for Divisions and Teams
        self.df_group_memberships: pd.DataFrame = self.competitors.group_tracker.to_dataframe(self.df_competitors)

        # Multi-index DataFrame of validated races (no division-related data):
        self.df_races = self._join_races()  # multi-index all races.

        self.calc_races_with_handicap(
            ProgressiveEMAHandicap(
                self.df_competitors,
                self.handicap_settings.df_validated[Col.HANDICAP_BLENDING_BALANCE].iloc[0]))


        # df_races core data only for placings.
        # Widened with division/team membership counts etc.
        # This is ready for placing [triggered by @property calls].
        self.df_races_placing_core = competitor_data.races_placing_with_divisions(self.df_races)
        self.df_table_performance: pd.DataFrame = pd.DataFrame() # Series performance results.

        # self.df_table_series: see property
        # --------------------------------------------------------------
        return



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
            for race in self.races.races
        ]
        self.df_races = pd.concat(dfs_races).sort_index()
        return self.df_races

    # def _placer(self, fleet: FleetType) -> RacePlacings:
    #     """Factory: always create the correct placer."""
    #     if fleet == FleetType.HANDICAP:
    #         return HandicapPlacings(series=self)
    #     else:
    #         return ScratchPlacings(series=self)

    def _scorer(self, fleet: FleetType) -> SeriesScorer:
        """Factory: always create the correct scorer."""
        if fleet == FleetType.HANDICAP:
            return HandicapScorer(series=self)
        else:
            return ScratchScorer(series=self)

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
        self.df_races = df_races
        self.df_table_performance = df_table_performance
        # with pd.option_context("display.max_rows", 10, "display.max_columns", None, "display.width", 0, "display.max_colwidth", None, "display.precision", 3, "display.expand_frame_repr", False): # yapf: disable
        #     logger.debug(f'df_table_performance \t= \n{df_table_performance}')
        return df_races

    def _get_races_with_handicap_cached(
        self,
        handicap_model: HandicapModel,
    ):

        """Calc or get the cached handicap results.

        :param handicap_model: 
        :returns: 

        """
        if not hasattr(self, "_races_cache"):
            self._races_cache = {}
        key = type(handicap_model)
        if key not in self._races_cache:
            logger.debug(f'Calculating handicaps and creating cache!')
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
        df_races = self.df_races.copy()
        n_races = df_races.index.get_level_values(Col.RACE_NO).nunique()
        _, n_her_required = self.handicap_settings.get_discards_allowed(race_count=n_races)
        df_races = handicap_model.assign_blend_factors(df_races, n_her_required)

        _, _, df_performance = handicap_model.calc_handicap_data(self.df_competitors, df_races)
        df_races, df_performance2 = handicap_model.calc_performance_data(self.df_competitors, df_races)
        df_performance[Col.RISK_APPETITE] = df_performance2[Col.RISK_APPETITE]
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
    def races_scoring(self) -> PlacingResults:
        """
        Ready for scoring.
        Uses _df__races_scoring as a cache.
        Placing summary data.
        It has placing columns match all races but not series scoring.
        :returns: Single index race placings DataFrame

        """
        # Validated with division counts ready for placing calcs:
        df_races_placing_core = self.df_races_placing_core.copy()
        if df_races_placing_core is None:
            raise ValueError(
                f'Missing df_races. Call calc_races_with_handicap() first.'
            )

        # ==============================================================

        # with pd.option_context("display.min_rows", 10, "display.max_rows", 20, "display.max_columns", None, "display.width", 0, "display.max_colwidth", None, "display.precision", 3, "display.expand_frame_repr", False): # yapf: disable
        #     logger.debug(f'df_races \t= \n{df_races}')

        logger.warning('FIXME: Remove True to turn on caching.')
        if True or self._df_races_placings is None:
            df_scratch_placed = RacePlacings.compute_race_placings_and_rank(
                df_races_placing_core, fleet=FleetType.SCRATCH)
            df_handicap_placed = RacePlacings.compute_race_placings_and_rank(
                df_races_placing_core, fleet=FleetType.HANDICAP)
            # ==============================================================
            # with pd.option_context("display.max_rows", None, "display.max_columns", None, "display.width", 0, "display.max_colwidth", None, "display.precision", 3, "display.expand_frame_repr", False): # yapf: disable
            #     logger.debug(f'df_scratch_placed \t= \n{df_scratch_placed}')
            #     logger.debug(f'df_handicap_placed \t= \n{df_handicap_placed}')
        return PlacingResults(df_scratch_placed, df_handicap_placed)

    @property
    def df_races_scoring_OLD(self) -> pd.DataFrame:
        """
        Ready for scoring.
        Uses _df__races_scoring as a cache.
        Placing summary data.
        It has placing columns match all races but not series scoring.
        :returns: Single index race placings DataFrame

        """
        # Validated with division counts ready for placing calcs:
        df_races_placing = self.df_races_placing_core.copy()
        if df_races_placing is None:
            raise ValueError(
                f'Missing df_races. Call calc_races_with_handicap() first.'
            )

        # ==============================================================

        # with pd.option_context("display.min_rows", 10, "display.max_rows", 20, "display.max_columns", None, "display.width", 0, "display.max_colwidth", None, "display.precision", 3, "display.expand_frame_repr", False): # yapf: disable
        #     logger.debug(f'df_races \t= \n{df_races}')

        logger.warning('FIXME: Remove True to turn on caching.')
        if True or self._df_races_placings is None:
            df_scratch_placed = RacePlacings.compute_race_placings_and_rank(
                df_races_placing, fleet=FleetType.SCRATCH)
            df_handicap_placed = RacePlacings.compute_race_placings_and_rank(
                df_races_placing, fleet=FleetType.HANDICAP)
            with pd.option_context("display.max_rows", 10, "display.max_columns", None, "display.width", 0, "display.max_colwidth", None, "display.precision", 3, "display.expand_frame_repr", False): # yapf: disable
                logger.debug(f'df_res_div \t= \n{df_races_placed}')
            # ==============================================================
            self._df_races_scoring = order_columns(df_races_placed,
                                              race_cols_order)  # tidy
        logger.warning('FIXME: Remove PDB!')
        import pdb; pdb.set_trace()  #### FIXME PDB #### yapf: disable

        return self._df_races_scoring.copy()


    # @property
    # def df_placings_OLD_GROUPS(self) -> pd.DataFrame:
    #     """Use _df_placings as a cache.
    #     It has placing columns match all races but not series scoring.
    #     :returns: (Col.RACE_NO, Col.ID) × (Division Group, Field) DataFrame

    #     """
    #     # Validated with division counts ready for placing calcs:
    #     df_races = self.df_races_divs.copy()
    #     if df_races is None:
    #         raise ValueError(
    #             f'Missing df_races. Call calc_races_with_handicap() first.'
    #         )
    #     # ==============================================================
    #     logger.warning('FIXME: Tidy Div recognition.')
    #     # Map divisions across to races:
    #     division_cols = [c for c in self.df_competitors.columns if c.startswith("Division:")]
    #     df_group = df_races.join(
    #         self.df_competitors[division_cols],
    #         on=Col.ID,
    #         how="left",
    #         validate="many_to_one",
    #     )
    #     # with pd.option_context("display.max_rows", 10, "display.max_columns", None, "display.width", 0, "display.max_colwidth", None, "display.precision", 3, "display.expand_frame_repr", False): # yapf: disable
    #     #     logger.debug(f'self.df_competitors \t= \n{self.df_competitors}')
    #     #     logger.debug(f'division_cols \t= \n{division_cols}')
    #     #     logger.debug(f'df_races \t= \n{df_races}')
    #     # FIXME: This might be useful by division to test someone is a member everywhere:
    #     #mask_no_div = df_competitors[div_cols].isna().all(axis=1)
    #     missing = pd.Series(df_group[division_cols].isna().all(axis=1))
    #     if missing.any():
    #         logger.error("Some boats in df_races are missing division data")
    #         #raise ValueError("Some boats in df_races are missing division data")
    #     # with pd.option_context("display.max_rows", 10, "display.max_columns", None, "display.width", 0, "display.max_colwidth", None, "display.precision", 3, "display.expand_frame_repr", False): # yapf: disable
    #     #     logger.debug(f'df_races \t= \n{df_races}')
    #     logger.warning('FIXME: Remove PDB!')
    #     import pdb; pdb.set_trace()  #### FIXME PDB #### yapf: disable

    #     # ==============================================================

    #     # with pd.option_context("display.min_rows", 10, "display.max_rows", 20, "display.max_columns", None, "display.width", 0, "display.max_colwidth", None, "display.precision", 3, "display.expand_frame_repr", False): # yapf: disable
    #     #     logger.debug(f'df_races \t= \n{df_races}')


    #     if self._df_races_placings is None:
    #         groups = {
    #             'Fleet': df_group,
    #             **{div: g for div, g in df_group.groupby("Division: Age")}
    #         }
    #         dfs = []
    #         for name, df_group in groups.items():
    #             df_group, df_result = self._placer(fleet=FleetType.SCRATCH).compute_race_placings_and_rank_WIDE_GROUP(df_group)
    #             df_result.columns = pd.MultiIndex.from_product([[name], df_result.columns])
    #             dfs.append(df_result)
    #             df_group, df_result = self._placer(fleet=FleetType.HANDICAP).compute_race_placings_and_rank_WIDE_GROUP(df_group)
    #             df_result.columns = pd.MultiIndex.from_product([[name], df_result.columns])
    #             dfs.append(df_result)
    #             # if name == "Fleet":
    #             #     df_races = df_group
    #         df_races.columns = pd.MultiIndex.from_product([["Race"], df_races.columns])
    #         self._df_races_placings = pd.concat(dfs, axis=1)

    #         # # Save results for all groups:
    #         # self.all_groups_races = {
    #         #     FleetType.SCRATCH: {
    #         #         #GroupType.DIVISION: df_divisions_ranks_scratch,
    #         #         #GroupType.TEAM: df_teams_scores_scratch,
    #         #     },
    #         #     FleetType.HANDICAP: {
    #         #         #GroupType.DIVISION: df_divisions_ranks_handicap,
    #         #         #GroupType.TEAM: df_teams_scores_handicap,
    #         #     },
    #         # }
    #         # ==============================================================
    #         self._df_races_placings = order_columns(self._df_races_placings,
    #                                                 race_cols_order)  # tidy


    #     with pd.option_context("display.max_rows", None, "display.max_columns", None, "display.width", 0, "display.max_colwidth", None, "display.precision", 3, "display.expand_frame_repr", False): # yapf: disable
    #         logger.debug(f'self._df_races_placings \t= \n{self._df_races_placings}')
    #         logger.debug(f'self._df_races_placings.dtypes \t= \n{self._df_races_placings.dtypes}') # or df.dtypes["A"]
    #     logger.warning('FIXME: Remove PDB!')
    #     import pdb; pdb.set_trace()  #### FIXME PDB #### yapf: disable
    #     return self._df_races_placings.copy()


    @property
    def df_races_scored(self):
        """This triggers series calc or uses the cache
        To force recalc preceed with self.clear_cache()
        This is the final scored races DataFrame to use for display etc.
        """
        return self._score_series_results.xxxxx


    @cached_property
    def _score_series_results(self) -> SeriesResults:
        """Calculate and cache results.
        Called by @property values based on elements of SeriesResults()
        :returns: Complete scoring results.
        """
        # Note: Use of self.races_scoring triggers calc of placings:
        sr_scratch = SeriesScorer.compute_series_scores(self, self.races_scoring.df_scratch, fleet=FleetType.SCRATCH)
        sr_handicap = SeriesScorer.compute_series_scores(self, self.races_scoring.df_handicap, fleet=FleetType.HANDICAP)

        # logger.debug("Calculating score series")
        # (series_scores_scratch, series_scores_handicap, df_races_scored, df_table_series) = (
        #     self._score_series())
        # return ScoreSeriesResults_DEPRECATED(
        #     series_scores_scratch=series_scores_scratch,
        #     series_scores_handicap=series_scores_handicap,
        #     df_races_scored=df_races_scored,
        #     df_table_series=df_table_series
        # )
        srs = SeriesResults(sr_scratch, sr_handicap, pd.DataFrame(), pd.DataFrame())
        return srs

    @property
    def series_scores_scratch(self) -> ScoreResults:
        """This triggers series calc or uses the cache
        To force recalc preceed with self.clear_cache()
        """
        return self._score_series_results.scratch

    @property
    def series_scores_handicap(self):
        """This triggers series calc or uses the cache
        To force recalc preceed with self.clear_cache()
        """
        return self._score_series_results.handicap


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


    def _score_series(self) -> tuple[ScoreResults, ScoreResults, pd.DataFrame, pd.DataFrame]:
        """Score a complete series: Scratch and Handicap
        TODO: Check caching for this.
        Returns:
        scratch_scores: ScoreResult
        handicap_scores: ScoreResult
        df_races_scored: pd.DataFrame final scored races DataFrame (includes discard info)
        df_series_summary: Summary data from ScoreResults
        """
        # --------------------------------------------------------------
        # Calcs race placings (via property call)
        races_scoring: PlacingResults = self.races_scoring
        # --------------------------------------------------------------
        # Score series:
        series_scores_scratch = self._scorer(
            fleet=FleetType.SCRATCH).compute_series_scores(
                races_scoring.df_scratch, fleet=FleetType.SCRATCH, is_progressive_scores=False)
        series_scores_handicap = self._scorer(
            fleet=FleetType.HANDICAP).compute_series_scores(
                races_scoring.df_handicap, fleet=FleetType.HANDICAP, is_progressive_scores=False)


        logger.warning('FIXME: Remove PDB!')
        import pdb; pdb.set_trace()  #### FIXME PDB #### yapf: disable


        logger.debug('FIXME: Group code not yet activated!')
        # zzseries_scores_scratch, df_series = self._scorer(
        #     fleet=FleetType.SCRATCH).compute_group_series_scores(
        #         self.all_groups_races[FleetType.SCRATCH][GroupType.TEAM]
        #         )

        # df = series_scores_scratch.df_scores.join(series_scores_handicap.df_scores, rsuffix=" Hcp")
        # with pd.option_context("display.max_rows", None, "display.max_columns", None, "display.width", 0, "display.max_colwidth", None, "display.precision", 3, "display.expand_frame_repr", False): # yapf: disable
        #     logger.debug(f'df \t= \n{df}')
        # logger.warning('FIXME: Remove PDB!')
        # import pdb; pdb.set_trace()  #### FIXME PDB #### yapf: disable
        # --------------------------------------------------------------
        # with pd.option_context("display.max_rows", None, "display.max_columns", None, "display.width", 0, "display.max_colwidth", None, "display.precision", 3, "display.expand_frame_repr", False): # yapf: disable
        #     logger.debug(f'series_scores_scratch.df_scores \t= \n{series_scores_scratch.df_scores}')
        #     logger.debug(f'series_scores_handicap.df_scores \t= \n{series_scores_handicap.df_scores}')
        # --------------------------------------------------------------
        all_cols = [canonical(SemanticCol.POINTS_SERIES_NET, fleet=FleetType.SCRATCH),
                    canonical(SemanticCol.RANK_SERIES, fleet=FleetType.SCRATCH),
                    canonical(SemanticCol.POINTS_SERIES_NET, fleet=FleetType.HANDICAP),
                    canonical(SemanticCol.RANK_SERIES, fleet=FleetType.HANDICAP),
                    ]

        found_cols = [c for c in all_cols if c in series_scores_scratch.df_scores.columns]
        df_s = pd.DataFrame(series_scores_scratch.df_scores[found_cols])
        found_cols = [c for c in all_cols if c in series_scores_handicap.df_scores.columns]
        df_h = pd.DataFrame(series_scores_handicap.df_scores[found_cols])
        df_series_summary = df_s.join(df_h)
        # --------------------------------------------------------------
        # Append scores to self.df_series and calc rank based on POST_SERIES_HANDICAP:
        df_table_series = df_series_summary
        df_table_series[Col.RISK_APPETITE] = self.df_table_performance[Col.RISK_APPETITE]
        df_table_series[Col.HANDICAP_POST_SERIES] = self.df_table_performance[Col.HANDICAP_POST_SERIES]

        df_table_series[Col.RANK_POST_SERIES_HANDICAP] = (
            self.df_table_performance[Col.HANDICAP_POST_SERIES].rank(method="min", ascending=False).astype("Int64"))

        # Tidy for viewing:
        df_table_series = df_table_series.sort_values(by=[Col.RANK_POST_SERIES_HANDICAP],
                         ascending=[True])

        # with pd.option_context("display.max_rows", None, "display.max_columns", None, "display.width", 0, "display.max_colwidth", None, "display.precision", 3, "display.expand_frame_repr", False): # yapf: disable
        #     logger.debug(f'df_table_series \t= \n{df_table_series}')
        # --------------------------------------------------------------

        # Add series discard info to df_races:
        df_races_scored = (races_scoring.join(
            series_scores_scratch.df_discards).join(series_scores_handicap.df_discards))

        # with pd.option_context("display.max_rows", 10, "display.max_columns", None, "display.width", 0, "display.max_colwidth", None, "display.precision", 3, "display.expand_frame_repr", False): # yapf: disable
        #     logger.debug(f'scratch_scores  \t= \n{series_scores_scratch}')
        #logger.debug(f'handicap_scores \t= \n{series_scores_handicap}')
        #logger.debug(f'df_races_scored \t= \n{df_races_scored}')
        # logger.warning('FIXME: Remove PDB!')
        # import pdb; pdb.set_trace()  #### FIXME PDB #### yapf: disable

        # logger.debug(f'df_races_scored.types \t= \n{df_races_scored.dtypes}') # or df.dtypes["A"]
        # Note: at this point all types of df_races_scored are correct.
        return (series_scores_scratch, series_scores_handicap, df_races_scored, df_table_series)

    def assign_positions(self) -> None:
        self._assign_positions(FleetType.SCRATCH)
        self._assign_positions(FleetType.HANDICAP)
        return

    def _assign_positions(self, fleet: FleetType) -> None:
        """
        Assign positions and low-point scores for each race based on elapsed or corrected times.

        Operates in-place on ``self.df_races``, which must have a MultiIndex with levels (Col.RACE_NO, Col.ID).

        Ties are given equal positions and average points (e.g. two tied for 2nd each receive 2.5 points).
        Non-finishers (e.g. DNS, DNF, DSQ) receive points equal to number_of_finishers + 1.


        :return: None.  Updates self.df_races in place with calculated positions, points, and optional discard flags.
        """
        # Placing are based on this column:
        time_col = canonical(
            Col.TIME_HANDICAP,
            FleetType.HANDICAP) if fleet is FleetType.HANDICAP else canonical(
                Col.TIME_YARDSTICK, FleetType.SCRATCH)
        # result_prefix = "Handicap " if is_handicap else ""

        df = self.df_races.copy()
        if not isinstance(df.index,
                          pd.MultiIndex) or Col.RACE_NO not in df.index.names:
            raise ValueError(
                f"df_races must have MultiIndex with '{Col.RACE_NO}' as one level")

        placing_col = canonical(Col.PLACE_RACE_SCRATCH, fleet)  # f"{result_prefix}Placing"
        pts_col = canonical(Col.POINTS_RACE_SCRATCH, fleet)  # = f"{result_prefix}Points"

        df[placing_col] = df[Col.STATUS]  # None  # pd.NA # FIXME. Is Status needed? 2026-03-11 08:48
        df[pts_col] = len(self.df_competitors) + 1  # np.nan

        def non_empty(df) -> pd.Series:
            """Only non-empty columns."""
            return df.loc[:, df.notna().any()]

        # --- Assign positions within each race ---
        for race_no, df_race in df.groupby(level=Col.RACE_NO, sort=False):
            df_race = df_race.copy()

            her_points = len(self.df_competitors)
            invalid_pts = len(self.df_competitors) + 1

            # Subset of racers to score:
            mask_her = df_race[Col.NOMINAL_HER]  #
            mask_valid = df_race[Col.VALID]

            if fleet is FleetType.HANDICAP:
                df_places = df_race.loc[(mask_valid & ~mask_her)].sort_values(time_col).copy() # yapf: disable
                df_non_places = df_race.loc[~(mask_valid & ~mask_her)].copy()
            else:
                df_places = df_race.loc[mask_valid].sort_values(time_col).copy() # yapf: disable
                df_non_places = df_race.loc[~mask_valid].copy()

            # Assign positions with ties handled (average position)
            if not df_places.empty:
                # logger.debug(f'df_places \t= \n{df_places}')
                df_places[placing_col] = (
                    df_places[time_col].rank(method="min")
                )  # position numbers (ties share same rank)
                # Points with tie averaging (low-point)
                df_places[pts_col] = (df_places[time_col].rank(
                    method="average"))

            if fleet is FleetType.HANDICAP:
                # Initialise with HER values:
                df_non_places[placing_col] = Col.NOMINAL_HER
                df_non_places[pts_col] = her_points  # N competitors
            # Override with invalid races:
            mask_invalid_non_places = ~df_non_places[Col.VALID]
            df_non_places.loc[mask_invalid_non_places, placing_col] = df_non_places.loc[mask_invalid_non_places, Col.STATUS] # yapf: disable
            df_non_places.loc[mask_invalid_non_places, pts_col] = invalid_pts

            # Reconstruct race results:
            upd = pd.concat([non_empty(df_places), non_empty(df_non_places)])

            # with pd.option_context("display.max_rows", None, "display.max_columns", None, "display.width", 0, "display.max_colwidth", None, "display.precision", 3, "display.expand_frame_repr", False): # yapf: disable
            #      logger.debug(f'upd \t= \n{upd}')
            #      logger.debug(f'upd.types \t= \n{upd.dtypes}')
            #      logger.debug(f'non_empty(df_places) \t= \n{non_empty(df_places)}') # yapf: disable
            #      logger.debug(f'non_empty(df_places).types \t= \n{non_empty(df_places).dtypes}') # yapf: disable
            #      logger.debug(f'non_empty(df_non_places) \t= \n{non_empty(df_non_places)}')      # yapf: disable
            #      logger.debug(f'non_empty(df_non_places) \t= \n{non_empty(df_non_places).dtypes}') # yapf: disable

            # for col in upd.columns.intersection(df.columns):
            #     if upd[col].dtype != df[col].dtype:
            #         logger.debug(f'col \t= \n{col}')
            #         print(col, df[col].dtype, "←", upd[col].dtype)

            # --------------------------------------------------------------
            # df.update(upd) # ..AVOID.  THIS HAS PROBLEMS.  Use this:...
            # Update one race in df copy of df_races:
            df.loc[upd.index, df.columns] = upd[df.columns]

            # with pd.option_context("display.max_rows", None, "display.max_columns", None, "display.width", 0, "display.max_colwidth", None, "display.precision", 3, "display.expand_frame_repr", False): # yapf: disable
            #     logger.debug(f'fleet \t= {fleet}')
            #     logger.debug(f'df \t= \n{df}')
            #     logger.debug(f'df.columns \t= \n{df.columns}')
            #     logger.debug(f'upd.index \t= \n{upd.index}') # (Col.RACE_NO, Sail No)

        # --------------------------------------------------------------
        # Update in place:
        self.df_races[[placing_col, pts_col]] = df[[placing_col, pts_col]] # copy across
        self.df_races = order_columns(self.df_races, race_cols_order) # tidy
        self.df_races = self.df_races.astype({
            placing_col: object, # strictly speaking its a string or integer
            pts_col: float,
        })

        # --------------------------------------------------------------
        # with pd.option_context("display.max_rows", None, "display.max_columns", None, "display.width", 0, "display.max_colwidth", None, "display.precision", 3, "display.expand_frame_repr", False): # yapf: disable
        #     logger.debug(f'fleet = {fleet}; self.df_races \t= \n{self.df_races}')
        #     logger.debug(f'df_races.types \t= {self.df_races.dtypes}')
        return

    # def slice_races(self, n_races: int) -> pd.DataFrame:
    #     """
    #     Use this for progressive scoring.
    #     :param n_races: count in slice.
    #     :returns: 1...n of df_races
    #     """
    #     n_available = len(self.df_races)
    #     if n_races > n_available:
    #         logger.warning(
    #             f"n_races {n_races} is larger than available races {n_available}"
    #         )
    #         n_races = n_available
    #     return self.df_races.head(n_races)
