from __future__ import annotations

import logging
import sys
from dataclasses import dataclass

import numpy as np
import pandas as pd
from fair_sail_racing.pipeline import scoring_codes_selection, SCORING_PENALTY_CODES
from fair_sail_racing.schema import Code, Col, SemanticCol, canonical
from fair_sail_racing.utils import FleetType, order_columns, race_cols_order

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
class RacePlacings:

    @staticmethod
    def team_race_point_scores(
        df_race_placed: pd.DataFrame,
        n_min_team_size: int,
        max_points: float,
        pts_adjusted_col: Col,
        team_pts_list_col: Col | str,
        team_pts_col: Col,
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
        :returns: Series as basis of new team_races_placed dataframe

        """
        s_points: pd.Series = df_race_placed[pts_adjusted_col]  # type: ignore
        selected = set(s_points.nsmallest(n_min_team_size).index)
        ids = [
            boat_id for index, boat_id in df_race_placed[Col.ID].items()
            if index in selected
        ]
        scores = [
            points for index, points in s_points.items() if index in selected
        ]
        n_missing = n_min_team_size - len(scores)
        ids += [pd.NA] * n_missing
        scores += [max_points] * n_missing
        return pd.Series({
            Col.IDS_TEAM: ids,
            team_pts_list_col: scores,
            team_pts_col: sum(scores),
        })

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
        A Redress RDG (``Col.SCORING_PENALTY_OR_REDRESS`` < 0) means a boat finished with a larger elapsed time
        ``Col.TIME_YARDSTICK`` than expected.  So in that case, for handicapping, we want to calculate a better estimate
        of ``Col.TIME_YARDSTICK`` to use to calculate handicap placing.

        NOTE: In contrast a Scoring Penalty SCP (``Col.SCORING_PENALTY_OR_REDRESS`` > 0) is a placing penalty and can be
        equally applied to handicap as to scratch.

        This method takes each boat's ``Col.POINTS_RACE_SCRATCH_ADJUSTED`` which is adjusted for Redress and converts
        this to an equivalent ``Col.TIME_YARDSTICK`` finishing time.

        We can only run this method AFTER the scratch placing step, then we can do the handicap calculation.

        This method is stable at fleet boundaries and vectorised.
        Note: With Divisions indexes of ``df_scratch_scoring`` and ``df_handicap_placing`` don't match!
        
        :param df_scratch_scoring: has all placing results.
        :param df_handicap_placing: No Placing data.  Ready for placing calcs.
        :returns: DataFrame with Col.TIME_YARDSTICK_HANDICAP valid for handicapping calcs, e.g. times with DSQ are now NA values.
        """
        # logger.debug('df_scratch_scoring \t= \n%s', df_scratch_scoring.to_string(max_rows=14, float_format=lambda x: f"{x:.3f}")) # yapf: disable

        # Change to MultiIndex so index match!
        idx_cols =[Col.RACE_NO, Col.ID]
        df_handicap_base = df_handicap_base.copy().set_index(idx_cols)
        df_scratch_scoring = df_scratch_scoring.copy().set_index(idx_cols)

        # Only all-of-fleet data. Don't need all other division info!
        mask_all = (
            (df_scratch_scoring[Col.DIVISION_TYPE] == Col.DIVISION_TYPE_FLEET)
            &  #
            (df_scratch_scoring[Col.DIVISION] == Col.DIVISION_VALUE_ALL))

        # logger.debug('mask_all \t= \n%s', mask_all.to_string(max_rows=120, float_format=lambda x: f"{x:.3f}")) # yapf: disable
        # logger.debug('df_scratch_scoring \t= \n%s', df_scratch_scoring.to_string(max_rows=120, float_format=lambda x: f"{x:.3f}")) # yapf: disable
        df_scratch_scoring = df_scratch_scoring.loc[mask_all].copy()
        # logger.debug('df_scratch_scoring.loc[mask_all] \t= \n%s', df_scratch_scoring.to_string(max_rows=140, float_format=lambda x: f"{x:.3f}")) # yapf: disable



        penalty_col = Col.SCORING_PENALTY_OR_REDRESS
        points_col = Col.POINTS_RACE_SCRATCH  # not adjusted!
        time_col = Col.TIME_PLACING_SCRATCH
        # --------------------------------------------------------------
        # with pd.option_context("display.max_rows", 20, "display.max_columns", None, "display.width", 0, "display.max_colwidth", None, "display.precision", 3, "display.expand_frame_repr", False): # yapf: disable
        #     logger.debug(f'df_scratch_scoring \t= \n{df_scratch_scoring}') # yapf: disable
        #     logger.debug(f'df_handicap_placing \t= \n{df_handicap_base}') # yapf: disable


        # Ensure output column exists:
        # df_handicap[Col.TIME_YARDSTICK_REDRESS] = df_handicap[
        #     Col.TIME_YARDSTICK]

        # Reference curve:
        df_ref = df_scratch_scoring.sort_values(points_col)

        x_ref = df_ref[points_col].to_numpy(float)
        t_ref = df_ref[time_col].to_numpy(float)

        # Initialise:
        df_scratch_scoring[Col.TIME_YARDSTICK_HANDICAP_POST_REDRESS] = df_scratch_scoring[time_col]

        # Reference curve (yardstick):
        df_ref = df_scratch_scoring.sort_values(points_col)
        x_ref = df_ref[points_col].to_numpy(float)
        t_ref = df_ref[time_col].to_numpy(float)

        # RDG mask ----
        mask = df_scratch_scoring[penalty_col] < 0
        # if not mask.any():
        #     return df_handicap

        x = df_scratch_scoring.loc[mask, points_col].to_numpy(float)

        # CLAMP (important for scoring stability)
        x = np.clip(x, x_ref[0], x_ref[-1])

        # Interval search:
        j = np.searchsorted(x_ref, x, side="right")
        i = np.clip(j - 1, 0, len(x_ref) - 2)
        j = i + 1

        x0 = x_ref[i]
        x1 = x_ref[j]
        t0 = t_ref[i]
        t1 = t_ref[j]

        denom = (x1 - x0)
        denom = np.where(denom == 0, 1.0, denom)
        slope = (x - x0) / denom
        time_yardstick_corrected = t0 + slope * (t1 - t0)

        df_scratch_scoring.loc[
            mask, Col.TIME_YARDSTICK_HANDICAP_POST_REDRESS] = time_yardstick_corrected

        logger.warning('FIXME: Col.TIME_YARDSTICK_HANDICAP_POST_REDRESS before join. Check indexes...')
        logger.debug('df_handicap_base \t= \n%s', df_handicap_base.to_string(max_rows=60, float_format=lambda x: f"{x:.3f}")) # yapf: disable
        logger.debug('df_scratch_scoring \t= \n%s', df_scratch_scoring.to_string(max_rows=60, float_format=lambda x: f"{x:.3f}")) # yapf: disable


        df_handicap_base = df_handicap_base.join(
            df_scratch_scoring[Col.TIME_YARDSTICK_HANDICAP_POST_REDRESS], how="left")

        logger.debug('BEFORE: df_handicap_base \t= \n%s', df_handicap_base.to_string(max_rows=14, float_format=lambda x: f"{x:.3f}")) # yapf: disable

        # Correct Col.TIME_YARDSTICK_HANDICAP
        # Time used for handicap placing including redress time correction
        # This = np.nan in rare case of not valid, e.g. with DSQ:
        df_handicap_base[Col.TIME_YARDSTICK_HANDICAP_POST_REDRESS] = (
            df_handicap_base[Col.TIME_YARDSTICK_HANDICAP_POST_REDRESS]
            .where(
                df_handicap_base[Col.SCORING_CODE].isin(SCORING_PENALTY_CODES)
                | df_handicap_base[Col.SCORING_CODE].isna()
            )
        )

        # Revert MultiIndex to columns:
        df_handicap_base = df_handicap_base.reset_index()

        # with pd.option_context("display.max_rows", None, "display.max_columns", None, "display.width", 0, "display.max_colwidth", None, "display.precision", 3, "display.expand_frame_repr", False): # yapf: disable
        #     logger.debug(f'df_scratch_scoring \t= \n{df_scratch_scoring}') # yapf: disable
        #     logger.debug(f'df_handicap_placing \t= \n{df_handicap_base}') # yapf: disable
        logger.debug('AFTER: df_handicap_base \t= \n%s', df_handicap_base.to_string(max_rows=14, float_format=lambda x: f"{x:.3f}")) # yapf: disable

        return df_handicap_base

    @staticmethod
    def _compute_race_points_adjustment(
        df: pd.DataFrame,
        mask_scoring: pd.Series,
        fleet: FleetType,
        max_penalty: int,
    ) -> pd.DataFrame:
        """Applies a points adjustment as a penalty or benefit.
        Values are clamped between 0 and max_penalty.

        :param df: 
        :param mask_scoring: valid for scoring alteration
        :param fleet: scratch or handicap
        :param max_penalty: penalty to apply.
        :returns: df adjusted.

        """
        # with pd.option_context("display.max_rows", None, "display.max_columns", None, "display.width", 0, "display.max_colwidth", None, "display.precision", 3, "display.expand_frame_repr", False): # yapf: disable
        #     logger.debug(f'BEFORE: df \t= \n{df}') # yapf: disable
        #     logger.debug(f'mask_scoring \t= \n{mask_scoring}') # yapf: disable
        pts_col = canonical(SemanticCol.POINTS_RACE, fleet)
        pts_adjusted_col = canonical(SemanticCol.POINTS_RACE_ADJUSTED, fleet)

        scs = scoring_codes_selection(is_points_adjustment=True)

        # Initialise
        df[pts_adjusted_col] = df[pts_col]

        # A points adjustment only applies to scratch results.
        # A handicap adjustment pts only applies to codes other than Code.REDRESS
        # which is transferred to an equivalent time elsewhere.

        mask = df[Col.SCORING_CODE].isin(scs) & mask_scoring
        if fleet is FleetType.HANDICAP:
            mask = (mask & df[Col.SCORING_CODE].ne(Code.REDRESS))
            # logger.debug(f'df[pts_col] \t= \n{pd.DataFrame(df[pts_col])}') # yapf: disable

        df.loc[mask, pts_adjusted_col] = (
            df.loc[mask, pts_col] +
            df.loc[mask, Col.SCORING_PENALTY_OR_REDRESS])

        # Clamp to [0, max_penalty]
        df[pts_adjusted_col] = df[pts_adjusted_col].clip(
            lower=0,
            upper=max_penalty,
        )
        # with pd.option_context("display.max_rows", None, "display.max_columns", None, "display.width", 0, "display.max_colwidth", None, "display.precision", 3, "display.expand_frame_repr", False): # yapf: disable
        #     logger.debug(f'AFTER: df \t= \n{df}') # yapf: disable
        return df

    @staticmethod
    def compute_race_placings_and_rank(
        df_races_placings_core: pd.DataFrame,
        fleet: FleetType,
    ) -> tuple[pd.DataFrame, pd.DataFrame]:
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

        :param df_races_placings_core: long format (many rows) for all division types
        :return: tuple DataFrames: (Long DataFrame matching shape of df_races with placings and points, and
        Long DataFrame of team race results only.)
        
        """
        df_races_placed = df_races_placings_core.copy()
        df_races_placed[Col.FLEET] = fleet  # for diagnostic safety
        division_group_cols = [Col.RACE_NO, Col.DIVISION_TYPE, Col.DIVISION]
        team_group_cols = [Col.RACE_NO, Col.DIVISION_TYPE, Col.DIVISION, Col.TEAM]

        fleet_size = df_races_placed[Col.GROUP_SIZE]
        max_penalty_pts = fleet_size + 1
        her_points = fleet_size

        # Column setup
        time_placing_col = canonical(SemanticCol.TIME_PLACING, fleet)
        placing_col = canonical(SemanticCol.PLACE_RACE, fleet)
        pts_col = canonical(SemanticCol.POINTS_RACE, fleet)
        pts_adjusted_col = canonical(SemanticCol.POINTS_RACE_ADJUSTED, fleet)
        team_pts_list_col = canonical(SemanticCol.POINTS_RACE_TEAM_LIST, fleet)
        team_pts_col = canonical(SemanticCol.POINTS_RACE_TEAM, fleet)
        rank_col = canonical(SemanticCol.RANK_RACE, fleet)
        team_rank_col = canonical(SemanticCol.RANK_RACE_TEAM, fleet)

        # --------------------------------------------------------------
        # --- Flag NA issues ---
        # mask_na = df_races[Col.VALID].isna()
        # for race_no, df_na in df_races.loc[mask_na].groupby(Col.RACE_NO):
        #     with pd.option_context("display.max_rows", 10, "display.max_columns", None, "display.width", 0, "display.max_colwidth", None, "display.precision", 3, "display.expand_frame_repr", False): # yapf: disable
        #         logger.warning(f"Found NAs in \"{Col.VALID}\" for race {race_no}:\n{df_na}")

        # --------------------------------------------------------------
        # Set up masks:
        mask_valid = df_races_placed[time_placing_col].notna()
        mask_registered = df_races_placed[Col.REGISTERED] == True

        if fleet is FleetType.HANDICAP:
            mask_her = df_races_placed[Col.NOMINAL_HER].fillna(False).astype(
                bool)
        else:
            # Set False for scratch results:
            mask_her = pd.Series(False, index=df_races_placed.index)

        mask_scoring = mask_valid & ~mask_her & mask_registered

        # ==============================================================
        # Initialise:
        #df_races = pd.DataFrame(index=df_races.index)
        df_races_placed[placing_col] = pd.Series(pd.NA,
                                                 index=df_races_placed.index,
                                                 dtype="Int64")
        # max_penalty_pts is a Series!
        df_races_placed[pts_col] = max_penalty_pts.astype("Float64")
        df_races_placed[rank_col] = pd.Series(pd.NA,
                                              index=df_races_placed.index,
                                              dtype="Int64")

        # --------------------------------------------------------------
        # Scoring boats (VALID and not HER and REGISTERED)
        df_races_placed.loc[mask_scoring,
                            placing_col] = (df_races_placed.loc[mask_scoring].
                                            groupby(division_group_cols)[time_placing_col].rank(
                                                method="min").astype("Int64"))

        df_races_placed.loc[mask_scoring,
                            pts_col] = (df_races_placed.loc[mask_scoring].
                                        groupby(division_group_cols)[time_placing_col].rank(
                                            method="average").astype(float))

        # with pd.option_context("display.max_rows", 20, "display.max_columns", None, "display.width", 0, "display.max_colwidth", None, "display.precision", 3, "display.expand_frame_repr", False): # yapf: disable
        #     logger.debug(f'df_races_placed \t= \n{df_races_placed}') # yapf: disable


        if fleet is FleetType.HANDICAP:
            df_races_placed.loc[(mask_valid & mask_her & mask_registered), pts_col] = her_points

        # --- Apply scoring corrections ---
        df_races_placed = RacePlacings._compute_race_points_adjustment(
            df_races_placed, mask_scoring, fleet, max_penalty_pts)

        # --------------------------------------------------------------

        # Only rank valid races. NO SCORING MASK HERE since pts_adjusted_col are correct.
        df_races_placed[rank_col] = (
            df_races_placed  #
            .groupby(division_group_cols)
            [pts_adjusted_col].rank(method="min").astype("Int64"))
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
        df_races_placed = order_columns(df_races_placed,
                                        race_cols_order)  # tidy


        # ==============================================================
        # SCORE TEAMS.
        # A team less than the minimum size scores max_points for missing members.
        # This gives a team result but sums all the matching Teams. Not just the top x.

        logger.warning('####### FIXME: UNFINISHED. TIDY TEAMS!!!!!!!!!')
        n_min_team_size = 4
        max_points = 10         # max points last place (not penalty).

        df_team_races_placed = (
            df_races_placed
            .groupby(team_group_cols, sort=False)
            .apply(
                lambda df: RacePlacings.team_race_point_scores(
                    df,
                    n_min_team_size,
                    max_points,
                    pts_adjusted_col,
                    team_pts_list_col,
                    team_pts_col,
                ),
                include_groups=False,
            )
            .reset_index()
        )

        df_team_races_placed[team_rank_col] = (
            df_team_races_placed
            .groupby(Col.RACE_NO, sort=False)[team_pts_col]
            .rank(method="min")
            .astype(int)
        )

        # logger.debug('df_team_races_placed \t= \n%s', df_team_races_placed.to_string(max_rows=14, float_format=lambda x: f"{x:.3f}")) # yapf: disable
        logger.warning('FIXME: Need to add Col.RACE_NAME!!!!!!')
        # logger.debug('df_team_races_placed \t= \n%s', df_team_races_placed.to_string(max_rows=14, float_format=lambda x: f"{x:.3f}")) # yapf: disable

        # # Copy across Col.RACE_NAME to df_team_races_placed
        # s_race_name = (
        #     df_races_placed
        #     .drop_duplicates(Col.RACE_NO)
        #     .set_index(Col.RACE_NO)[Col.RACE_NAME]
        # )
        # df_team_races_placed[Col.RACE_NAME] = (df_team_races_placed[Col.RACE_NO].map(s_race_name))

        df_team_races_placed[Col.FLEET] = fleet # for safer diagnostics
        # ==============================================================

        # logger.debug('df_races_placed \t= \n%s', df_races_placed.to_string(max_rows=999, float_format=lambda x: f"{x:.3f}")) # yapf: disable
        # logger.debug('df_team_races_placed \t= \n%s', df_team_races_placed.to_string(max_rows=999, float_format=lambda x: f"{x:.3f}")) # yapf: disable

        return df_races_placed, df_team_races_placed
