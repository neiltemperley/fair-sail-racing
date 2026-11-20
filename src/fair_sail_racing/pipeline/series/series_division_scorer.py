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
from fair_sail_racing.schema import Code, Col, SemanticCol, canonical
from fair_sail_racing.utils import FleetType

from ..series.series_results import ProgressiveDivisionScoreStep, ScoreResults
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
logger.setLevel(logging.ERROR)  # INFO, DEBUG, WARNING, ERROR
# logger.setLevel(logging.INFO)  # INFO, DEBUG, WARNING, ERROR
# ##############################################################


@dataclass
class SeriesDivisionScorer(SeriesScorer):
    """Does scoring for n races of the series.
    NOT NECESSARILY ALL RACES! This enables calculation of progressive scores;
    Score up to race n including discards.
    Create an instance for each type of fleet, e.g. FleetType.HANDICAP
    Stateless: does scoring calcs but doesn't store results.
    """

    def compute_series_scores(
        self,
        series: Series,
        df_races_scoring: pd.DataFrame,
        fleet: FleetType,
        is_progressive_scores: bool = True,
    ) -> ScoreResults:
        """Calc series scores and progressive scores for scratch or handicap based on fleet.
        :param df_races_scoring: All race results with race placings and points.
        :param is_progressive_scores: True, do full progressive score calcs. False for debugging with less recomputes and printout.
        """
        logger.warning('FIXME: What to do with is_progressive_scores')
        is_progressive_scores = True
        score_results = ScoreResults(fleet=fleet)
        df_races_scoring = df_races_scoring.sort_index()
        race_nos = df_races_scoring[Col.RACE_NO].unique()
        if not is_progressive_scores:
            race_nos = [race_nos[-1]]
        logger.debug(f'DIVISIONS: ================ fleet = {fleet} ================') # yapf: disable
        logger.debug(
            'DIVISIONS: ================================================================================'
        )
        for race_no in sorted(race_nos):
            # Slice up to and including this race
            df_n_races = pd.DataFrame(df_races_scoring[df_races_scoring[
                Col.RACE_NO] <= race_no]).copy()
            n_races = int(df_n_races[Col.RACE_NO].nunique())
            # Compute progressive scores for this slice
            score_result: ProgressiveDivisionScoreStep = self.compute_progressive_scores(
                n_races,
                self._n_division_discards(series, n_races, fleet),
                df_n_races,
                len(race_nos),
                fleet=fleet)
            score_results.add(score_result)
        return score_results

    def _n_division_discards(self, series: Series, n_races: int,
                             fleet: FleetType) -> int:
        """Calc total number of discards.
        Note: when ``fleet is FleetType.HANDICAP`` discards includes
        Handicap Establishment Races.
        :param series: 
        :param n_races: number of races
        :param fleet: SCRATCH or HANDICAP
        :returns: total number of discards

        """
        if fleet is FleetType.HANDICAP:
            n_discards, _ = series.handicap_settings.get_discards_allowed(
                race_count=n_races)
        else:
            n_discards = series.scratch_settings.get_discards_allowed(
                race_count=n_races)
        return n_discards

    def compute_progressive_scores(
        self,
        n_races: int,
        n_discards: int,
        df_n_races: pd.DataFrame,
        n_total_races: int,  # don't delete!
        fleet: FleetType,
    ) -> "ProgressiveDivisionScoreStep":
        """Calcs scores after n_races of a series factoring in discards.
        Calc either scratch or handicap scores based on fleet.
        Since Handicap Establishment Races (HER) are given maximum points,
        they get discarded naturally without special treatment.
        Then does a count back score to break overall ties.
        Complies with RRS: A2.1, A8.1 and A8.2
        :param n_races: number of races
        :param n_discards: total number of discards
        :param df_n_races: slice of N races or total.
        :param n_total_races: total races sailed (for debug printouts)
       """
        # We add temporary data to this copy:
        df_races_scored = df_n_races.copy()
        division_group_cols = [Col.ID, Col.DIVISION_TYPE, Col.DIVISION]

        # with pd.option_context("display.max_rows", None, "display.max_columns", None, "display.width", 0, "display.max_colwidth", None, "display.precision", 3, "display.expand_frame_repr", False): # yapf: disable
        #     logger.debug(f'df_n_races \t= \n{df_n_races}') # yapf: disable
        # --------------------------------------------------------------
        # # Total number of races in the series (constant for all)
        # n_races = int(df_races_scored[Col.RACE_NO].nunique())

        # if fleet is FleetType.HANDICAP:
        #     n_discards, _ = series.handicap_settings.get_discards_allowed(
        #         race_count=n_races)
        # else:
        #     n_discards = series.scratch_settings.get_discards_allowed(
        #         race_count=n_races)

        # --------------------------------------------------------------
        # Canonical column names
        discard_col = canonical(SemanticCol.DISCARD_RACE, fleet=fleet)
        points_col = canonical(SemanticCol.POINTS_RACE_ADJUSTED, fleet=fleet)
        points_total_col = canonical(SemanticCol.POINTS_SERIES_GROSS,
                                     fleet=fleet)
        points_net_col = canonical(SemanticCol.POINTS_SERIES_NET, fleet=fleet)
        a81_tie_break_col = canonical(SemanticCol.A81_TIE_BREAK, fleet=fleet)
        a82_tie_break_col = canonical(SemanticCol.A82_TIE_BREAK, fleet=fleet)
        scores_all_gross_col = canonical(SemanticCol.SCORES_ALL_GROSS,
                                         fleet=fleet)
        scores_all_net_col = canonical(SemanticCol.SCORES_ALL_NET, fleet=fleet)
        rank_col = canonical(SemanticCol.RANK_SERIES, fleet=fleet)

        # --------------------------------------------------------------
        # Compute discard order per competitor per division
        # Note: "Disqualified, Not Excludable"... cannot discard!
        mask_discard_candidates = (df_races_scored[Col.SCORING_CODE].ne(
            Code.DISQUALIFIED_NOT_EXCLUDABLE)
                                   | df_races_scored[Col.SCORING_CODE].isna())

        # Rank scores worst to best per competitor/division.
        # The highest ranked are the first to discard:
        df_races_scored[Col.DISCARD_ORDER] = (
            df_races_scored[mask_discard_candidates].groupby(division_group_cols)[
                points_col]  #
            .rank(method="first", ascending=False))

        logger.debug('df_races_scored \t= \n%s', df_races_scored.to_string(max_rows=14, float_format=lambda x: f"{x:.3f}")) # yapf: disable
        logger.debug(f'discard_col \t= \n{discard_col}') # yapf: disable
        # Mark discards: Col.DISCARD_ORDER <= n_discards
        df_races_scored[discard_col] = False
        df_races_scored.loc[mask_discard_candidates, discard_col] = (
            df_races_scored.loc[mask_discard_candidates,
                                Col.DISCARD_ORDER] <= n_discards)

        # # Visual debugging only:
        # df_races_scored_sorted = df_races_scored.sort_values(
        #      division_group_cols + [points_col],
        #      ascending=[True] * len(division_group_cols) + [False],
        # )
        # logger.info('df_races_scored_sorted \t= \n%s', df_races_scored_sorted.to_string(max_rows=30, float_format=lambda x: f"{x:.3f}")) # yapf: disable

        # ==============================================================
        (ids, scores_all_gross, scores_all_net, a81_tie_break, a82_tie_break,
         points_total, points_net, total_points_idx) = self._create_tie_break_lists(df_races_scored, Col.ID,
                                                                discard_col, points_col, division_group_cols)

        # --------------------------------------------------------------
        # So we can copy across some key values:
        fleet_by_group = (
            df_races_scored.groupby(division_group_cols)[Col.FLEET]  #
            .first())
        registered_by_group = (
            df_races_scored.groupby(division_group_cols)[Col.REGISTERED]  #
            .first())
        if Col.TEAM_NAME in df_races_scored.columns:
            team_by_group = (
                df_races_scored.groupby(division_group_cols)[Col.TEAM_NAME]  #
                .first())
        else:
            team_by_group = None
        # ==============================================================
        # logger.debug(f'n_races    \t= \n{n_races}')
        # logger.debug(f'n_discards \t= \n{n_discards}')
        # logger.debug(f'total_points  \t= \n{total_points }')
        # logger.debug(f'net_points    \t= \n{net_points}')

        # One row per competitor:
        df_n_race_division_scores = pd.DataFrame({
            Col.ID: total_points_idx.get_level_values(Col.ID), # ids,
            Col.REGISTERED: registered_by_group.reindex(total_points_idx).values,
            Col.DIVISION_TYPE: total_points_idx.get_level_values(Col.DIVISION_TYPE),
            Col.DIVISION: total_points_idx.get_level_values(Col.DIVISION),
            Col.FLEET: fleet_by_group.reindex(total_points_idx).values,
            # Need team for end-of-series scoring:
            #Col.TEAM_NAME: team_by_group.reindex(total_points_idx).values,
            scores_all_gross_col: scores_all_gross,
            points_total_col: points_total,
            scores_all_net_col: scores_all_net,
            points_net_col: points_net,
            a81_tie_break_col: a81_tie_break,
            a82_tie_break_col: a82_tie_break,
            # canonical(SemanticCol.A81_SAILBOARD_TIE_BREAK, fleet=fleet):
            #  [tuple(discarded_scores_best_to_worst.get(i, [])) for i in total_points.index],  # type: ignore
        }) # yapf: disable
        if team_by_group is not None:
            # We have teams, so provide team data for end-of-series scoring:
            df_n_race_division_scores[Col.TEAM_NAME] = team_by_group.reindex(total_points_idx).values

        # logger.info('df_n_race_division_scores \t= \n%s', df_n_race_division_scores.to_string(max_rows=50, float_format=lambda x: f"{x:.3f}")) # yapf: disable

        rank_group_cols = [Col.DIVISION_TYPE, Col.DIVISION]
        rank_sort_ascending = [True] * len(rank_group_cols)

        df_n_race_division_scores = self._rank(n_races, df_n_race_division_scores, rank_col,
                                      points_net_col, a81_tie_break_col, a82_tie_break_col, rank_group_cols,)

        # --------------------------------------------------------------
        # Sort for diagnostic viewing
        df_n_race_division_scores = df_n_race_division_scores.sort_values(
            by=[
                *rank_group_cols, points_net_col,
                a81_tie_break_col, a82_tie_break_col
            ],
            ascending=[*rank_sort_ascending, True, True, True]  # lowest points first
        )

        # Print final slice:
        # if n_races == n_total_races:
        #      logger.debug(f'df_n_race_division_scores.types \t= \n{df_n_race_division_scores.dtypes}')
        #      logger.debug(f'n_races = {n_races}; df_n_race_team_scores \t= \n%s', df_n_race_division_scores.to_string(max_rows=20, float_format=lambda x: f"{x:.3f}")) # yapf: disable

        pss = ProgressiveDivisionScoreStep(fleet, n_races, df_n_race_division_scores,
                                   df_races_scored)
        return pss
