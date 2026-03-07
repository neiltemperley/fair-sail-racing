import logging
import sys
from pathlib import Path

import pandas as pd

from .columns.canonical import Col
from .columns.semantic import canonical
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
from .placing.engine import HandicapPlacings, RacePlacings, ScratchPlacings
from .runcontext import RunContext
from .scoring.engine import HandicapScorer, ScratchScorer, SeriesScorer
from .scoring.result import ScoreResult
from .utils import FleetType, order_columns, race_cols_order

# ##############################################################
logger = logging.getLogger(__name__)
handler = logging.StreamHandler(sys.stdout)
formatter_str: str = '%(levelname)-8s:%(filename)-15s:%(lineno)4d: %(funcName)-12s: %(message)s'
formatter = logging.Formatter(formatter_str)
handler.setFormatter(formatter)
logger.addHandler(handler)
logger.setLevel(logging.INFO)  # DEBUG, INFO, WARNING, ERROR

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
        self.df_races_raw: pd.DataFrame  # raw race input data.
        # All series race data (handicaps and placings) without scoring:
        self.df_races: pd.DataFrame = None  # type: ignore multi-index [Col.RACE_NO, Col.ID] with handicap data.

        # Cache for df_races with extra placings and scoring columns:
        self._df_races_placings: pd.DataFrame | None = None  # race placings
        self._df_races_scored: pd.DataFrame | None = None  # With discard columns added.

        # self.group_specs = [
        #     GroupSpec(col=Col.CLUB, min_size=5, name="club"),
        #     # GroupSpec(col=Col.TEAM, min_size=3, name="team"),
        # ]
        # TEMP NOTES: Sat 21 Feb 2026 09:51:31 AEDT #############################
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
        self.all_groups_races: dict[FleetType, dict[GroupType,
                                                    pd.DataFrame]] = {}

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
        self.competitors = CompetitorsSheet.from_workbook(wb)
        # with pd.option_context("display.max_rows", 10, "display.max_columns", None, "display.width", 0, "display.max_colwidth", None, "display.precision", 3, "display.expand_frame_repr", False): # yapf: disable
        #     logger.debug(f'self.competitors.df \t= \n{self.competitors.df}')

        #self.discards = DiscardsSheet.from_workbook(wb)
        #self.handicapping = HandicappingSheet.from_workbook(wb)
        self.races_raw = RaceSheets.from_workbook(wb, self.competitors)
        #
        self.df_competitors = self.competitors.df
        # for Divisions and Teams
        self.df_group_memberships: pd.DataFrame = self.competitors.group_tracker.to_dataframe(self.df_competitors)
        self.df_races_raw = self._join_races()  # multi-index all races.
        # --------------------------------------------------------------
        return


    def _join_races(self) -> pd.DataFrame:
        # COMPETITOR_COLS = [Col.BOAT_NAME, Col.HELM, Col.CLUB]
        dfs_races = [
            race.df
            # .join(self.competitors.df[COMPETITOR_COLS], on=Col.ID)
            for race in self.races_raw.races
        ]
        # FIXME: Doesn't like if Col.START_TIME is empty: 2026-02-26 17:07
        # with pd.option_context("display.max_rows", 10, "display.max_columns", None, "display.width", 0, "display.max_colwidth", None, "display.precision", 3, "display.expand_frame_repr", False): # yapf: disable
        #     logger.debug(f'dfs_races \t= \n{dfs_races}')
        # logger.debug(f'dfs_races[0].types \t= \n{dfs_races[0].dtypes}') # or df.dtypes["A"]
        self.df_races = pd.concat(dfs_races).sort_index()
        return self.df_races

    def _placer(self, fleet: FleetType) -> RacePlacings:
        """Factory: always create the correct placer."""
        if fleet == FleetType.HANDICAP:
            return HandicapPlacings(series=self)
        else:
            return ScratchPlacings(series=self)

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
        """Raw race data with performance and handicap calcs added.
        Applies the correct handicap model.
        No scoring!
        Must CALL THIS AFTER CREATING A SERIES.
        :param handicap_model: 
        :returns: 

        """
        df = self.df_races_raw.copy()

        n_races = df.index.get_level_values(Col.RACE_NO).nunique()
        _, n_her_required = self.handicap_settings.get_discards_allowed(race_count=n_races)
        df = handicap_model.assign_blend_factors(df, n_her_required)
        handicap_model.calc_handicap_data(self.df_competitors, df)
        df, df_results = handicap_model.calc_performance_data(self.df_competitors, df)
        self.df_races = df
        return self.df_races

    @property
    def df_races_placings(self) -> pd.DataFrame:
        """Use _df_races_placings as a cache.
        It has basic df_races with placing columns added.
        :returns: self._df_races_placings.copy(

        """
        if self.df_races is None:
            raise ValueError(
                f'Missing self.df_races. Call calc_races_with_handicap() first.'
            )

        # with pd.option_context("display.min_rows", 10, "display.max_rows", 20, "display.max_columns", None, "display.width", 0, "display.max_colwidth", None, "display.precision", 3, "display.expand_frame_repr", False): # yapf: disable
        #     logger.debug(f'self.df_races \t= \n{self.df_races}')
        if self._df_races_placings is None:
            df_scratch_placings = self._placer(fleet=FleetType.SCRATCH).compute_race_placings()
            # logger.warning('FIXME: FIXME: FIXME:Fix this later!')
            # df_divisions_ranks_scratch, df_teams_scores_scratch  = (
            #     self._placer(fleet=FleetType.SCRATCH).compute_group_placings(df_scratch_placings))

            df_handicap_placings = self._placer(fleet=FleetType.HANDICAP).compute_race_placings()
            # logger.warning('FIXME: FIXME: FIXME:Fix this later!')
            # df_divisions_ranks_handicap, df_teams_scores_handicap  = (
            #     self._placer(fleet=FleetType.HANDICAP).compute_group_placings(df_handicap_placings))

            # with pd.option_context("display.max_rows", 10, "display.max_columns", None, "display.width", 0, "display.max_colwidth", None, "display.precision", 3, "display.expand_frame_repr", False): # yapf: disable
            #     logger.debug(f'df_handicap_placings \t= \n{df_handicap_placings}')

            # Save results for all groups:
            self.all_groups_races = {
                FleetType.SCRATCH: {
                    #GroupType.DIVISION: df_divisions_ranks_scratch,
                    #GroupType.TEAM: df_teams_scores_scratch,
                },
                FleetType.HANDICAP: {
                    #GroupType.DIVISION: df_divisions_ranks_handicap,
                    #GroupType.TEAM: df_teams_scores_handicap,
                },
            }
            # ==============================================================
            # Join all placings:
            self._df_races_placings = (self.df_races.join(
                df_scratch_placings).join(df_handicap_placings))

            self._df_races_placings = order_columns(self._df_races_placings,
                                                    race_cols_order)  # tidy

            # with pd.option_context("display.max_rows", 10, "display.max_columns", None, "display.width", 0, "display.max_colwidth", None, "display.precision", 3, "display.expand_frame_repr", False): # yapf: disable
            #     logger.debug(
            #         f'df_scratch_placings \t= \n{df_scratch_placings}')
            #     logger.debug(
            #         f'df_handicap_placings \t= \n{df_handicap_placings}')

        return self._df_races_placings.copy()

    def score_series(self) -> tuple[ScoreResult, ScoreResult, pd.DataFrame]:
        """Score a complete series: Scratch and Handicap
        Returns:
        scratch_scores: ScoreResult
        handicap_scores: ScoreResult
        df_races_scored: pd.DataFrame with discard annotations
        """
        # Calc race placings:
        df_races_placings = self.df_races_placings  # calcs race placings (property call)
        rp = RacePlacings(self)
        # df_group_races_scored = rp.compute_group_placings(df_races_scored)

        # Score series:
        series_scores_scratch = self._scorer(
            fleet=FleetType.SCRATCH).compute_series_scores(
                self.df_races_placings)
        series_scores_handicap = self._scorer(
            fleet=FleetType.HANDICAP).compute_series_scores(
                self.df_races_placings)

        logger.debug('FIXME: Group code not yet activated!')
        # zzseries_scores_scratch, df_series = self._scorer(
        #     fleet=FleetType.SCRATCH).compute_group_series_scores(
        #         self.all_groups_races[FleetType.SCRATCH][GroupType.TEAM]
        #         )

        # Add series scoring info to df_races:
        df_races_scored = (df_races_placings.join(
            series_scores_scratch.df_discards).join(series_scores_handicap.df_discards))
        # with pd.option_context("display.max_rows", 10, "display.max_columns", None, "display.width", 0, "display.max_colwidth", None, "display.precision", 3, "display.expand_frame_repr", False): # yapf: disable
        #     logger.debug(f'scratch_scores  \t= \n{series_scores_scratch}')
        #logger.debug(f'handicap_scores \t= \n{series_scores_handicap}')
        #logger.debug(f'df_races_scored \t= \n{df_races_scored}')
        # logger.warning('FIXME: Remove PDB!')
        # import pdb; pdb.set_trace()  #### FIXME PDB #### yapf: disable

        # logger.debug(f'df_races_scored.types \t= \n{df_races_scored.dtypes}') # or df.dtypes["A"]
        # Note: at this point all types of df_races_scored are correct.
        return (series_scores_scratch, series_scores_handicap, df_races_scored)

    def assign_positions(self) -> None:
        self._assign_positions(FleetType.SCRATCH)
        self._assign_positions(FleetType.HANDICAP)
        return

    def _assign_positions(self, fleet: FleetType) -> None:
        """
        Assign positions and low-point scores for each race based on elapsed or corrected times.

        Operates in-place on ``self.df_races``, which must have a MultiIndex with levels (Col.RACE_NO, Col.ID).

        Positions and points are stored in new columns named f"{result_prefix}Position" and f"{result_prefix}Points".
        If discard_count > 0, an additional column f"{result_prefix}Discard" is created.

        Ties are given equal positions and average points (e.g. two tied for 2nd each receive 2.5 points).
        Non-finishers (e.g. DNS, DNF, DSQ) receive points equal to number_of_finishers + 1.

        

        :param time_col: Name of the column containing race times (e.g. "Elapsed" or "Corrected Elapsed").
        :param result_prefix: Prefix for output column names (e.g. "Scratch" or "Handicap").
        :param discard_count: Number of worst results to discard per competitor.  Default is 0 (no discards).

        :return: None.  Updates self.df_races in place with calculated positions, points, and optional discard flags.
        """
        # Placing are based on this column:
        time_col = canonical(
            Col.CORRECTED_ELAPSED,
            FleetType.HANDICAP) if fleet is FleetType.HANDICAP else canonical(
                Col.ELAPSED, FleetType.SCRATCH)
        # result_prefix = "Handicap " if is_handicap else ""

        df = self.df_races.copy()
        if not isinstance(df.index,
                          pd.MultiIndex) or Col.RACE_NO not in df.index.names:
            raise ValueError(
                f"df_races must have MultiIndex with '{Col.RACE_NO}' as one level")

        placing_col = canonical(Col.RACE_PLACE, fleet)  # f"{result_prefix}Placing"
        pts_col = canonical(Col.RACE_POINTS, fleet)  # = f"{result_prefix}Points"

        df[placing_col] = df["Status"]  # None  # pd.NA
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
            her_mask = df_race[canonical(Col.NOMINAL_HER)]  #
            valid_mask = df_race[Col.VALID]

            if fleet is FleetType.HANDICAP:
                df_places = df_race.loc[(valid_mask & ~her_mask)].sort_values(time_col).copy() # yapf: disable
                df_non_places = df_race.loc[~(valid_mask & ~her_mask)].copy()
            else:
                df_places = df_race.loc[valid_mask].sort_values(time_col).copy() # yapf: disable
                df_non_places = df_race.loc[~valid_mask].copy()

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
                df_non_places[placing_col] = canonical(Col.NOMINAL_HER)
                df_non_places[pts_col] = her_points  # N competitors
            # Override with invalid races:
            invalid_mask = ~df_non_places[Col.VALID]
            df_non_places.loc[invalid_mask, placing_col] = df_non_places.loc[invalid_mask, "Status"] # yapf: disable
            df_non_places.loc[invalid_mask, pts_col] = invalid_pts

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

    def slice_races(self, n_races: int) -> pd.DataFrame:
        """
        Use this for progressive scoring.
        :param n_races: count in slice.
        :returns: 1...n of df_races
        """
        n_available = len(self.df_races)
        if n_races > n_available:
            logger.warning(
                f"n_races {n_races} is larger than available races {n_available}"
            )
            n_races = n_available
        return self.df_races.head(n_races)

    # @classmethod
    # def write_input_template(cls,
    #                          filename="FairSailRacing-Template.xlsx",
    #                          num_races=3) -> bool:
    #     """
    #     Write an template with multiple sheets:
    #     - 'Competitors'
    #     - 'Race 1', 'Race 2', ..., 'Race N'
    #     """
    #     return write_input_template(filename=filename, num_races=num_races)

    # def to_spreadsheet(
    #     self,
    #     filename: str,
    #     index=False,
    # ):
    #     """Write complete results DataFrames to .xlsx or .ods automatically based on file extension.
    #     This is useful for debugging purposes.

    #     :param filename: output file path
    #     :param index:
    #     :returns:

    #     """
    #     logger.warning('FIXME: Deprecate this later!')
    #     scratch_scores, handicap_scores, df_races_annotated = self.score_series()

    #     # scratch_scorer = self.scorer(fleet=FleetType.SCRATCH)
    #     # handicap_scorer = self.scorer(fleet=FleetType.HANDICAP)
    #     # scratch_full_result = scratch_scorer.compute_series_scores(self.df_races)
    #     # handicap_full_result = handicap_scorer.compute_series_scores(self.df_races)
    #     # df_scratch_races = scratch_full_result.df_races_annotated #  scratch_scorer.races_with_drops_marked(self.df_races)
    #     # df_handicap_races = handicap_full_result.df_races_annotated

    #     ext = os.path.splitext(filename)[1].lower()
    #     if ext == ".xlsx":
    #         engine = "openpyxl"
    #     elif ext == ".ods":
    #         engine = "odf"
    #     else:
    #         raise ValueError(
    #             f"Unsupported spreadsheet extension: {ext}. Use .xlsx or .ods")

    #     # Write the DataFrame
    #     with pd.ExcelWriter(filename, engine=engine) as writer:
    #         df_races_annotated.reset_index().to_excel(writer,
    #                                               sheet_name="Races",
    #                                               index=index)
    #         # df_handicap_races.reset_index().to_excel(writer,
    #         #                                         sheet_name="Handicap Races",
    #         #                                         index=index)
    #         scratch_scores.df_scores.reset_index().to_excel(
    #             writer, sheet_name="Scratch Scores", index=index)
    #         handicap_scores.df_scores.reset_index().to_excel(
    #             writer, sheet_name="Handicap Scores", index=index)
    #     logger.info(f"✅ DataFrame written to {filename} using engine '{engine}'")
