# Copyright (c) 2025-2026 Neil Temperley
# SPDX-License-Identifier: MIT
# See the LICENSE file in the project root for full license text.
# https://github.com/neiltemperley/fair-sail-racing

from __future__ import annotations

import logging
import sys
from dataclasses import dataclass
from typing import TYPE_CHECKING

import pandas as pd
from fair_sail_racing.schema import Col, SemanticCol, canonical
from fair_sail_racing.utils import FleetType

from ..series.series_results import ProgressiveTeamScoreStep, ScoreResults
from .series_scorer import SeriesScorer

if TYPE_CHECKING:
    from fair_sail_racing.series import Series

# ##############################################################
logger = logging.getLogger(__name__)
handler = logging.StreamHandler(sys.stdout)
formatter_str: str = '%(levelname)-8s:%(filename)-15s:%(lineno)4d: %(funcName)-12s: %(message)s'
formatter = logging.Formatter(formatter_str)
handler.setFormatter(formatter)
logger.addHandler(handler)
#logger.setLevel(logging.ERROR)  # INFO, DEBUG, WARNING, ERROR
logger.setLevel(logging.DEBUG)  # INFO, DEBUG, WARNING, ERROR
# ##############################################################


@dataclass
class SeriesTeamScorer(SeriesScorer):
    """Does team scoring for n races of the series.
    Treats each team like a single boat, with discards etc.
    
    NOT NECESSARILY ALL RACES! This enables calculation of progressive scores;
    Score up to race n including discards.
    Create an instance for each type of fleet, e.g. FleetType.HANDICAP
    Stateless: does scoring calcs but doesn't store results.
    """

    def team_end_of_series_points(
        self,
        df_series_scored: pd.DataFrame,
        team_size: int,
        max_points: float,
        n_races: int,
        pts_for_scoring_col: Col,
        pts_team_list_col: Col | str,
        pts_team_eos_col: Col,
    ) -> pd.Series:
        """Calculates end of series point scores for each team.

        If a team has more members than n_min_team_size, the
        best n_min_team_size final, end of series scores are selected.

        If a team has fewer than n_min_team_size valid members, max_points
        per race is added for each missing member.

        :param team_size:  Number of team members contributing
            to the team score.
        :param max_points: Points allocated to missing team members.
        :param n_races: No of races in series after discards. 
        :param pts_for_scoring_col: member race result
        :param pts_team_list_col: Result.  List of final scores.
        :param pts_team_eos_col: Result.  Final team result for ranking.
        :returns: Series as basis of new team_races_placed dataframe

        """
        s_points_for_scoring: pd.Series = df_series_scored[
            pts_for_scoring_col]  # type: ignore

        selected = s_points_for_scoring.nsmallest(team_size).index

        df_selected = df_series_scored.loc[selected]

        ids: list[object] = df_selected[Col.ID].tolist()
        scores: list[float] = df_selected[pts_for_scoring_col].tolist()

        n_missing = team_size - len(scores)
        ids += [pd.NA] * n_missing
        scores += [max_points * n_races] * n_missing

        result = {
            Col.IDS_TEAM: ids,
            pts_team_list_col: scores,
            pts_team_eos_col: sum(scores),
        }
        # logger.debug('pd.DataFrame(result) \t= \n%s', pd.DataFrame(result).to_string(max_rows=14, float_format=lambda x: f"{x:.3f}")) # yapf: disable
        return pd.Series(result)

    def compute_end_of_series_scores(
        self,
        series: Series,
        df_series_scored: pd.DataFrame,
        n_races_net: int,
        max_points: float,
        team_size: int,
        fleet: FleetType,
    ) -> pd.DataFrame:
        """Calculates team result based on-end-of-series results for each
        member of the team, for the best N team members.
        If the team has less than N members, score for fill in members is
        minimum number_of_members times number of races.

        :param series: 
        :param df_races_for_team_scoring: 
        :param fleet: 
        :returns: 
        """
        df_series_scored = df_series_scored.copy()
        team_group_cols = [Col.TEAM_NAME]
        team_rank_col = canonical(SemanticCol.RANK_SERIES_TEAM_EOS, fleet)
        pts_col = canonical(SemanticCol.POINTS_SERIES_NET, fleet)
        pts_team_list_col = canonical(
            SemanticCol.POINTS_SERIES_TEAM_EOS_NET_LIST, fleet)
        pts_team_eos_col = canonical(SemanticCol.POINTS_SERIES_TEAM_EOS, fleet)

        # logger.debug('df_series_scored \t= \n%s', df_series_scored.to_string(max_rows=14, float_format=lambda x: f"{x:.3f}")) # yapf: disable

        df_team_series_placed = (
            df_series_scored  #
            .groupby(team_group_cols, sort=False, dropna=True)  #
            .apply(
                lambda df: self.team_end_of_series_points(
                    df,
                    team_size,
                    max_points,
                    n_races_net,
                    pts_col,
                    pts_team_list_col,
                    pts_team_eos_col,
                ),
                include_groups=False,
            ).reset_index())

        df_team_series_placed[team_rank_col] = (
            df_team_series_placed[pts_team_eos_col].rank(
                method="min").astype(int))

        # logger.debug('df_team_series_placed \t= \n%s', df_team_series_placed.to_string(max_rows=14, float_format=lambda x: f"{x:.3f}")) # yapf: disable
        return df_team_series_placed

    def compute_series_scores(
        self,
        series: Series,
        df_races_for_team_scoring: pd.DataFrame,
        fleet: FleetType,
        is_progressive_scores: bool = True,
    ) -> ScoreResults:
        """Calc series scores and progressive scores for scratch or handicap based on fleet.
        :param df_races_scoring: All race results with race placings and points.
        :param is_progressive_scores: True, do full progressive score calcs. False for debugging with less recomputes and printout.
        """
        logger.warning('FIXME: Remove or fix is_progressive_scores')
        if series.competitor_data.df_teams.empty:
            return None
        is_progressive_scores = True
        score_results = ScoreResults(fleet=fleet)
        df_races_for_team_scoring = df_races_for_team_scoring.sort_index()
        race_nos = df_races_for_team_scoring[Col.RACE_NO].unique()
        if not is_progressive_scores:
            race_nos = [race_nos[-1]]
        logger.debug(f'TEAMS: ================ fleet = {fleet} ================') # yapf: disable
        logger.debug(
            'TEAMS: ================================================================================'
        )
        for race_no in sorted(race_nos):
            # Slice up to and including this race
            df_n_races = pd.DataFrame(df_races_for_team_scoring[
                df_races_for_team_scoring[Col.RACE_NO] <= race_no]).copy()
            n_races = int(df_n_races[Col.RACE_NO].nunique())
            # Only fleet results:
            # df_n_races = df_n_races.loc[
            #     df_n_races[Col.DIVISION_TYPE].eq(Col.DIVISION_TYPE_FLEET)].copy()
            # Compute progressive scores for this slice
            score_result = self.compute_progressive_scores(
                n_races,
                self._n_team_discards(series, n_races),
                df_n_races,
                len(race_nos),
                fleet=fleet)
            score_results.add(score_result)
        return score_results

    def _n_team_discards(self, series: Series, n_races: int) -> int:
        """Calc total number of discards.
        Note: when ``fleet is FleetType.HANDICAP`` discards includes
        Handicap Establishment Races.
        :param series: 
        :param n_races: number of races
        :param fleet: SCRATCH or HANDICAP
        :returns: total number of discards

        """
        n_discards = series.team_settings.get_scratch_discards_allowed(
            race_count=n_races)
        # Note: This is meaningless for teams!...
        # n_discards = series.team_settings.get_handicap_discards_allowed(race_count=n_races)

        # if fleet is FleetType.HANDICAP:
        #     # logger.debug(f'n_races \t= {n_races}') # yapf: disable
        #     n_discards = series.team_settings.get_scratch_discards_allowed(
        #         race_count=n_races)
        # else:
        #     logger.warning('FIXME: WARNING: NO HANDICAPPING FOR RACE LEVEL TEAMS.')
        #     n_discards = series.team_settings.get_handicap_discards_allowed(
        #         race_count=n_races)

        return n_discards

    def compute_progressive_scores(
        self,
        n_races: int,
        n_discards: int,
        df_n_races: pd.DataFrame,
        n_total_races: int,  # don't delete!. Used when debug uncommented!
        fleet: FleetType,
        is_team_totals: bool = False,
    ) -> "ProgressiveTeamScoreStep":
        """Calcs scores after n_races of a series factoring in discards.
        Calc either scratch or handicap scores based on fleet.
        Since Handicap Establishment Races (HER) are given maximum points,
        they get discarded naturally without special treatment.
        Then does a count back score to break overall ties.
        Complies with RRS: A2.1, A8.1 and A8.2
        :param n_races: number of races in slice
        :param n_discards: total number of discards
        :param df_n_races: slice of N races or total.
        :param n_total_races: total races sailed (for debug printouts)
        :param is_team_totals: If True point scores based on team totals in a race, NOT team race positions.
        """
        # We add temporary data to this copy:
        df_team_races_scored = df_n_races.copy()
        team_group_cols = [Col.TEAM_NAME]
        # --------------------------------------------------------------
        # Canonical column names
        discard_col = canonical(SemanticCol.DISCARD_RACE_TEAM, fleet=fleet)
        # --------------------------------------------------------------
        # Choose scoring basis:
        if is_team_totals:
            # Points based on team totals in a race:
            points_col = canonical(SemanticCol.POINTS_RACE_TEAM_TOTAL,
                                   fleet=fleet)
            # Before discards:
            points_gross_col = canonical(
                SemanticCol.POINTS_SERIES_TEAM_TOTAL_GROSS, fleet=fleet)
            # After discards:
            points_net_col = canonical(
                SemanticCol.POINTS_SERIES_TEAM_TOTAL_NET, fleet=fleet)
            rank_col = canonical(SemanticCol.RANK_SERIES_TEAM_TOTAL, fleet=fleet)
        # --------------------------------------------------------------
        else:
            # Points based on team race placing NOT total team points in a race:
            points_col = canonical(SemanticCol.POINTS_RACE_TEAM_PLACING, fleet=fleet)
            points_gross_col = canonical(SemanticCol.POINTS_SERIES_TEAM_PLACING_GROSS,
                                         fleet=fleet)
            points_net_col = canonical(SemanticCol.POINTS_SERIES_TEAM_PLACING_NET,
                                       fleet=fleet)
            rank_col = canonical(SemanticCol.RANK_SERIES_TEAM_PLACING, fleet=fleet)

        # # Points based on team totals in a race:
        # points_team_total_col = canonical(SemanticCol.POINTS_RACE_TEAM_TOTAL,
        #                                   fleet=fleet)
        # # Before discards:
        # points_team_total_gross_col = canonical(
        #     SemanticCol.POINTS_SERIES_TEAM_TOTAL_GROSS, fleet=fleet)
        # # After discards:
        # points_team_total_net_col = canonical(
        #     SemanticCol.POINTS_SERIES_TEAM_TOTAL_NET, fleet=fleet)
        # # --------------------------------------------------------------
        # # Points based on team race placing NOT total team points in a race:
        # points_team_col = canonical(SemanticCol.POINTS_RACE_TEAM, fleet=fleet)
        # points_team_gross_col = canonical(SemanticCol.POINTS_SERIES_TEAM_GROSS,
        #                                   fleet=fleet)
        # points_team_net_col = canonical(SemanticCol.POINTS_SERIES_TEAM_NET,
        #                                 fleet=fleet)

        # --------------------------------------------------------------
        a81_tie_break_col = canonical(SemanticCol.A81_TIE_BREAK, fleet=fleet)
        a82_tie_break_col = canonical(SemanticCol.A82_TIE_BREAK, fleet=fleet)
        scores_all_gross_col = canonical(SemanticCol.SCORES_ALL_GROSS,
                                         fleet=fleet)
        scores_all_net_col = canonical(SemanticCol.SCORES_ALL_NET, fleet=fleet)

        # --------------------------------------------------------------
        # For a team discard candidates are everyone!
        mask_discard_candidates = pd.Series(True,
                                            index=df_team_races_scored.index)

        # Rank scores worst to best per team:
        df_team_races_scored[Col.DISCARD_ORDER] = (
            df_team_races_scored.groupby([Col.TEAM_NAME])[points_col]  #
            .rank(method="first", ascending=False))

        # Mark for discarding: Col.DISCARD_ORDER <= n_discards
        df_team_races_scored[discard_col] = False
        df_team_races_scored.loc[mask_discard_candidates, discard_col] = (
            df_team_races_scored.loc[mask_discard_candidates,
                                     Col.DISCARD_ORDER] <= n_discards)

        # # Visual debugging only:
        # df_team_races_scored_sorted = df_team_races_scored.sort_values(
        #     [Col.TEAM] + [points_col],
        #     ascending=[True] * len([Col.TEAM]) + [False],
        # )
        # logger.debug(f'race_count = {n_races}, n_discards = {n_discards}.')
        # logger.debug('df_team_races_scored_sorted \t= \n%s', df_team_races_scored_sorted.to_string(max_rows=100, float_format=lambda x: f"{x:.3f}")) # yapf: disable


        (ids, scores_all_gross, scores_all_net, a81_tie_break, a82_tie_break,
         points_total, points_net,
         total_points_idx) = self._create_tie_break_lists(
             df_team_races_scored, Col.TEAM_NAME, discard_col, points_col,
             team_group_cols)



        df_n_race_team_scores = pd.DataFrame({
            Col.TEAM_NAME: ids,
            scores_all_gross_col: scores_all_gross,
            points_gross_col: points_total,
            scores_all_net_col: scores_all_net,
            points_net_col: points_net,
            a81_tie_break_col: a81_tie_break,
            a82_tie_break_col: a82_tie_break,
        }) # yapf: disable

        df_n_race_team_scores = self._rank(n_races, df_n_race_team_scores,
                                           rank_col, points_net_col,
                                           a81_tie_break_col,
                                           a82_tie_break_col, [])

        # --------------------------------------------------------------
        # Print final slice:
        # if n_races == n_total_races:
        #     logger.debug(f'n_races = {n_races}; df_n_race_team_scores \t= \n%s', df_n_race_team_scores.to_string(max_rows=20, float_format=lambda x: f"{x:.3f}")) # yapf: disable
        # --------------------------------------------------------------

        pss = ProgressiveTeamScoreStep(fleet, n_races, df_n_race_team_scores,
                                       df_team_races_scored)
        return pss
