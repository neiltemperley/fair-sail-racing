# Copyright (c) 2025-2026 Neil Temperley
# SPDX-License-Identifier: MIT
# See the LICENSE file in the project root for full license text.
# https://github.com/neiltemperley/fair-sail-racing

from __future__ import annotations

import logging
from dataclasses import dataclass

import numpy as np
import pandas as pd
from fair_sail_racing.pipeline import ALL_CODE_SPECS
from fair_sail_racing.schema import Code, Col, Val, SemanticCol, canonical
from fair_sail_racing.utils import FleetType, order_columns, race_cols_order
from fair_sail_racing.racingcontext import PenaltyBasis
from fair_sail_racing.logging_setup import fixme

# ##############################################################
logger = logging.getLogger(__name__)
# ##############################################################


@dataclass
class RacePlacings:

    @staticmethod
    def team_race_points(
        df_race_placed: pd.DataFrame,
        team_size: int,
        max_points: float,
        pts_for_scoring_col: Col,
        team_pts_list_col: Col | str,
        team_pts_total_col: Col,
    ) -> pd.Series:
        """Return the scoring member IDs and race scores for a team for a given race.

        If a team has more valid finishes than n_min_team_size, the
        best n_min_team_size scores are selected.

        If a team has fewer than n_min_team_size valid members, max_points
        is added for each missing member.

        :param s_adjusted_points: Series of participating team members'
            adjusted race points, in member order.
        :param n_min_team_size: Minimum number of team members contributing
            to the team score.
        :param max_points: Points allocated to missing team members.
        :param pts_for_scoring_col: member race result
        :returns: Series as basis of new team_races_placed dataframe

        """
        s_points_for_scoring: pd.Series = df_race_placed[
            pts_for_scoring_col]  # type: ignore
        selected = set(s_points_for_scoring.nsmallest(team_size).index)
        ids = [
            boat_id for index, boat_id in df_race_placed[Col.ID].items()
            if index in selected
        ]
        scores: list[float] = [
            points for index, points in s_points_for_scoring.items()
            if index in selected
        ]
        n_missing = team_size - len(scores)
        ids += [pd.NA] * n_missing
        scores += [max_points] * n_missing
        result = {
            Col.IDS_TEAM: ids,
            team_pts_list_col: scores,
            team_pts_total_col: sum(scores),
            Col.SCORES_TEAM_NOT_COUNTED: {
                boat_id: points
                for index, boat_id, points in zip(
                    df_race_placed.index, df_race_placed[Col.ID],
                    s_points_for_scoring) if index not in selected
            },
        }
        return pd.Series(result)

    # def get_fleet_size(self, df_races, group_cols: list[Col]):
    #     """Get the fleet size based on division or whole of fleet.
    #         :param df_races:
    #         :param group_cols: group_cols == [Col.RACE_NO] for fleet results.
    #         :returns:
    #         """
    #     if len(group_cols) == 1 and group_cols[0] == Col.RACE_NO:
    #         return df_races.groupby(Col.RACE_NO)[Col.ID].transform("count")
    #     else:
    #         return df_races[Col.GROUP_SIZE]

    @staticmethod
    def calc_time_yardstick_handicap_redress(
        df_scratch_scoring: pd.DataFrame,
        df_handicap_base: pd.DataFrame,
    ) -> pd.DataFrame:
        """
        Apply redress RDG to handicap results in a fair way.
        Based on scratch results after redress calculates a "redress equivalent elapsed time" that can be used on handicap placing.
        Note: We can't simply make a points correction to handicap results.
        
        A Redress RDG (always ``Col.SCORING_ADJUSTMENT`` < 0) means a boat finished with a larger elapsed time
        ``Col.TIME_YARDSTICK`` than expected.  So in that case, for handicapping, we want to calculate a better estimate
        of ``Col.TIME_YARDSTICK`` to use to calculate handicap placing.

        NOTE: In contrast a Scoring Penalty SCP (``Col.SCORING_ADJUSTMENT`` > 0) is a placing penalty and can be
        equally applied to handicap as to scratch.

        This method takes each boat's ``Col.POINTS_RACE_SCRATCH_ADJUSTED`` which is adjusted for Redress and converts
        this to an equivalent ``Col.TIME_YARDSTICK`` finishing time.  It interpolates between the points and times
        of the other finishers in the same race.  The original time of a boat with Redress isn't valid, so it's never
        used to estimate a time for any boat.  It's only a limit: Redress can't make a boat slower.

        The new time is valid.  It's used for the boat's performance and handicap and in the race's harmonic mean.

        We can only run this method AFTER the scratch placing step, then we can do the handicap calculation.

        This method is stable at fleet boundaries.
        Note: With Divisions, default indexes of ``df_scratch_scoring`` and ``df_handicap_placing`` don't match!
        
        :param df_scratch_scoring: has all placing results.
        :param df_handicap_placing: No Placing data.  Ready for placing calcs.
        :returns: DataFrame with Col.TIME_YARDSTICK_HANDICAP valid for handicapping calcs, e.g. times with DSQ are now NA values.
        """
        # logger.debug('df_scratch_scoring \t= \n%s', df_scratch_scoring.to_string(max_rows=14, float_format=lambda x: f"{x:.3f}")) # yapf: disable

        # Change to MultiIndex so indexes match!
        idx_cols =[Col.RACE_NO, Col.ID]
        df_handicap_base = df_handicap_base.copy().set_index(idx_cols)
        df_scratch_scoring = df_scratch_scoring.copy().set_index(idx_cols)

        # Columns of interest:
        points_col = Col.POINTS_RACE_SCRATCH  # not adjusted, for the reference curve
        points_adjusted_col = Col.POINTS_RACE_SCRATCH_ADJUSTED  # after redress
        time_col = Col.TIME_PLACING_SCRATCH

        # Only all-of-fleet data. Don't need all other division info!
        # Boats that aren't registered get no time, so they never affect handicaps:
        mask_valid_fleet_all = (
            (df_scratch_scoring[Col.DIVISION_TYPE].eq(Val.DIVISION_TYPE_FLEET))
            &  #
            (df_scratch_scoring[Col.DIVISION].eq(Val.DIVISION_VALUE_ALL))
            & (df_scratch_scoring[points_col].notna())
            & (df_scratch_scoring[time_col].notna())
            & (df_scratch_scoring[Col.REGISTERED].eq(True))
        )
        df_scratch_scoring = df_scratch_scoring.loc[mask_valid_fleet_all].copy()

        # ==============================================================
        # Initialise result:
        df_scratch_scoring[Col.TIME_YARDSTICK_HANDICAP_POST_REDRESS] = df_scratch_scoring[time_col]

        mask_redress = (df_scratch_scoring[Col.SCORING_CODE]
                        .eq(Code.REDRESS).fillna(False).astype(bool))
        s_race_no = df_scratch_scoring.index.get_level_values(Col.RACE_NO)

        # Only compare with boats in the same race:
        for race_no in s_race_no[mask_redress].unique():
            mask_race = s_race_no == race_no
            mask = mask_race & mask_redress
            # Reference curve (yardstick) of boats with valid times:
            df_ref = df_scratch_scoring.loc[mask_race & ~mask_redress].sort_values(points_col)
            if df_ref.empty:
                logger.warning(
                    f'Race {race_no}: every finisher has Scoring Code "{Code.REDRESS}" so there are '
                    "no other times to compare with. Their original times are used for handicaps.")
                continue
            # Note: np.interp() clamps to the first and last times.
            time_estimated = np.interp(
                df_scratch_scoring.loc[mask, points_adjusted_col].to_numpy(float),
                df_ref[points_col].to_numpy(float),
                df_ref[time_col].to_numpy(float))
            # Redress never makes a boat slower:
            df_scratch_scoring.loc[mask, Col.TIME_YARDSTICK_HANDICAP_POST_REDRESS] = np.minimum(
                time_estimated, df_scratch_scoring.loc[mask, time_col].to_numpy(float))

        df_handicap_base = df_handicap_base.join(
            df_scratch_scoring[Col.TIME_YARDSTICK_HANDICAP_POST_REDRESS], how="left")

        # logger.debug('BEFORE df_handicap_base \t= \n%s', df_handicap_base.to_string(max_rows=100, float_format=lambda x: f"{x:.3f}")) # yapf: disable
        # logger.debug(f'df_handicap_base.types \t= \n{df_handicap_base.dtypes}') # or df.dtypes["A"]
        # # Correct Col.TIME_YARDSTICK_HANDICAP
        # logger.warning('FIXME: 2026-11-16 08:14: This looks wrong. .isin(SCORING_PENALTY_CODES) should be REDRESS only?')
        # Time used for handicap placing including redress time correction
        # Set values to np.nan in rare case of not valid, e.g. with DSQ.
        fixme('2026-11-20 11:13: Testing comment out this code...')
        # df_handicap_base[Col.TIME_YARDSTICK_HANDICAP_POST_REDRESS] = (
        #     df_handicap_base[Col.TIME_YARDSTICK_HANDICAP_POST_REDRESS]
        #     .where(
        #         df_handicap_base[Col.SCORING_CODE].isin(SCORING_PENALTY_CODES)
        #         | df_handicap_base[Col.SCORING_CODE].isna()
        #     )
        # )

        # Revert MultiIndex to columns:
        df_handicap_base = df_handicap_base.reset_index()

        # logger.debug('df_handicap_base \t= \n%s', df_handicap_base.to_string(max_rows=100, float_format=lambda x: f"{x:.3f}")) # yapf: disable

        return df_handicap_base

    @staticmethod
    def _apply_unregistered_penalty(df: pd.DataFrame, mask: pd.Series, pts_col: Col) -> pd.DataFrame:
        """Set a penalty for unregisted participants.
        This is usually the maximum penalty.
        :param df:
        :param pts_col: result goes here
        :returns: modified df
        """
        s_max_penalty = df.loc[mask, Col.PENALTY_BASIS] + 1
        df.loc[mask, pts_col] = s_max_penalty
        return df

    @staticmethod
    def _apply_scoring_code_points_adjustment(
        df: pd.DataFrame,
        mask_scoring: pd.Series,
        fleet: FleetType,
    ) -> pd.DataFrame:
        """For results with a scoring code, applies a points adjustment as a penalty or benefit.
        Applies the relevant score_code_placer_fn for each scoring code.
        Note:
        A points adjustment only applies to scratch results.
        A handicap adjustment pts only applies to codes other than Code.REDRESS
         which is transferred to an equivalent time elsewhere.
        :param df: 
        :param mask_scoring: rows valid for scoring alteration
        :param fleet: scratch or handicap
        :returns: df adjusted.
        """
        pts_col = canonical(SemanticCol.POINTS_RACE, fleet)
        pts_adjusted_col = canonical(SemanticCol.POINTS_RACE_ADJUSTED, fleet)
        # Identify rows with a scoring code
        mask_scoring_codes = df[Col.SCORING_CODE].notna() # & mask_scoring

        # Initialise
        df[pts_adjusted_col] = df[pts_col]

        for sc in df.loc[mask_scoring_codes, Col.SCORING_CODE].unique():
            score_code_placer_fn = ALL_CODE_SPECS[sc].score_code_scoring_fn
            if not score_code_placer_fn:
                logger.warning(f'No scorer code function for scoring code \t= {sc}') # yapf: disable
                continue
            if sc is Code.REDRESS and fleet is FleetType.HANDICAP:
                # We do nothing here.  Handicap Redress is a more complex calculation
                # that must be done later.
                continue
            df = score_code_placer_fn(df, pts_adjusted_col, sc)

        # Incomplete entries, e.g. no time and no scoring code, have no points yet.
        # Validation has warned about them.  Score them like a DNC:
        mask_incomplete = df[pts_adjusted_col].isna()
        df.loc[mask_incomplete, pts_adjusted_col] = (
            df.loc[mask_incomplete, Col.PENALTY_BASIS] + 1)

        # logger.debug('AFTER: df \t= \n%s', df.to_string(max_rows=40, float_format=lambda x: f"{x:.3f}")) # yapf: disable
        return df



    @staticmethod
    def _add_penalty_basis(df: pd.DataFrame,
                   fleet: FleetType,
                   penalty_basis: PenaltyBasis) -> pd.DataFrame:
        """Add Col.PENALTY_BASIS to df for calculating maximum penalties, e.g. for DSQ.
        :param df: 
        :param penalty_basis: 
        :returns: modified df
        """
        if penalty_basis is PenaltyBasis.FLEET_SIZE:
            fleet_size = (
                df.loc[
                    df[Col.DIVISION_TYPE].eq(Val.DIVISION_TYPE_FLEET), Col.GROUP_SIZE] #
                .iloc[0])
            df[Col.PENALTY_BASIS] = pd.Series(fleet_size, index=df.index, dtype="Float64")

        elif penalty_basis is PenaltyBasis.DIVISION_SIZE:
            df[Col.PENALTY_BASIS] = df[Col.GROUP_SIZE]

        elif penalty_basis is PenaltyBasis.N_STARTERS:
            time_placing_col = canonical(SemanticCol.TIME_PLACING, fleet)
            mask_valid_time = df[time_placing_col].notna()
            mask_no_finish = (df[Col.SCORING_CODE] #
                              .isin([Code.DID_NOT_FINISH, Code.RETIRED]))
            mask_starter = mask_valid_time | mask_no_finish
            # Count number of starters.
            s_n_starters = (
                df.loc[mask_starter, Col.RACE_NO]
                .value_counts())
            # Map to all competitors listed in race:
            df[Col.PENALTY_BASIS] = (
                df[Col.RACE_NO]
                .map(s_n_starters)
                .astype("Float64"))

        else:
            raise ValueError(f'Missing case! penalty_basis = {penalty_basis!r}') # pyright: ignore
        return df

    @staticmethod
    def compute_race_placings_and_rank(
        df_races_for_placing: pd.DataFrame,
        has_teams: bool,
        team_size: int,
        teams_max_points: float,
        fleet: FleetType,
        penalty_basis: PenaltyBasis,
    ) -> tuple[pd.DataFrame, pd.DataFrame | None]:
        """
        Assign positions and low-point scores for each race based on elapsed or corrected times.
        ``fleet`` determines if we calculate HANDICAP or SCRATCH values.
        #
        Ties are given equal positions and average points (e.g. two tied for 2nd each receive 2.5 points).
        Non-finishers (e.g. DNS, DNF, DSQ) receive points equal to number_of_finishers + 1.
        Unregistered boats also receive DNC points, i.e. equal to number_of_finishers + 1.
        Note: HERs are ignored.
        * Uses this for progressive placings by passing slices including progressively more races.

        Once placings are done team results are calculated and returned in a separate DataFrame.

        NOTE: THIS IS WHERE THE TEAMS RACE DATA DATAFRAME IS CREATED!
        
        Usage: compute_race_placings_and_rank(df_races, is_fleet=..., cols = ...)
            Division progressive
            cols = group_cols = [Col.RACE_NO, Col.DIVISION_TYPE, Col.DIVISION]
            cols = series_group_cols = [Col.DIVISION_TYPE, Col.DIVISION, Col.ID]

            Fleet Progressive     
            cols = group_cols = [Col.RACE_NO]  # for race scoring
            cols = series_group_cols = [Col.ID]

        :param df_races_placings_core: long format (many rows) for all division types.
        :param team_size: A team has this many members. Teams with fewer have dummy fill-in team members added
        who score team_max_points.
        :param team_max_points: dummy fill-in team members score team_max_points.
        :return: tuple DataFrames: (Long DataFrame matching shape of df_races with placings and points, and
        Long DataFrame of team race results only.)
        
        """
        # logger.debug('df_races_for_placing \t= \n%s', df_races_for_placing.to_string(max_rows=100, float_format=lambda x: f"{x:.3f}")) # yapf: disable
        # logger.debug(f'team_size      \t= {team_size}')
        # --------------------------------------------------------------
        df = df_races_for_placing.copy()
        df[Col.FLEET] = fleet  # for diagnostic safety
        df = RacePlacings._add_penalty_basis(df, fleet, penalty_basis)
        s_her_points = df[Col.PENALTY_BASIS]

        division_group_cols = [Col.RACE_NO, Col.DIVISION_TYPE, Col.DIVISION]
        team_group_cols = [Col.RACE_NO, Col.DIVISION_TYPE, Col.DIVISION, Col.TEAM_NAME]

        # --------------------------------------------------------------
        # Columns
        time_placing_col = canonical(SemanticCol.TIME_PLACING, fleet)
        placing_col = canonical(SemanticCol.PLACE_RACE, fleet)
        pts_col = canonical(SemanticCol.POINTS_RACE, fleet)
        pts_adjusted_col = canonical(SemanticCol.POINTS_RACE_ADJUSTED, fleet)
        pts_team_list_col = canonical(SemanticCol.POINTS_RACE_TEAM_LIST, fleet)
        pts_team_total_col = canonical(SemanticCol.POINTS_RACE_TEAM_TOTAL, fleet)
        pts_team_placing_col = canonical(SemanticCol.POINTS_RACE_TEAM_PLACING, fleet)
        rank_col = canonical(SemanticCol.RANK_RACE, fleet)
        team_rank_col = canonical(SemanticCol.RANK_RACE_TEAM_PLACING, fleet)

        # --------------------------------------------------------------
        # --- Flag NA issues ---
        # mask_na = df_races[Col.VALID].isna()
        # for race_no, df_na in df_races.loc[mask_na].groupby(Col.RACE_NO):
        #     with pd.option_context("display.max_rows", 10, "display.max_columns", None, "display.width", 0, "display.max_colwidth", None, "display.precision", 3, "display.expand_frame_repr", False): # yapf: disable
        #         logger.warning(f"Found NAs in \"{Col.VALID}\" for race {race_no}:\n{df_na}")

        # --------------------------------------------------------------
        # Set up masks:
        mask_valid_time = df[time_placing_col].notna()
        mask_registered = df[Col.REGISTERED].eq(True)

        if fleet is FleetType.HANDICAP:
            mask_her = df[Col.NOMINAL_HER].fillna(False).astype(
                bool)
        else:
            # Set False for scratch results:
            mask_her = pd.Series(False, index=df.index)

        mask_scoring = mask_valid_time & ~mask_her & mask_registered

        # ==============================================================
        # Initialise:
        #df_races = pd.DataFrame(index=df_races.index)
        df[placing_col] = pd.Series(pd.NA,
                                                 index=df.index,
                                                 dtype="Int64")
        # max_penalty_pts is a Series!
        # df_races_placed[pts_col] = s_max_penalty_pts.astype("Float64")
        # Note: All values should be replaced by later code:
        df[pts_col] = pd.Series(pd.NA,
                                              index=df.index,
                                              dtype="Float64")
        df[rank_col] = pd.Series(pd.NA,
                                              index=df.index,
                                              dtype="Int64")

        # --------------------------------------------------------------
        # Unregistered
        df = RacePlacings._apply_unregistered_penalty(df, ~mask_registered, pts_col) # type: ignore
        # --------------------------------------------------------------
        # Scoring boats (VALID and not HER and REGISTERED)
        # Calc initial placings and raw points:
        df.loc[mask_scoring, placing_col] = (
            df.loc[mask_scoring] #
            .groupby(division_group_cols)[time_placing_col] #
            .rank(method="min").astype("Int64"))

        df.loc[mask_scoring, pts_col] = (
            df.loc[mask_scoring] #
            .groupby(division_group_cols)[time_placing_col] #
            .rank(method="average").astype(float))

        if fleet is FleetType.HANDICAP:
            df.loc[(mask_valid_time & mask_her & mask_registered), pts_col] = s_her_points

        # --------------------------------------------------------------
        # Apply scoring corrections due to scoring codes:
        # fleet_size = (
        #     df_races_placed.loc[
        #         df_races_placed[Col.DIVISION_TYPE].eq(Val.DIVISION_TYPE_FLEET), Col.GROUP_SIZE] #
        #     .iloc[0])
        df = RacePlacings._apply_scoring_code_points_adjustment(
            df, mask_scoring, fleet) # type: ignore

        # df_races_placed = RacePlacings._compute_race_points_adjustment_NEW(
        #     df_races_placed, mask_scoring, fleet, s_max_penalty_pts)

        # --------------------------------------------------------------

        # Only rank valid races. NO SCORING MASK HERE since pts_adjusted_col are correct.
        df[rank_col] = (
            df  #
            .groupby(division_group_cols)[pts_adjusted_col] #
            .rank(method="min").astype("Int64"))
        # --------------------------------------------------------------

        fixme('Move lag calcs to handicapping....')
        # Lag behind best yardstick or handicap elapsed time:
        # df_races.loc[mask_valid, time_lag_col] = (
        #     pd.to_timedelta( #
        #     df_races.loc[mask_valid, time_placing_col]
        #     - df_races.loc[mask_valid].groupby(group_cols)[time_placing_col].transform("min")
        #     , unit="s")
        # )

        # df_races = order_columns(df_races, race_cols_order)  # tidy
        df = order_columns(df,
                                        race_cols_order)  # tidy

        # ==============================================================
        if has_teams:
            # SCORE TEAMS.
            # A team less than the minimum size scores team_max_points for missing members.
            # This gives a team result but sums all the matching Teams. Not just the top x.

            # Teams compete in the whole fleet.  Divisions repeat the same boats.
            df_team_races_placed = (
                df[df[Col.DIVISION_TYPE].eq(Val.DIVISION_TYPE_FLEET)]
                .groupby(team_group_cols, sort=False, dropna=True)
                .apply(
                    lambda df: RacePlacings.team_race_points(
                        df,
                        team_size,
                        teams_max_points,
                        pts_adjusted_col,
                        pts_team_list_col,
                        pts_team_total_col,
                    ),
                    include_groups=False,
                )
                .reset_index()
            )

            # Copy across Col.RACE_NAME:
            df_team_races_placed = df_team_races_placed.merge(
                df[[Col.RACE_NO, Col.RACE_NAME]] # type: ignore 
                .drop_duplicates(Col.RACE_NO),
                on=Col.RACE_NO,
                how="left",
                validate="many_to_one",
            )

            df_team_races_placed[team_rank_col] = (
                df_team_races_placed
                .groupby(team_group_cols[:-1], sort=False)[pts_team_total_col] # drop slowest member(s) = Col.TEAM
                .rank(method="min")
                .astype(int)
            )
            # Points equals ranking for a Team (no adjustments required)
            df_team_races_placed[pts_team_placing_col] = df_team_races_placed[team_rank_col].astype("float64")
            df_team_races_placed[Col.FLEET] = fleet # for clearer diagnostics

            # logger.debug('TEAM: df_team_races_placed \t= \n%s', df_team_races_placed.to_string(max_rows=999, float_format=lambda x: f"{x:.3f}")) # yapf: disable

        else:
            df_team_races_placed = None

        # logger.debug('DIV. AFTER: df \t= \n%s', df.to_string(max_rows=100, float_format=lambda x: f"{x:.3f}")) # yapf: disable
        return df, df_team_races_placed
