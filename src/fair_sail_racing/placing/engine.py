from __future__ import annotations

import logging
import sys
from dataclasses import dataclass, field
from typing import TYPE_CHECKING

import pandas as pd

from ..placing.code_specs import scoring_codes_selection
from ..columns.canonical import Col
from ..columns.semantic import SemanticCol, canonical
from ..utils import FleetType, order_columns, race_cols_order

from ..group import GroupType

if TYPE_CHECKING:
    from ..series import Series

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
class RacePlacings:
    series: "Series"
    fleet: FleetType = field(init=False)  # SCRATCH OR FleetType.HANDICAP
    df_placings: pd.DataFrame = field(init=False)

    def compute_group_placings(
        self,
        df_placings: pd.DataFrame,
        team_missing_member_points=10,
        team_best_n=3,
    ):
        """Calcs scores according to a given groups given in df_competitors.
            Boats must be registered.

        :param df_placings: multi-index [Col.RACE_NO, Col.ID]
        :param max_points: points for make-up members if numbers < min_group_number
        :param n_group_scored: number of group competitors counted.
        :returns: 
        
        """
        TEAM_POINTS = canonical(SemanticCol.TEAM_POINTS, fleet=self.fleet)
        pts_adjusted_col = canonical(SemanticCol.POINTS_RACE_ADJUSTED,
                                     self.fleet)

        # with pd.option_context("display.max_rows", 10, "display.max_columns", None, "display.width", 0, "display.max_colwidth", None, "display.precision", 3, "display.expand_frame_repr", False): # yapf: disable
        #     logger.debug(f'df_placings \t= \n{df_placings}')

        # Combined placings and groups.  No group placings yet.
        df_boat_placings_groups = df_placings.join(
            self.series.df_group_memberships, on=Col.ID, how="left")
        #  assert self.series.df_group_memberships.index.is_unique
        # ==============================================================

        df_races_divs = df_boat_placings_groups[df_boat_placings_groups[
            Col.GROUP_TYPE] == GroupType.DIVISION].reset_index()

        # Multi-index:
        df_races_divs = df_races_divs.set_index(
            [Col.GROUPING, Col.RACE_NO, Col.GROUP]).sort_index()
        # --------------------------------------------------------------
        # logger.warning('FIXME: This belongs in validation!')
        # dupes = df_divisions.duplicated(
        #     subset=[Col.RACE_NO, Col.GROUPING, Col.GROUP,
        #             Col.ID])  # pyright: ignore
        # assert not dupes.any(), (
        #     "Duplicate competitor in same division per race:\n"
        #     f"{df_divisions.loc[dupes]}")
        # --------------------------------------------------------------

        # Rank competitors within each division per race
        dfm_divisions_ranks = df_races_divs.copy()
        dfm_divisions_ranks["Rank"] = (dfm_divisions_ranks.groupby(
            [Col.RACE_NO, Col.GROUPING,
             Col.GROUP])[pts_adjusted_col].rank(method="min", ascending=True))

        # ==============================================================
        # Teams
        # Set up multi-index scoring DataFrame:
        df_races_teams = df_boat_placings_groups[df_boat_placings_groups[
            Col.GROUP_TYPE] == GroupType.TEAM].reset_index()

        df_races_teams = df_races_teams.set_index(
             [Col.GROUPING, Col.RACE_NO, Col.GROUP]).sort_index()

        df_races_teams["_rank_in_team"] = (
            df_races_teams
            .groupby(level=[Col.GROUPING, Col.GROUP, Col.RACE_NO])[pts_adjusted_col]
            .rank(method="first", ascending=True)
        )

        # ==============================================================
        # Score for race:
        def score_team(group):
            # sort by corrected points (low is good)
            g = group.sort_values(pts_adjusted_col)
            # take best N
            top = g[pts_adjusted_col].iloc[:team_best_n]
            # pad if needed
            if len(top) < team_best_n:
                missing = team_best_n - len(top)
                penalty = pd.Series([team_missing_member_points] * missing)
                top = pd.concat([top, penalty], ignore_index=True)
            return top.sum()
        # ==============================================================
        dfm_teams_scores = (df_races_teams
                            # .groupby(level=[0, 1, 2])
                            .groupby(level=[Col.GROUPING, Col.GROUP, Col.RACE_NO])
                            .apply(score_team).to_frame(name=TEAM_POINTS))

        dfm_teams_scores = dfm_teams_scores.reorder_levels(
            [Col.GROUPING, Col.RACE_NO, Col.GROUP]
        ).sort_index()

        # # Easier to handle discards:
        # pivot_scores = (dfm_team_scores.reset_index().pivot_table(
        #     index=[Col.GROUPING, Col.GROUP],
        #     columns=Col.RACE_NO,
        #     values=TEAM_POINTS))

        # with pd.option_context("display.max_rows", None, "display.max_columns", None, "display.width", 0, "display.max_colwidth", None, "display.precision", 3, "display.expand_frame_repr", False): # yapf: disable
        #     logger.debug(f'dfm_divisions_ranks \t= \n{dfm_divisions_ranks}')
        # with pd.option_context("display.max_rows", None, "display.max_columns", None, "display.width", 0, "display.max_colwidth", None, "display.precision", 3, "display.expand_frame_repr", False): # yapf: disable
        #     logger.debug(f'dfm_team_scores \t= \n{dfm_teams_scores}')

        return dfm_divisions_ranks, dfm_teams_scores


    def _compute_race_points_adjustment(
            self,
            df: pd.DataFrame,
            max_penalty: int,
    ) -> pd.DataFrame:
        """Points adjustment in LONG format."""

        pts_col = canonical(SemanticCol.POINTS_RACE, self.fleet)
        pts_adjusted_col = canonical(SemanticCol.POINTS_RACE_ADJUSTED,
                                      self.fleet)

        scs = scoring_codes_selection(is_points_adjustment=True)

        # Initialise
        df[pts_adjusted_col] = df[pts_col]

        # Apply adjustments
        mask = df[Col.SCORING_CODE].isin(scs)

        df.loc[mask, pts_adjusted_col] = (
            df.loc[mask, pts_col]
            + df.loc[mask, Col.SCORING_PENALTY_OR_REDRESS]
        )

        # Clamp to [0, max_penalty]
        df[pts_adjusted_col] = df[pts_adjusted_col].clip(
            lower=0,
            upper=max_penalty,
        )

        return df

    def _compute_race_points_adjustment_OLD_WIDE(self, df: pd.DataFrame,
                                         max_penalty: int) -> pd.DataFrame:
        """Make points adjustments for scoring penalties or redress.
        If a penaltiy is prevented from exceeding the max race penalty.
        :param df: has same shape as self.series.df_races
        """
        logger.warning('FIXME: Fleet level only. Fix for divisions.')
        pts_col = canonical(SemanticCol.POINTS_RACE, self.fleet)
        pts_adjusted_col = canonical(SemanticCol.POINTS_RACE_ADJUSTED,
                                      self.fleet)


        scs = scoring_codes_selection(is_points_adjustment=True)

        df[pts_adjusted_col] = df[pts_col]  # initialise.
        for code in scs:
            mask = self.series.df_races[Col.SCORING_CODE] == code
            df.loc[mask, pts_adjusted_col] = (
                df.loc[mask, pts_col] +
                self.series.df_races.loc[mask, Col.SCORING_PENALTY_OR_REDRESS])

        # Clamp per race
        # max_penalty_per_race = df.groupby(level="Race")[Col.RACE_PLACE].transform("max") + 1
        #
        # Clamp same for all races:
        max_penalty_per_race = max_penalty
        df[pts_adjusted_col] = df[pts_adjusted_col].clip(
            upper=max_penalty_per_race)
        # with pd.option_context("display.max_rows", 20, "display.max_columns", None, "display.width", 0, "display.max_colwidth", None, "display.precision", 3, "display.expand_frame_repr", False): # yapf: disable
        #     logger.debug(f'df \t= \n{df}')
        #     logger.debug(f'df.types \t= \n{df.dtypes}')  # or df.dtypes["A"]
        return df

    def get_fleet_size(self, df_races, group_cols: list[Col]):
        """Get the fleet size based on division or whole of fleet.
            :param df_races: 
            :param group_cols: group_cols == [Col.RACE_NO] for fleet results.
            :returns:
            """
        if len(group_cols) == 1 and group_cols[0] == Col.RACE_NO:
            return df_races.groupby(Col.RACE_NO)[Col.ID].transform("count")
        else:
            return df_races[Col.DIVISION_SIZE]

    # def get_fleet_size(self, df_races, group_cols):
    #     """Get the fleet size based on division or whole of fleet.
    #     :param df_races:
    #     :param group_cols: group_cols == [Col.RACE_NO] for fleet results.
    #     :returns:
    #     """

    #     if group_cols == [Col.RACE_NO]:
    #         return df_races.groupby(Col.RACE_NO)[Col.ID].transform("count")
    #     else:
    #         return df_races[Col.DIVISION_SIZE]

    def compute_race_placings_and_rank(self, df_races: pd.DataFrame,
                                       # is_fleet: bool = True,
                                       # group_cols: list[Col] = [Col.RACE_NO],
                                       ) -> pd.DataFrame:
        """
        Assign positions and low-point scores for each race based on elapsed or corrected times.
        self.fleet determines if we calculate HANDICAP or SCRATCH values.
        #
        Ties are given equal positions and average points (e.g. two tied for 2nd each receive 2.5 points).
        Non-finishers (e.g. DNS, DNF, DSQ) receive points equal to number_of_finishers + 1.
        Note: HERs are ignored.
        * Uses this for progressive placings by passing slice including some races.

        Usage: compute_race_placings_and_rank(df_races, is_fleet=..., cols = ...)
            Division progressive
            cols = group_cols = [Col.RACE_NO, Col.DIVISION_TYPE, Col.DIVISION]
            cols = series_group_cols = [Col.DIVISION_TYPE, Col.DIVISION, Col.ID]

            Fleet Progressive     
            cols = group_cols = [Col.RACE_NO]  # for race scoring
            cols = series_group_cols = [Col.ID]

        :param df_races: long format (many rows) for all division types OR short format with no divisions
        when calculating for the whole fleet. 
        :param is_fleet: True if calculating whole of fleet results, else Division.
        :param group_cols: determine groupings (see Usage example)
        :param df_races: all races of a series in long format with boats repeated
        for each division.
        :return: Multi-index DataFrame matching shape of df_races with placings and points.
        
        """
        df_races = df_races.copy()
        group_cols=[Col.RACE_NO, Col.DIVISION_TYPE, Col.DIVISION]

        # if len(group_cols) == 1 and group_cols[0] == Col.RACE_NO:
        #     if Col.DIVISION_TYPE in df_races.columns:
        #         raise ValueError("Fleet scoring must use non-expanded df_races (not long format)!")

        # if is_fleet:
        #     if Col.DIVISION_TYPE in df_races.columns:
        #         raise ValueError("Fleet scoring must use non-expanded df_races (not long format)!")
        #     fleet_size = (
        #         df_races
        #         .groupby(level=Col.RACE_NO)
        #         .size()
        #         .reindex(df_races.index, level=Col.RACE_NO))
        #     group_cols = [Col.RACE_NO]
        # else:
        #     if Col.DIVISION_SIZE not in df_races.columns:
        #         raise ValueError("DIVISION_SIZE missing for division scoring")
        #     fleet_size = df_races[Col.DIVISION_SIZE]

        fleet_size = df_races[Col.DIVISION_SIZE]
        max_penalty_pts = fleet_size + 1
        her_points = fleet_size

        # --- Column setup ---
        time_col = canonical(Col.TIME_HANDICAP if self.fleet is FleetType.HANDICAP else Col.TIME_YARDSTICK)
        placing_col = canonical(SemanticCol.PLACE_RACE, self.fleet)
        pts_col = canonical(SemanticCol.POINTS_RACE, self.fleet)
        pts_adjusted_col = canonical(SemanticCol.POINTS_RACE_ADJUSTED, self.fleet)
        rank_col = canonical(SemanticCol.RANK_RACE, self.fleet)
        time_lag_col = canonical(SemanticCol.TIME_LAG_RACE, self.fleet)
        time_placing_col = canonical(SemanticCol.TIME_PLACING, self.fleet)

        # --- Competitor count ---
        # n_registered = self.series.df_competitors[Col.REGISTERED].sum()
        # # n_competitors_per_race = df_races.groupby(level=Col.RACE_NO)[Col.VALID].sum()
        # max_penalty_pts = n_registered + 1
        # her_points = n_registered


        # --------------------------------------------------------------
        # --- Flag NA issues ---
        # mask_na = df_races[Col.VALID].isna()
        # for race_no, df_na in df_races.loc[mask_na].groupby(level=Col.RACE_NO):
        #     with pd.option_context("display.max_rows", 10, "display.max_columns", None, "display.width", 0, "display.max_colwidth", None, "display.precision", 3, "display.expand_frame_repr", False): # yapf: disable
        #         logger.warning(f"Found NAs in \"{Col.VALID}\" for race {race_no}:\n{df_na}")

        # --- Masks ---
        mask_valid = (df_races[Col.VALID] == True) # NA and False are ignored.

        if self.fleet is FleetType.HANDICAP:
            mask_her = df_races[Col.NOMINAL_HER].fillna(False).astype(bool)
        else:
            mask_her = pd.Series(False, index=df_races.index)
        mask_scoring = mask_valid & ~mask_her

        # ==============================================================
        # Initialise:
        #df_races = pd.DataFrame(index=df_races.index)
        df_races[placing_col] = pd.Series(pd.NA, index=df_races.index, dtype="Int64")
        df_races[pts_col] = max_penalty_pts.astype("Float64") # max_penalty_pts is a Series!
        df_races[rank_col] = pd.Series(pd.NA, index=df_races.index, dtype="Int64")
        df_races[time_lag_col] = pd.Series(pd.NA, index=df_races.index, dtype="timedelta64[ns]")

        # --------------------------------------------------------------

        # --- Scoring boats (VALID and not HER)---
        df_races.loc[mask_scoring, placing_col] = (
            df_races.loc[mask_scoring]
            .groupby(group_cols)[time_col]
            .rank(method="min")
            .astype("Int64")
        )

        df_races.loc[mask_scoring, pts_col] = (
            df_races.loc[mask_scoring]
            .groupby(group_cols)[time_col]
            .rank(method="average")
            .astype(float)
        )

        if self.fleet == FleetType.HANDICAP:
            df_races.loc[(mask_valid & mask_her), pts_col] = her_points


        # --- Apply scoring corrections ---
        df_races = self._compute_race_points_adjustment(df_races, max_penalty_pts)

        # --------------------------------------------------------------

        # Only rank valid races
        df_races.loc[mask_scoring, rank_col] = (
            df_races.loc[mask_scoring]
            .groupby(group_cols)[pts_adjusted_col]
            .rank(method="min")
            .astype("Int64")
        )
        # --------------------------------------------------------------

        logger.warning('FIXME: Move lag calcs to handicapping....')
        # Lag behind best yardstick or handicap elapsed time:
        # df_races.loc[mask_valid, time_lag_col] = (
        #     pd.to_timedelta( #
        #     df_races.loc[mask_valid, time_placing_col]
        #     - df_races.loc[mask_valid].groupby(group_cols)[time_placing_col].transform("min")
        #     , unit="s")
        # )

        # df_races = order_columns(df_races, race_cols_order)  # tidy
        df_races = order_columns(df_races, race_cols_order)  # tidy
        return df_races #, df_races



    # def compute_race_placings_and_rank_OLD(self, df_races: pd.DataFrame) -> pd.DataFrame:
    #     """
    #     Assign positions and low-point scores for each race based on elapsed or corrected times.

    #     Ties are given equal positions and average points (e.g. two tied for 2nd each receive 2.5 points).
    #     Non-finishers (e.g. DNS, DNF, DSQ) receive points equal to number_of_finishers + 1.
    #     :return: Multi-index DataFrame matching self.series.df_races with Col.PLACE and Col.POINTS
    #     """
    #     # --- Column setup ---
    #     time_col = canonical(Col.TIME_HANDICAP if self.fleet is FleetType.HANDICAP else Col.TIME_YARDSTICK)
    #     placing_col = canonical(SemanticCol.PLACE_RACE, self.fleet)
    #     pts_col = canonical(SemanticCol.POINTS_RACE, self.fleet)
    #     pts_adjusted_col = canonical(SemanticCol.POINTS_RACE_ADJUSTED, self.fleet)
    #     rank_col = canonical(SemanticCol.RANK_RACE, self.fleet)
    #     time_lag_col = canonical(SemanticCol.TIME_LAG_RACE, self.fleet)
    #     time_placing_col = canonical(SemanticCol.TIME_PLACING, self.fleet)

    #     # --- Competitor count ---
    #     n_registered = self.series.df_competitors[Col.REGISTERED].sum()
    #     # n_competitors_per_race = df_races.groupby(level=Col.RACE_NO)[Col.VALID].sum()
    #     max_penalty_pts = n_registered + 1
    #     her_points = n_registered

    #     # --- Masks ---
    #     mask_valid = df_races[Col.VALID].fillna(False).astype(bool)

    #     if self.fleet is FleetType.HANDICAP:
    #         mask_her = df_races[Col.NOMINAL_HER].fillna(False).astype(bool)
    #     else:
    #         mask_her = pd.Series(False, index=df_races.index)
    #     mask_scoring = mask_valid & ~mask_her

    #     # ==============================================================
    #     # Initialise:
    #     df_races[placing_col] = pd.Series(pd.NA, index=df_races.index, dtype="Int64")
    #     df_races[pts_col] = pd.Series(max_penalty_pts, index=df_races.index, dtype="Float64")
    #     df_races[rank_col] = pd.Series(pd.NA, index=df_races.index, dtype="Int64")
    #     df_races[time_lag_col] = pd.Series(pd.NA, index=df_races.index, dtype="timedelta64[ns]")
    #     # --------------------------------------------------------------

    #     # --- Log NA issues ---
    #     mask_na = df_races[Col.VALID].isna()
    #     for race_no, df_na in df_races.loc[mask_na].groupby(level=Col.RACE_NO):
    #         with pd.option_context("display.max_rows", 10, "display.max_columns", None, "display.width", 0, "display.max_colwidth", None, "display.precision", 3, "display.expand_frame_repr", False): # yapf: disable
    #             logger.error(f"Found NAs in {Col.VALID} for race {race_no}:\n{df_na}")


    #     # --- Scoring boats (VALID and not HER)---
    #     df_races.loc[mask_scoring, placing_col] = (
    #         df_races.loc[mask_scoring]
    #         .groupby(level=Col.RACE_NO)[time_col]
    #         .rank(method="min")
    #         .astype("Int64")
    #     )

    #     df_races.loc[mask_scoring, pts_col] = (
    #         df_races.loc[mask_scoring]
    #         .groupby(level=Col.RACE_NO)[time_col]
    #         .rank(method="average")
    #         .astype(float)
    #     )

    #     if self.fleet == FleetType.HANDICAP:
    #         df_races.loc[(mask_valid & mask_her), pts_col] = her_points

    #     # --- Invalid boats ---
    #     #df_races.loc[mask_invalid, pts_col] = max_penalty_pts
    #     # Put scoring code in placing.
    #     logger.warning('FIXME: Is this necessary???')
    #     # df_races.loc[mask_invalid, placing_col] = (
    #     #     df_races.loc[mask_invalid, Col.SCORING_CODE]
    #     #     .astype("string")
    #     # )

    #     # --- Apply scoring corrections ---
    #     df_races = self._compute_race_points_adjustment(df_races, max_penalty_pts)

    #     # --------------------------------------------------------------
    #     # Only rank valid races:
    #     df_races.loc[mask_scoring, rank_col] = (
    #         df_races.loc[mask_scoring]
    #         .groupby(level=Col.RACE_NO)[pts_adjusted_col]
    #         .rank(method="min")
    #         .astype("Int64")
    #     )
    #     # --------------------------------------------------------------

    #     # Lag behind best yardstick or handicap elapsed time:
    #     df_races.loc[mask_valid, time_lag_col] = (
    #         pd.to_timedelta( #
    #         df_races.loc[mask_valid, time_placing_col]
    #         - df_races.loc[mask_valid].groupby(Col.RACE_NO)[time_placing_col].transform("min")
    #         , unit="s")
    #     )

    #     df_races = order_columns(df_races, race_cols_order)  # tidy
    #     return df_races




    # def compute_race_placings_and_rank_WIDE_GROUP(self, df_races: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    #     """
    #     Assign positions and low-point scores for each race based on elapsed or corrected times.
    #     self.fleet determines if we calculate HANDICAP or SCRATCH values.
    #     #
    #     Ties are given equal positions and average points (e.g. two tied for 2nd each receive 2.5 points).
    #     Non-finishers (e.g. DNS, DNF, DSQ) receive points equal to number_of_finishers + 1.
    #     Note: HERs are ignored.
    #     * Uses this for progressive placings by passing slice including some races.
    #     * Use this for division results by masking a division of interest.
    #     :param df_races: One or more races from series.  Maybe masked for a Col.DIVISION
    #     :return: Multi-index DataFrame matching shape of df_races with placings and points.
    #     """
    #     # --- Column setup ---
    #     time_col = canonical(Col.TIME_HANDICAP if self.fleet is FleetType.HANDICAP else Col.TIME_YARDSTICK)
    #     placing_col = canonical(SemanticCol.PLACE_RACE, self.fleet)
    #     pts_col = canonical(SemanticCol.POINTS_RACE, self.fleet)
    #     pts_adjusted_col = canonical(SemanticCol.POINTS_RACE_ADJUSTED, self.fleet)
    #     rank_col = canonical(SemanticCol.RANK_RACE, self.fleet)
    #     time_lag_col = canonical(SemanticCol.TIME_LAG_RACE, self.fleet)
    #     time_placing_col = canonical(SemanticCol.TIME_PLACING, self.fleet)

    #     # --- Competitor count ---
    #     n_registered = self.series.df_competitors[Col.REGISTERED].sum()
    #     # n_competitors_per_race = df_races.groupby(level=Col.RACE_NO)[Col.VALID].sum()
    #     max_penalty_pts = n_registered + 1
    #     her_points = n_registered

    #     # --------------------------------------------------------------
    #     # --- Flag NA issues ---
    #     mask_na = df_races[Col.VALID].isna()
    #     for race_no, df_na in df_races.loc[mask_na].groupby(level=Col.RACE_NO):
    #         with pd.option_context("display.max_rows", 10, "display.max_columns", None, "display.width", 0, "display.max_colwidth", None, "display.precision", 3, "display.expand_frame_repr", False): # yapf: disable
    #             logger.warning(f"Found NAs in \"{Col.VALID}\" for race {race_no}:\n{df_na}")

    #     # --- Masks ---
    #     mask_valid = (df_races[Col.VALID] == True) # NA and False are ignored.

    #     if self.fleet is FleetType.HANDICAP:
    #         mask_her = df_races[Col.NOMINAL_HER].fillna(False).astype(bool)
    #     else:
    #         mask_her = pd.Series(False, index=df_races.index)
    #     mask_scoring = mask_valid & ~mask_her

    #     # ==============================================================
    #     # Initialise:
    #     df_results = pd.DataFrame(index=df_races.index)
    #     df_results[placing_col] = pd.Series(pd.NA, index=df_races.index, dtype="Int64")
    #     df_results[pts_col] = pd.Series(max_penalty_pts, index=df_races.index, dtype="Float64")
    #     df_results[rank_col] = pd.Series(pd.NA, index=df_races.index, dtype="Int64")
    #     df_results[time_lag_col] = pd.Series(pd.NA, index=df_races.index, dtype="timedelta64[ns]")
    #     # --------------------------------------------------------------

    #     # --- Scoring boats (VALID and not HER)---
    #     df_results.loc[mask_scoring, placing_col] = (
    #         df_races.loc[mask_scoring]
    #         .groupby(level=Col.RACE_NO)[time_col]
    #         .rank(method="min")
    #         .astype("Int64")
    #     )

    #     df_results.loc[mask_scoring, pts_col] = (
    #         df_races.loc[mask_scoring]
    #         .groupby(level=Col.RACE_NO)[time_col]
    #         .rank(method="average")
    #         .astype(float)
    #     )

    #     if self.fleet == FleetType.HANDICAP:
    #         df_results.loc[(mask_valid & mask_her), pts_col] = her_points

    #     # --- Invalid boats ---
    #     #df_results.loc[mask_invalid, pts_col] = max_penalty_pts
    #     # Put scoring code in placing.
    #     # logger.warning('FIXME: Is this necessary???')
    #     # df_results.loc[mask_invalid, placing_col] = (
    #     #     df_results.loc[mask_invalid, Col.SCORING_CODE]
    #     #     .astype("string")
    #     # )

    #     # --- Apply scoring corrections ---
    #     df_results = self._compute_race_points_adjustment_OLD_WIDE(df_results, max_penalty_pts)

    #     # --------------------------------------------------------------

    #     # Only rank valid races
    #     df_results.loc[mask_scoring, rank_col] = (
    #         df_results.loc[mask_scoring]
    #         .groupby(level=Col.RACE_NO)[pts_adjusted_col]
    #         .rank(method="min")
    #         .astype("Int64")
    #     )
    #     # --------------------------------------------------------------

    #     # Lag behind best yardstick or handicap elapsed time:
    #     df_races.loc[mask_valid, time_lag_col] = (
    #         pd.to_timedelta( #
    #         df_races.loc[mask_valid, time_placing_col]
    #         - df_races.loc[mask_valid].groupby(Col.RACE_NO)[time_placing_col].transform("min")
    #         , unit="s")
    #     )

    #     df_races = order_columns(df_races, race_cols_order)  # tidy
    #     df_results = order_columns(df_results, race_cols_order)  # tidy
    #     return df_races, df_results



    # # def compute_race_placings_and_rank_OLD(self, df_races: pd.DataFrame) -> pd.DataFrame:
    # #     """
    # #     Assign positions and low-point scores for each race based on elapsed or corrected times.

    # #     Ties are given equal positions and average points (e.g. two tied for 2nd each receive 2.5 points).
    # #     Non-finishers (e.g. DNS, DNF, DSQ) receive points equal to number_of_finishers + 1.
    # #     :return: Multi-index DataFrame matching self.series.df_races with Col.PLACE and Col.POINTS
    # #     """
    # #     # --- Column setup ---
    # #     time_col = canonical(Col.TIME_HANDICAP if self.fleet is FleetType.HANDICAP else Col.TIME_YARDSTICK)
    # #     placing_col = canonical(SemanticCol.PLACE_RACE, self.fleet)
    # #     pts_col = canonical(SemanticCol.POINTS_RACE, self.fleet)
    # #     pts_adjusted_col = canonical(SemanticCol.POINTS_RACE_ADJUSTED, self.fleet)
    # #     rank_col = canonical(SemanticCol.RANK_RACE, self.fleet)
    # #     time_lag_col = canonical(SemanticCol.TIME_LAG_RACE, self.fleet)
    # #     time_placing_col = canonical(SemanticCol.TIME_PLACING, self.fleet)

    # #     # --- Competitor count ---
    # #     n_registered = self.series.df_competitors[Col.REGISTERED].sum()
    # #     # n_competitors_per_race = df_races.groupby(level=Col.RACE_NO)[Col.VALID].sum()
    # #     max_penalty_pts = n_registered + 1
    # #     her_points = n_registered

    # #     # --- Masks ---
    # #     mask_valid = df_races[Col.VALID].fillna(False).astype(bool)

    # #     if self.fleet is FleetType.HANDICAP:
    # #         mask_her = df_races[Col.NOMINAL_HER].fillna(False).astype(bool)
    # #     else:
    # #         mask_her = pd.Series(False, index=df_races.index)
    # #     mask_scoring = mask_valid & ~mask_her

    # #     # ==============================================================
    # #     # Initialise:
    # #     df_races[placing_col] = pd.Series(pd.NA, index=df_races.index, dtype="Int64")
    # #     df_races[pts_col] = pd.Series(max_penalty_pts, index=df_races.index, dtype="Float64")
    # #     df_races[rank_col] = pd.Series(pd.NA, index=df_races.index, dtype="Int64")
    # #     df_races[time_lag_col] = pd.Series(pd.NA, index=df_races.index, dtype="timedelta64[ns]")
    # #     # --------------------------------------------------------------

    # #     # --- Log NA issues ---
    # #     mask_na = df_races[Col.VALID].isna()
    # #     for race_no, df_na in df_races.loc[mask_na].groupby(level=Col.RACE_NO):
    # #         with pd.option_context("display.max_rows", 10, "display.max_columns", None, "display.width", 0, "display.max_colwidth", None, "display.precision", 3, "display.expand_frame_repr", False): # yapf: disable
    # #             logger.error(f"Found NAs in {Col.VALID} for race {race_no}:\n{df_na}")


    # #     # --- Scoring boats (VALID and not HER)---
    # #     df_races.loc[mask_scoring, placing_col] = (
    # #         df_races.loc[mask_scoring]
    # #         .groupby(level=Col.RACE_NO)[time_col]
    # #         .rank(method="min")
    # #         .astype("Int64")
    # #     )

    # #     df_races.loc[mask_scoring, pts_col] = (
    # #         df_races.loc[mask_scoring]
    # #         .groupby(level=Col.RACE_NO)[time_col]
    # #         .rank(method="average")
    # #         .astype(float)
    # #     )

    # #     if self.fleet == FleetType.HANDICAP:
    # #         df_races.loc[(mask_valid & mask_her), pts_col] = her_points

    # #     # --- Invalid boats ---
    # #     #df_races.loc[mask_invalid, pts_col] = max_penalty_pts
    # #     # Put scoring code in placing.
    # #     logger.warning('FIXME: Is this necessary???')
    # #     # df_races.loc[mask_invalid, placing_col] = (
    # #     #     df_races.loc[mask_invalid, Col.SCORING_CODE]
    # #     #     .astype("string")
    # #     # )

    # #     # --- Apply scoring corrections ---
    # #     df_races = self._compute_race_points_adjustment(df_races, max_penalty_pts)

    # #     # --------------------------------------------------------------
    # #     # Only rank valid races:
    # #     df_races.loc[mask_scoring, rank_col] = (
    # #         df_races.loc[mask_scoring]
    # #         .groupby(level=Col.RACE_NO)[pts_adjusted_col]
    # #         .rank(method="min")
    # #         .astype("Int64")
    # #     )
    # #     # --------------------------------------------------------------

    # #     # Lag behind best yardstick or handicap elapsed time:
    # #     df_races.loc[mask_valid, time_lag_col] = (
    # #         pd.to_timedelta( #
    # #         df_races.loc[mask_valid, time_placing_col]
    # #         - df_races.loc[mask_valid].groupby(Col.RACE_NO)[time_placing_col].transform("min")
    # #         , unit="s")
    # #     )

    # #     df_races = order_columns(df_races, race_cols_order)  # tidy
    # #     return df_races



@dataclass
class HandicapPlacings(RacePlacings):
    fleet: FleetType = FleetType.HANDICAP


@dataclass
class ScratchPlacings(RacePlacings):
    fleet: FleetType = FleetType.SCRATCH
