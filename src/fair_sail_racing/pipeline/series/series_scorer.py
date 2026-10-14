from __future__ import annotations

import logging
import sys
from dataclasses import dataclass
from typing import TYPE_CHECKING

import pandas as pd
from fair_sail_racing.schema import Code, Col, SemanticCol, canonical
from fair_sail_racing.utils import FleetType

from ..series.series_results import (ProgressiveDivisionScoreStep,
                                     ProgressiveTeamScoreStep, ScoreResults)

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
logger.setLevel(logging.INFO)  # INFO, DEBUG, WARNING, ERROR
# ##############################################################


@dataclass
class SeriesScorer:
    """Does scoring for n races of the series.
    NOT NECESSARILY ALL RACES! This enables calculation of progressive scores;
    Score up to race n including discards.
    Create an instance for each type of fleet, e.g. FleetType.HANDICAP
    Stateless: does scoring calcs but doesn't store results.
    """

    def _create_tie_break_lists(
        self,
        df_races_scored: pd.DataFrame,
        id_col: Col,
        discard_col: Col,
        points_col: Col,
        group_cols: list[Col],
    ) -> tuple[pd.Index, list, list, list, list, pd.Series, pd.Series,
               pd.Index]:
        """Calcs gross and net totals and tie break lists.
        Gross results have no discards.
        Used by Division and Team scoring.

        :param df_races_scored: division or team scored.
        :param id_col: 
        :param discard_col: 
        :param points_col: 
        :param group_cols:      # grouping cols for scoring and sorting, e.g. [Col.ID, Col.DIVISION_TYPE, Col.DIVISION]
        :returns: tuple of results.

        """
        # Used for pandas sorting
        group_sort_ascending = [True] * len(group_cols)

        # Tie-break lists as pd.Series
        s_kept_scores_best_to_worst = (
            df_races_scored[                   # pyright: ignore 
                ~df_races_scored[discard_col]] #
            .sort_values(
                by=[*group_cols, points_col, Col.RACE_NO],
                ascending=[*group_sort_ascending, True, True]) #
            .groupby(group_cols)[points_col] # 
            .agg(lambda s: list(map(float, s)))
        )                           # yapf: disable

        s_discarded_scores_best_to_worst = (
            df_races_scored[
                df_races_scored[discard_col]] #
            .sort_values(                          # type: ignore
                    by=[*group_cols, points_col, Col.RACE_NO], # 
                    ascending=[*group_sort_ascending, True, True]) #
            .groupby(group_cols)[points_col] #
            .agg(lambda s: list(map(float, s))) # lambda cleans "Float64" from debug printouts
        )  # yapf: disable


        # This list includes excluded and discarded races!
        s_all_scores_last_to_first = (
            df_races_scored
            .sort_values(  # type: ignore
                by=[*group_cols, Col.RACE_NO, points_col],
                ascending=[*group_sort_ascending, False, True]) # False on Col.RACE_NO
            .groupby(group_cols)[points_col] #
            .agg(lambda s: list(map(float, s)))  # lambda cleans "Float64" from debug printouts
        ) # yapf: disable

        # --------------------------------------------------------------
        # All scores no discards:
        all_scores_gross = (
            df_races_scored
            .sort_values( # Sort for readability
                by=[*group_cols, Col.RACE_NO, points_col],
                ascending=[*group_sort_ascending, True, True])
            .groupby(group_cols)[points_col]
            .agg(lambda s: list(map(float, s)) # clean the "Float64" annotation from debug printouts.
                 )
        ) # yapf: disable

        # All scores with discards:
        all_scores_net = (
            df_races_scored[
                ~df_races_scored[discard_col]]
            .sort_values(  # type: ignore
                by=[*group_cols, Col.RACE_NO, points_col],
                ascending=[*group_sort_ascending, True, True])
            .groupby(group_cols)[points_col]
            .agg(lambda s: list(map(float, s)) # clean the "Float64" annotation from debug printouts.
                 )
        ) # yapf: disable

        # ==============================================================
        # Total and net points
        # With discards:
        s_points_gross = df_races_scored.groupby(group_cols)[points_col].sum()
        # Without discards:
        s_points_net = (df_races_scored[
            ~df_races_scored[discard_col]]
                      .groupby(group_cols)[points_col]
                      .sum().reindex(s_points_gross.index)) # yapf: disable

        # --------------------------------------------------------------
        # Create tie-break lists:
        scores_all_gross = [
            tuple(all_scores_gross.get(i, [])) for i in s_points_gross.index]  # type: ignore yapf: disable
        scores_all_net = [tuple(all_scores_net.get(i, [])) for i in s_points_gross.index]  # type: ignore yapf: disable
        a81_tie_break = [
            tuple(s_kept_scores_best_to_worst.get(i, []))  # type: ignore 
            for i in s_points_gross.index] # yapf: disable
        a82_tie_break = [
            tuple(s_all_scores_last_to_first.get(i, []))  # type: ignore 
            for i in s_points_gross.index] # yapf: disable
        points_total_gross = s_points_gross.values
        points_total_net = s_points_net.values
        ids = s_points_gross.index.get_level_values(id_col)

        # --------------------------------------------------------------
        # logger.debug(f'ids \t= \n{ids}') # yapf: disable
        # logger.debug(f'total_points  \t= \n{total_points}')
        # logger.debug(f'net_points    \t= \n{net_points}')
        # logger.debug(f'total_points.index \t= \n{total_points.index}') # yapf: disable
        # --------------------------------------------------------------

        # total_points.index is used to extract data in main dataframe.
        return (
            ids,
            scores_all_gross,
            scores_all_net,
            a81_tie_break,
            a82_tie_break,
            points_total_gross,
            points_total_net,
            s_points_gross.index,
        )  # type: ignore

    def _rank(
        self,
        n_races: int,
        df_n_race_scores: pd.DataFrame,
        rank_col: Col,
        points_net_col: Col,
        a81_tie_break_col: Col,
        a82_tie_break_col: Col,
        rank_group_cols: list[Col],
    ) -> pd.DataFrame:
        """Returns ``df_n_race_scores`` with correct series ranking added
        factoring in tie breaking.
        Used by Division and Team scoring.
        :param n_races: 
        :param df_n_race_scores: input/output dataframe.
        :param rank_col: result column
        :param points_net_col: 
        :param a81_tie_break_col: 
        :param a82_tie_break_col: 
        :param group_cols: = [Col.DIVISION_TYPE, Col.DIVISION]
        :returns: modified df_n_race_scores
        """
        rank_group_sort_ascending = [True] * len(rank_group_cols)

        # Debug column:
        df_n_race_scores["_discarded_count"] = (
            n_races - df_n_race_scores[a81_tie_break_col].apply(len))

        # Rank by net points + tie-breaks
        # rank_group_cols = [Col.DIVISION_TYPE, Col.DIVISION]
        df_n_race_scores = (df_n_race_scores.sort_values(
            by=[points_net_col, a81_tie_break_col, a82_tie_break_col]))

        # Create a tmp complete tuple that when sorted/ranked gives correct rank.
        tie_break_col = "_combined_tie_break_keys"
        df_n_race_scores[tie_break_col] = (list(
            zip(df_n_race_scores[points_net_col],
                df_n_race_scores[a81_tie_break_col],
                df_n_race_scores[a82_tie_break_col])))

        # NOTE: This breaks on any pd.NA or NaN in tuples.
        #   May break on empty tuples too??.  They must all be float("inf") instead!
        # Get rank from tuple:
        logger.debug(f'Races: {n_races}: df_n_race_scores \t= \n%s', df_n_race_scores.to_string(max_rows=14, float_format=lambda x: f"{x:.3f}")) # yapf: disable
        if rank_group_cols:
            df_n_race_scores[rank_col] = (
                df_n_race_scores.groupby(rank_group_cols,
                                         sort=False)[tie_break_col]  #
                .rank(method="min").astype("Int64"))  # .astype(int))
        else:
            df_n_race_scores[rank_col] = (
                df_n_race_scores[tie_break_col]  # 
                .rank(method="min").astype("Int64")
            )  # .astype(int)).astype(int))

        # Sort for diagnostic viewing
        df_n_race_scores = df_n_race_scores.sort_values(
            by=[
                *rank_group_cols, points_net_col, a81_tie_break_col,
                a82_tie_break_col
            ],
            ascending=[*rank_group_sort_ascending, True, True,
                       True]  # lowest points first
        )
        # if n_races == 7:
        #     logger.debug(f'n_races         \t= {n_races}') # yapf: disable
        #     logger.debug(f'rank_group_cols \t= {rank_group_cols}') # yapf: disable
        #     logger.debug('df_n_race_scores \t= \n%s', df_n_race_scores.to_string(max_rows=20, float_format=lambda x: f"{x:.3f}")) # yapf: disable

        return df_n_race_scores
