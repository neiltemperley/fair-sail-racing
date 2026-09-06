from __future__ import annotations

import logging
import sys
from dataclasses import dataclass
from typing import TYPE_CHECKING

import pandas as pd
from fair_sail_racing.schema import Code, Col, SemanticCol, canonical
from fair_sail_racing.utils import FleetType

from ..scoring.series_results import ProgressiveDivisionScoreStep, ProgressiveTeamScoreStep, ScoreResults

if TYPE_CHECKING:
    from fair_sail_racing.series import Series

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
class SeriesScorer:
    """Does scoring for n races of the series.
    NOT NECESSARILY ALL RACES! This enables calculation of progressive scores;
    Score up to race n including discards.
    Create an instance for each type of fleet, e.g. FleetType.HANDICAP
    Stateless: does scoring calcs but doesn't store results.
    """
    # def compute_series_scores(
    #     self,
    #     series: Series,
    #     df_races_scoring: pd.DataFrame,
    #     fleet: FleetType,
    #     is_progressive_scores: bool = True,
    # ) -> ScoreResults:
    #     """Calc series scores and progressive scores for scratch or handicap based on fleet.
    #     :param df_races_scoring: All race results with race placings and points.
    #     :param is_progressive_scores: True, do full progressive score calcs. False for debugging with less recomputes and printout.
    #     """
    #     logger.warning('FIXME: What to do with is_progressive_scores')
    #     is_progressive_scores = True
    #     score_results = ScoreResults(fleet=fleet)
    #     df_races_scoring = df_races_scoring.sort_index()

    #     if is_progressive_scores:
    #         race_nos = df_races_scoring[Col.RACE_NO].unique()
    #         logger.debug(f'DIVISIONS: ================ fleet = {fleet} ================') # yapf: disable
    #         logger.debug(
    #             'DIVISIONS: ================================================================================'
    #         )
    #         for race_no in sorted(race_nos):
    #             # Slice up to and including this race
    #             df_n_races = pd.DataFrame(df_races_scoring[df_races_scoring[
    #                 Col.RACE_NO] <= race_no]).copy()
    #             n_races = int(df_n_races[Col.RACE_NO].nunique())
    #             # Compute progressive scores for this slice
    #             score_result: ProgressiveScoreStep = self.compute_progressive_scores_divisions(
    #                 n_races,
    #                 self._n_division_discards(series, n_races, fleet),
    #                 df_n_races,
    #                 fleet=fleet)
    #             score_results.add(score_result)
    #         logger.debug(f'TEAM: ================ fleet = {fleet} ================') # yapf: disable
    #         logger.debug(
    #             'TEAM: ================================================================================'
    #         )
    #         logger.debug(
    #             f'################################################################################'
    #         )
    #         # Teams:
    #         for race_no in sorted(race_nos):
    #             # Slice up to and including this race
    #             df_n_races = pd.DataFrame(df_races_scoring[df_races_scoring[
    #                 Col.RACE_NO] <= race_no]).copy()
    #             n_races = int(df_n_races[Col.RACE_NO].nunique())
    #             # Compute progressive scores for this slice
    #             score_result = self.compute_progressive_scores_team(
    #                 n_races,
    #                 self._n_team_discards(series, n_races, fleet),
    #                 df_n_races,
    #                 fleet=fleet)
    #             logger.warning('FIXME: Save results')
    #             # score_results.add(score_result)
    #     return score_results

    # def _n_division_discards(self, series: Series, n_races: int,
    #                          fleet: FleetType) -> int:
    #     """Calc total number of discards.
    #     Note: when ``fleet is FleetType.HANDICAP`` discards includes
    #     Handicap Establishment Races.
    #     :param series:
    #     :param n_races: number of races
    #     :param fleet: SCRATCH or HANDICAP
    #     :returns: total number of discards

    #     """
    #     if fleet is FleetType.HANDICAP:
    #         n_discards, _ = series.handicap_settings.get_discards_allowed(
    #             race_count=n_races)
    #     else:
    #         n_discards = series.scratch_settings.get_discards_allowed(
    #             race_count=n_races)
    #     return n_discards

    # def _n_team_discards(self, series: Series, n_races: int,
    #                      fleet: FleetType) -> int:
    #     """Calc total number of discards.
    #     Note: when ``fleet is FleetType.HANDICAP`` discards includes
    #     Handicap Establishment Races.
    #     :param series:
    #     :param n_races: number of races
    #     :param fleet: SCRATCH or HANDICAP
    #     :returns: total number of discards

    #     """
    #     if fleet is FleetType.HANDICAP:
    #         n_discards, _ = series.handicap_settings.get_discards_allowed(
    #             race_count=n_races)
    #     else:
    #         n_discards = series.scratch_settings.get_discards_allowed(
    #             race_count=n_races)
    #     logger.warning('FIXME: Get team discards!')
    #     return n_discards

    @classmethod
    def clean_tuple_fixed_DEPRECATED(cls, values, width: int = 2):
        """Maybe not needed.
        Ranking

        :param cls:
        :param values:
        :param width:
        :returns:

        """
        if not values:
            return (float("inf"), ) * width
        cleaned = []
        for v in values:
            cleaned.append(float("inf") if pd.isna(v) else v)
            # pad or truncate to fixed width
            cleaned = cleaned[:width]
            cleaned += [float("inf")] * (width - len(cleaned))
        return tuple(cleaned)

    # def compute_progressive_scores_divisions_OLD(
    #     self,
    #     n_races: int,
    #     n_discards: int,
    #     df_n_races: pd.DataFrame,
    #     fleet: FleetType,
    # ) -> "ProgressiveScoreStep":
    #     """Calcs scores after n_races of a series factoring in discards.
    #     Calc either scratch or handicap scores based on fleet.
    #     Since Handicap Establishment Races (HER) are given maximum points,
    #     they get discarded naturally without special treatment.
    #     Then does a count back score to break overall ties.
    #     Complies with RRS: A2.1, A8.1 and A8.2
    #     :param n_races: number of races
    #     :param n_discards: total number of discards
    #     :param df_n_races: slice of N races or total.
    #     """
    #     # We add temporary data to this copy:
    #     df_races_scored = df_n_races.copy()
    #     team_group_cols = [Col.ID, Col.DIVISION_TYPE, Col.DIVISION]

    #     # with pd.option_context("display.max_rows", None, "display.max_columns", None, "display.width", 0, "display.max_colwidth", None, "display.precision", 3, "display.expand_frame_repr", False): # yapf: disable
    #     #     logger.debug(f'df_n_races \t= \n{df_n_races}') # yapf: disable
    #     # --------------------------------------------------------------
    #     # # Total number of races in the series (constant for all)
    #     # n_races = int(df_races_scored[Col.RACE_NO].nunique())

    #     # if fleet is FleetType.HANDICAP:
    #     #     n_discards, _ = series.handicap_settings.get_discards_allowed(
    #     #         race_count=n_races)
    #     # else:
    #     #     n_discards = series.scratch_settings.get_discards_allowed(
    #     #         race_count=n_races)

    #     # --------------------------------------------------------------
    #     # Canonical column names
    #     discard_col = canonical(SemanticCol.DISCARD_RACE, fleet=fleet)
    #     points_col = canonical(SemanticCol.POINTS_RACE_ADJUSTED, fleet=fleet)
    #     team_points_col = canonical(SemanticCol.POINTS_RACE_TEAM, fleet=fleet)
    #     points_total_col = canonical(SemanticCol.POINTS_SERIES_TOTAL,
    #                                  fleet=fleet)
    #     points_net_col = canonical(SemanticCol.POINTS_SERIES_NET, fleet=fleet)
    #     a81_tie_break_col = canonical(SemanticCol.A81_TIE_BREAK, fleet=fleet)
    #     a82_tie_break_col = canonical(SemanticCol.A82_TIE_BREAK, fleet=fleet)
    #     scores_all_gross_col = canonical(SemanticCol.SCORES_ALL_GROSS,
    #                                      fleet=fleet)
    #     scores_all_net_col = canonical(SemanticCol.SCORES_ALL_NET, fleet=fleet)
    #     rank_col = canonical(SemanticCol.RANK_SERIES, fleet=fleet)

    #     # --------------------------------------------------------------
    #     # Compute discard order per competitor per division
    #     # Note: "Disqualified, Not Excludable"... cannot discard!
    #     mask_discard_candidates = (df_races_scored[Col.SCORING_CODE].ne(
    #         Code.DISQUALIFIED_NOT_EXCLUDABLE)
    #                                | df_races_scored[Col.SCORING_CODE].isna())

    #     # Rank scores descending per competitor/division
    #     df_races_scored["_point_rank"] = (
    #         df_races_scored[mask_discard_candidates].groupby(team_group_cols)[
    #             points_col]  #
    #         .rank(method="first", ascending=False))

    #     # Mark discard: points_rank <= n_discards
    #     df_races_scored[discard_col] = False
    #     df_races_scored.loc[mask_discard_candidates, discard_col] = (
    #         df_races_scored.loc[mask_discard_candidates,
    #                             "_point_rank"] <= n_discards)

    #     # ==============================================================
    #     # Tie-break lists as pd.Series
    #     s_kept_scores_best_to_worst = (
    #         df_races_scored[~df_races_scored[discard_col]].
    #         sort_values(  # type: ignore
    #             by=[
    #                 Col.ID, Col.DIVISION_TYPE, Col.DIVISION, points_col,
    #                 Col.RACE_NO
    #             ],
    #             ascending=[True, True, True, True, True]).groupby(
    #                 team_group_cols)[points_col].agg(lambda s: list(map(float, s))))

    #     s_discarded_scores_best_to_worst = (
    #         df_races_scored[
    #             df_races_scored[discard_col]].sort_values(  # type: ignore
    #                 by=[
    #                     Col.ID, Col.DIVISION_TYPE, Col.DIVISION, points_col,
    #                     Col.RACE_NO
    #                 ],
    #                 ascending=[True, True, True, True,
    #                            True]).groupby(team_group_cols)[points_col].agg(
    #                                lambda s: list(map(float, s))))

    #     all_scores_last_to_first = (
    #         df_races_scored.sort_values(  # type: ignore
    #             by=[
    #                 Col.ID, Col.DIVISION_TYPE, Col.DIVISION, Col.RACE_NO,
    #                 points_col
    #             ],
    #             ascending=[True, True, True, False,
    #                        True]).groupby(team_group_cols)[points_col].agg(
    #                            lambda s: list(map(float, s))
    #                        )  # clean "Float64" from debug printouts
    #     )

    #     # All scores no discards:
    #     all_scores = (
    #         df_races_scored
    #         .sort_values( #
    #             by=[Col.ID, Col.DIVISION_TYPE, Col.DIVISION, Col.RACE_NO, points_col],
    #             ascending=[True, True, True, True, True])
    #         .groupby(team_group_cols)[points_col]
    #         .agg(lambda s: list(map(float, s)))
    #     ) # yapf: disable
    #     # All scores with discards:
    #     all_net_scores = (
    #         df_races_scored[~df_races_scored[discard_col]]
    #         .sort_values(  # type: ignore
    #             by=[Col.ID, Col.DIVISION_TYPE, Col.DIVISION, Col.RACE_NO, points_col],
    #             ascending=[True, True, True, True, True])
    #         .groupby(team_group_cols)[points_col]
    #         .agg(lambda s: list(map(float, s))
    #         )  # clean the "Float64" annotation from debug printouts.
    #     ) # yapf: disable
    #     # ==============================================================
    #     # Total and net points
    #     total_points = df_races_scored.groupby(team_group_cols)[points_col].sum()
    #     net_points = (df_races_scored[~df_races_scored[discard_col]].groupby(
    #         team_group_cols)[points_col].sum().reindex(total_points.index))
    #     # So we can copy across some key values:
    #     fleet_by_group = (
    #         df_races_scored.groupby(team_group_cols)[Col.FLEET]  #
    #         .first())
    #     registered_by_group = (
    #         df_races_scored.groupby(team_group_cols)[Col.REGISTERED]  #
    #         .first())
    #     # ==============================================================
    #     # logger.debug(f'n_races    \t= \n{n_races}')
    #     # logger.debug(f'n_discards \t= \n{n_discards}')
    #     # logger.debug(f'total_points  \t= \n{total_points }')
    #     # logger.debug(f'net_points    \t= \n{net_points}')

    #     df_n_team_race_scores = pd.DataFrame({
    #         Col.ID: total_points.index.get_level_values(Col.ID),
    #         Col.REGISTERED: registered_by_group.reindex(total_points.index).values,
    #         Col.DIVISION_TYPE: total_points.index.get_level_values(Col.DIVISION_TYPE),
    #         Col.DIVISION: total_points.index.get_level_values(Col.DIVISION),
    #         Col.FLEET: fleet_by_group.reindex(total_points.index).values,
    #         scores_all_gross_col: [tuple(all_scores.get(i, [])) for i in total_points.index],  # type: ignore
    #         points_total_col: total_points.values,
    #         scores_all_net_col: [tuple(all_net_scores.get(i, [])) for i in total_points.index],  # type: ignore
    #         points_net_col: net_points.values,
    #         a81_tie_break_col: [tuple(s_kept_scores_best_to_worst.get(i, [])) for i in total_points.index],  # type: ignore
    #         a82_tie_break_col: [tuple(all_scores_last_to_first.get(i, [])) for i in total_points.index],  # type: ignore
    #         # canonical(SemanticCol.A81_SAILBOARD_TIE_BREAK, fleet=fleet):
    #         #  [tuple(discarded_scores_best_to_worst.get(i, [])) for i in total_points.index],  # type: ignore
    #     }) # yapf: disable


    #     # Debug column:
    #     df_n_team_race_scores["_discarded_count"] = (
    #         n_races - df_n_team_race_scores[a81_tie_break_col].apply(len))
    #     # ==============================================================
    #     # Rank by net points + tie-breaks
    #     rank_group_cols = [Col.DIVISION_TYPE, Col.DIVISION]
    #     df_n_team_race_scores = df_n_team_race_scores.sort_values(by=[
    #         *rank_group_cols, points_net_col, a81_tie_break_col,
    #         a82_tie_break_col
    #     ])
    #     # Create a complete tuple that when sorted/ranked gives correct rank.
    #     df_n_team_race_scores[rank_col] = (list(
    #         zip(df_n_team_race_scores[points_net_col],
    #             df_n_team_race_scores[a81_tie_break_col],
    #             df_n_team_race_scores[a82_tie_break_col])))

    #     df_n_races = df_n_races.sort_values(
    #         by=[*rank_group_cols, Col.ID],
    #         ascending=[True, True, True])

    #     # logger.debug('df_n_race_scores \t= \n%s', df_n_race_scores.to_string(max_rows=14, float_format=lambda x: f"{x:.3f}")) # yapf: disable

    #     # NOTE: This breaks on pd.NA or NaN in tuples.
    #     #   May break on empty tuples too??.  They must all be float("inf") instead!
    #     # Get rank from tuple:
    #     df_n_team_race_scores[rank_col] = (df_n_team_race_scores.groupby(
    #         rank_group_cols,
    #         sort=False)[rank_col].rank(method="min").astype(int))

    #     # --------------------------------------------------------------
    #     # Sort for diagnostic viewing
    #     df_n_team_race_scores = df_n_team_race_scores.sort_values(
    #         by=[
    #             *rank_group_cols, points_net_col,
    #             a81_tie_break_col, a82_tie_break_col
    #         ],
    #         ascending=[True, True, True, True, True]  # lowest points first
    #     )

    #     # --------------------------------------------------------------
    #     # Create team race results.
    #     # No discards.  No team-level discards either.
    #     # Note: Teams of name NA do not appear in this dataframe.
    #     # This happens when boat(s) compete who belong to no team.
    #     df_team_races_scored = (
    #         df_races_scored.loc[
    #             df_races_scored[Col.DIVISION_TYPE].eq(Col.DIVISION_TYPE_FLEET),
    #             [Col.RACE_NO, Col.TEAM, Col.ID, team_points_col],] #
    #         .groupby([Col.RACE_NO, Col.TEAM], as_index=False)
    #         .agg(**{            #
    #                 Col.IDS_TEAM: (Col.ID, list),
    #                 team_points_col: (team_points_col, "first"),
    #             }
    #         )
    #         .sort_values([Col.RACE_NO, Col.TEAM])
    #     )


    #     # --------------------------------------------------------------
    #     # logger.warning('FIXME: TEMP test of indexing')
    #     # logger.debug('df_team_races \t= \n%s', df_team_races_scored.to_string(max_rows=40, float_format=lambda x: f"{x:.3f}")) # yapf: disable
    #     # logger.warning('FIXME: Remove breakpoint()!')
    #     # breakpoint()  #### FIXME BREAKPOINT #### yapf: disable



    #     # teams = df_races_scored[Col.TEAM].unique()
    #     # races = df_races_scored[Col.RACE_NO].unique()

    #     # idx = pd.MultiIndex.from_product(
    #     #     [races, teams],
    #     #     names=[Col.RACE_NO, Col.TEAM],
    #     # )

    #     # df_team_races3 = (
    #     #     df_team_races
    #     #     .set_index([Col.RACE_NO, Col.TEAM])
    #     #     # .reindex(idx)
    #     #     # .reset_index()
    #     # )
    #     # logger.debug('df_team_races3 \t= \n%s', df_team_races3.to_string(max_rows=40, float_format=lambda x: f"{x:.3f}")) # yapf: disable
    #     # --------------------------------------------------------------

    #     # ==============================================================
    #     # Attach fleet info
    #     # df_n_race_scores.attrs["fleet"] = fleet

    #     pss = ProgressiveScoreStep(fleet, n_races, df_n_team_race_scores,
    #                                df_races_scored, df_team_races_scored)
    #     return pss



    # def compute_progressive_scores_divisions(
    #     self,
    #     n_races: int,
    #     n_discards: int,
    #     df_n_races: pd.DataFrame,
    #     fleet: FleetType,
    # ) -> "ProgressiveScoreStep":
    #     """Calcs scores after n_races of a series factoring in discards.
    #     Calc either scratch or handicap scores based on fleet.
    #     Since Handicap Establishment Races (HER) are given maximum points,
    #     they get discarded naturally without special treatment.
    #     Then does a count back score to break overall ties.
    #     Complies with RRS: A2.1, A8.1 and A8.2
    #     :param n_races: number of races
    #     :param n_discards: total number of discards
    #     :param df_n_races: slice of N races or total.
    #     """
    #     # We add temporary data to this copy:
    #     df_races_scored = df_n_races.copy()
    #     division_group_cols = [Col.ID, Col.DIVISION_TYPE, Col.DIVISION]

    #     # with pd.option_context("display.max_rows", None, "display.max_columns", None, "display.width", 0, "display.max_colwidth", None, "display.precision", 3, "display.expand_frame_repr", False): # yapf: disable
    #     #     logger.debug(f'df_n_races \t= \n{df_n_races}') # yapf: disable
    #     # --------------------------------------------------------------
    #     # # Total number of races in the series (constant for all)
    #     # n_races = int(df_races_scored[Col.RACE_NO].nunique())

    #     # if fleet is FleetType.HANDICAP:
    #     #     n_discards, _ = series.handicap_settings.get_discards_allowed(
    #     #         race_count=n_races)
    #     # else:
    #     #     n_discards = series.scratch_settings.get_discards_allowed(
    #     #         race_count=n_races)

    #     # --------------------------------------------------------------
    #     # Canonical column names
    #     discard_col = canonical(SemanticCol.DISCARD_RACE, fleet=fleet)
    #     points_col = canonical(SemanticCol.POINTS_RACE_ADJUSTED, fleet=fleet)
    #     team_points_col = canonical(SemanticCol.POINTS_RACE_TEAM, fleet=fleet)
    #     points_total_col = canonical(SemanticCol.POINTS_SERIES_TOTAL,
    #                                  fleet=fleet)
    #     points_net_col = canonical(SemanticCol.POINTS_SERIES_NET, fleet=fleet)
    #     a81_tie_break_col = canonical(SemanticCol.A81_TIE_BREAK, fleet=fleet)
    #     a82_tie_break_col = canonical(SemanticCol.A82_TIE_BREAK, fleet=fleet)
    #     scores_all_gross_col = canonical(SemanticCol.SCORES_ALL_GROSS,
    #                                      fleet=fleet)
    #     scores_all_net_col = canonical(SemanticCol.SCORES_ALL_NET, fleet=fleet)
    #     rank_col = canonical(SemanticCol.RANK_SERIES, fleet=fleet)

    #     # --------------------------------------------------------------
    #     # Compute discard order per competitor per division
    #     # Note: "Disqualified, Not Excludable"... cannot discard!
    #     mask_discard_candidates = (df_races_scored[Col.SCORING_CODE].ne(
    #         Code.DISQUALIFIED_NOT_EXCLUDABLE)
    #                                | df_races_scored[Col.SCORING_CODE].isna())

    #     # Rank scores descending per competitor/division
    #     df_races_scored["_point_rank"] = (
    #         df_races_scored[mask_discard_candidates].groupby(division_group_cols)[
    #             points_col]  #
    #         .rank(method="first", ascending=False))

    #     # Mark discard: points_rank <= n_discards
    #     df_races_scored[discard_col] = False
    #     df_races_scored.loc[mask_discard_candidates, discard_col] = (
    #         df_races_scored.loc[mask_discard_candidates,
    #                             "_point_rank"] <= n_discards)

    #     # ==============================================================
    #     (ids, scores_all_gross, scores_all_net, a81_tie_break, a82_tie_break,
    #      points_total, points_net, total_points_idx) = self._create_scoring_lists(df_races_scored, Col.ID,
    #                                                             discard_col, points_col, division_group_cols)


    #     # # Tie-break lists as pd.Series
    #     # s_kept_scores_best_to_worst = (
    #     #     df_races_scored[~df_races_scored[discard_col]].
    #     #     sort_values(  # type: ignore
    #     #         by=[
    #     #             Col.ID, Col.DIVISION_TYPE, Col.DIVISION, points_col,
    #     #             Col.RACE_NO
    #     #         ],
    #     #         ascending=[True, True, True, True, True]).groupby(
    #     #             division_group_cols)[points_col].agg(lambda s: list(map(float, s))))

    #     # s_discarded_scores_best_to_worst = (
    #     #     df_races_scored[
    #     #         df_races_scored[discard_col]].sort_values(  # type: ignore
    #     #             by=[
    #     #                 Col.ID, Col.DIVISION_TYPE, Col.DIVISION, points_col,
    #     #                 Col.RACE_NO
    #     #             ],
    #     #             ascending=[True, True, True, True,
    #     #                        True]).groupby(division_group_cols)[points_col].agg(
    #     #                            lambda s: list(map(float, s))))

    #     # all_scores_last_to_first = (
    #     #     df_races_scored.sort_values(  # type: ignore
    #     #         by=[
    #     #             Col.ID, Col.DIVISION_TYPE, Col.DIVISION, Col.RACE_NO,
    #     #             points_col
    #     #         ],
    #     #         ascending=[True, True, True, False,
    #     #                    True]).groupby(division_group_cols)[points_col].agg(
    #     #                        lambda s: list(map(float, s))
    #     #                    )  # clean "Float64" from debug printouts
    #     # )

    #     # # All scores no discards:
    #     # all_scores = (
    #     #     df_races_scored
    #     #     .sort_values( #
    #     #         by=[Col.ID, Col.DIVISION_TYPE, Col.DIVISION, Col.RACE_NO, points_col],
    #     #         ascending=[True, True, True, True, True])
    #     #     .groupby(division_group_cols)[points_col]
    #     #     .agg(lambda s: list(map(float, s)))
    #     # ) # yapf: disable
    #     # # All scores with discards:
    #     # all_net_scores = (
    #     #     df_races_scored[~df_races_scored[discard_col]]
    #     #     .sort_values(  # type: ignore
    #     #         by=[Col.ID, Col.DIVISION_TYPE, Col.DIVISION, Col.RACE_NO, points_col],
    #     #         ascending=[True, True, True, True, True])
    #     #     .groupby(division_group_cols)[points_col]
    #     #     .agg(lambda s: list(map(float, s))
    #     #     )  # clean the "Float64" annotation from debug printouts.
    #     # ) # yapf: disable
    #     # # ==============================================================
    #     # # Total and net points
    #     # total_points = df_races_scored.groupby(division_group_cols)[points_col].sum()
    #     # net_points = (df_races_scored[~df_races_scored[discard_col]].groupby(
    #     #     division_group_cols)[points_col].sum().reindex(total_points.index))
    #     # ==============================================================

    #     # So we can copy across some key values:
    #     fleet_by_group = (
    #         df_races_scored.groupby(division_group_cols)[Col.FLEET]  #
    #         .first())
    #     registered_by_group = (
    #         df_races_scored.groupby(division_group_cols)[Col.REGISTERED]  #
    #         .first())
    #     # ==============================================================
    #     # logger.debug(f'n_races    \t= \n{n_races}')
    #     # logger.debug(f'n_discards \t= \n{n_discards}')
    #     # logger.debug(f'total_points  \t= \n{total_points }')
    #     # logger.debug(f'net_points    \t= \n{net_points}')

    #     df_n_race_scores = pd.DataFrame({
    #         Col.ID: total_points_idx.get_level_values(Col.ID), # ids,
    #         Col.REGISTERED: registered_by_group.reindex(total_points_idx).values,
    #         Col.DIVISION_TYPE: total_points_idx.get_level_values(Col.DIVISION_TYPE),
    #         Col.DIVISION: total_points_idx.get_level_values(Col.DIVISION),
    #         Col.FLEET: fleet_by_group.reindex(total_points_idx).values,
    #         scores_all_gross_col: scores_all_gross,
    #         points_total_col: points_total,
    #         scores_all_net_col: scores_all_net,
    #         points_net_col: points_net,
    #         a81_tie_break_col: a81_tie_break,
    #         a82_tie_break_col: a82_tie_break,
    #         # canonical(SemanticCol.A81_SAILBOARD_TIE_BREAK, fleet=fleet):
    #         #  [tuple(discarded_scores_best_to_worst.get(i, [])) for i in total_points.index],  # type: ignore
    #     }) # yapf: disable

    #     rank_group_cols = [Col.DIVISION_TYPE, Col.DIVISION]
    #     rank_sort_ascending = [True] * len(rank_group_cols)

    #     df_n_race_scores = self._rank(n_races, df_n_race_scores, rank_col,
    #                                   points_net_col, a81_tie_break_col, a82_tie_break_col, rank_group_cols,)

    #     # --------------------------------------------------------------
    #     # Sort for diagnostic viewing
    #     df_n_race_scores = df_n_race_scores.sort_values(
    #         by=[
    #             *rank_group_cols, points_net_col,
    #             a81_tie_break_col, a82_tie_break_col
    #         ],
    #         ascending=[*rank_sort_ascending, True, True, True]  # lowest points first
    #     )
    #     if n_races == 7:
    #         logger.debug('df_n_race_scores \t= \n%s', df_n_race_scores.to_string(max_rows=30, float_format=lambda x: f"{x:.3f}")) # yapf: disable
    #         logger.warning('FIXME: Remove breakpoint()!')
    #         breakpoint()  #### FIXME BREAKPOINT #### yapf: disable


    #     logger.warning('FIXME: Fix this!!!!!!! df_races_scored, df_races_scored')
    #     pss = ProgressiveScoreStep(fleet, n_races, df_n_race_scores,
    #                                df_races_scored, df_races_scored)
    #     return pss


    # def compute_progressive_scores_team(
    #     self,
    #     n_races: int,
    #     n_discards: int,
    #     df_n_races: pd.DataFrame,
    #     fleet: FleetType,
    # ) -> "ProgressiveScoreStep":
    #     """Calcs scores after n_races of a series factoring in discards.
    #     Calc either scratch or handicap scores based on fleet.
    #     Since Handicap Establishment Races (HER) are given maximum points,
    #     they get discarded naturally without special treatment.
    #     Then does a count back score to break overall ties.
    #     Complies with RRS: A2.1, A8.1 and A8.2
    #     :param n_races: number of races
    #     :param n_discards: total number of discards
    #     :param df_n_races: slice of N races or total.
    #     """
    #     # We add temporary data to this copy:
    #     df_races_scored = df_n_races.copy()
    #     team_group_cols = [Col.TEAM]
    #     # --------------------------------------------------------------
    #     # Canonical column names
    #     discard_col = canonical(SemanticCol.DISCARD_RACE, fleet=fleet)
    #     # points_col = canonical(SemanticCol.POINTS_RACE_ADJUSTED, fleet=fleet)
    #     team_points_col = canonical(SemanticCol.POINTS_RACE_TEAM, fleet=fleet)
    #     points_total_col = canonical(SemanticCol.POINTS_SERIES_TOTAL,
    #                                  fleet=fleet)
    #     points_net_col = canonical(SemanticCol.POINTS_SERIES_NET, fleet=fleet)
    #     a81_tie_break_col = canonical(SemanticCol.A81_TIE_BREAK, fleet=fleet)
    #     a82_tie_break_col = canonical(SemanticCol.A82_TIE_BREAK, fleet=fleet)
    #     scores_all_gross_col = canonical(SemanticCol.SCORES_ALL_GROSS,
    #                                       fleet=fleet)
    #     scores_all_net_col = canonical(SemanticCol.SCORES_ALL_NET, fleet=fleet)
    #     rank_col = canonical(SemanticCol.RANK_SERIES, fleet=fleet)

    #     # --------------------------------------------------------------
    #     # Create team race results.
    #     # No discards.  No team-level discards either.
    #     # Note: Teams of name NA do not appear in this dataframe.
    #     # This happens when boat(s) compete who belong to no team.
    #     df_team_races_scored = (
    #         df_races_scored.loc[
    #             df_races_scored[Col.DIVISION_TYPE].eq(Col.DIVISION_TYPE_FLEET), # only fleet results
    #             [Col.RACE_NO, Col.TEAM, Col.ID, team_points_col],] #
    #         .groupby([Col.RACE_NO, Col.TEAM], as_index=False)
    #         .agg(**{            #
    #                 Col.IDS_TEAM: (Col.ID, list),
    #                 team_points_col: (team_points_col, "first"),
    #             }
    #         )
    #         .sort_values([Col.RACE_NO, Col.TEAM])
    #     )

    #     # --------------------------------------------------------------
    #     # Compute discard order per competitor per division
    #     # Note: "Disqualified, Not Excludable"... cannot discard!
    #     # mask_discard_candidates = (df_team_races_scored[Col.SCORING_CODE].isna())
    #     mask_discard_candidates = pd.Series(True, index=df_team_races_scored.index)

    #     logger.warning('FIXME: Required?????')
    #     # Rank scores descending per competitor/division
    #     df_team_races_scored["_point_rank"] = (
    #         df_team_races_scored.groupby([Col.TEAM])[
    #             team_points_col]  #
    #         .rank(method="first", ascending=False))

    #     # Mark discard: points_rank <= n_discards
    #     df_team_races_scored[discard_col] = False
    #     df_team_races_scored.loc[mask_discard_candidates, discard_col] = (
    #         df_team_races_scored.loc[mask_discard_candidates,
    #                             "_point_rank"] <= n_discards)


    #     (ids, scores_all_gross, scores_all_net, a81_tie_break, a82_tie_break,
    #      points_total, points_net, total_points_idx) = self._create_scoring_lists(df_team_races_scored, Col.TEAM,
    #                                                             discard_col, team_points_col, team_group_cols)

    #     # logger.debug(f'n_races    \t= \n{n_races}')
    #     # logger.debug(f'n_discards \t= \n{n_discards}')


    #     df_n_team_race_scores = pd.DataFrame({
    #         Col.TEAM: ids,
    #         scores_all_gross_col: scores_all_gross,
    #         points_total_col: points_total,
    #         scores_all_net_col: scores_all_net,
    #         points_net_col: points_net,
    #         a81_tie_break_col: a81_tie_break,
    #         a82_tie_break_col: a82_tie_break,
    #     }) # yapf: disable


    #     logger.warning('FIXME: ')
    #     df_n_team_race_scores = self._rank(n_races, df_n_team_race_scores, rank_col,
    #                                        points_net_col, a81_tie_break_col, a82_tie_break_col, [])


    #     if n_races == 7:
    #         logger.debug('df_n_team_race_scores \t= \n%s', df_n_team_race_scores.to_string(max_rows=20, float_format=lambda x: f"{x:.3f}")) # yapf: disable
    #         logger.warning('FIXME: Remove breakpoint()!')
    #         breakpoint()  #### FIXME BREAKPOINT #### yapf: disable


    #     pss = ProgressiveScoreStep(fleet, n_races, df_n_team_race_scores,
    #                                df_races_scored, df_team_races_scored)
    #     return pss




    def _create_scoring_lists(self,
                              df_team_races_scored: pd.DataFrame,
                              id_col: Col,
                              discard_col: Col,
                              points_col: Col,
                              group_cols: list[Col],
                              ) -> tuple[pd.Index, list, list, list, list, pd.Series, pd.Series, pd.Index]:
        """Calcs gross and net totals and tie break lists.
        Used by Division and Team scoring.

        :param df_team_races_scored: 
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
            df_team_races_scored[                   # pyright: ignore 
                ~df_team_races_scored[discard_col]] #
            .sort_values(
                by=[*group_cols, points_col, Col.RACE_NO],
                ascending=[*group_sort_ascending, True, True]) #
            .groupby(group_cols)[points_col] # 
            .agg(lambda s: list(map(float, s)))
        )                           # yapf: disable

        s_discarded_scores_best_to_worst = (
            df_team_races_scored[
                df_team_races_scored[discard_col]] #
            .sort_values(                          # type: ignore
                    by=[*group_cols, points_col, Col.RACE_NO], # 
                    ascending=[*group_sort_ascending, True, True]) #
            .groupby(group_cols)[points_col] #
            .agg(lambda s: list(map(float, s))) # lambda cleans "Float64" from debug printouts
        )  # yapf: disable


        # This list includes excluded and discarded races!
        s_all_scores_last_to_first = (
            df_team_races_scored
            .sort_values(  # type: ignore
                by=[*group_cols, Col.RACE_NO, points_col],
                ascending=[*group_sort_ascending, False, True]) # False on Col.RACE_NO
            .groupby(group_cols)[points_col] #
            .agg(lambda s: list(map(float, s)))  # lambda cleans "Float64" from debug printouts
        ) # yapf: disable

        # All scores no discards:
        all_scores = (
            df_team_races_scored
            .sort_values( #
                by=[Col.TEAM, Col.RACE_NO, points_col],
                ascending=[True, True, True])
            .groupby(group_cols)[points_col]
            .agg(lambda s: list(map(float, s)))
        ) # yapf: disable

        # All scores with discards:
        all_net_scores = (
            df_team_races_scored[
                ~df_team_races_scored[discard_col]]
            .sort_values(  # type: ignore
                by=[*group_cols, Col.RACE_NO, points_col],
                ascending=[*group_sort_ascending, True, True])
            .groupby(group_cols)[points_col]
            .agg(lambda s: list(map(float, s))
            )  # clean the "Float64" annotation from debug printouts.
        ) # yapf: disable

        # ==============================================================
        # Total and net points
        # With discards:
        total_points = df_team_races_scored.groupby(group_cols)[points_col].sum()
        # Without discards:
        net_points = (df_team_races_scored[
            ~df_team_races_scored[discard_col]]
                      .groupby(group_cols)[points_col]
                      .sum().reindex(total_points.index)) # yapf: disable

        # --------------------------------------------------------------
        # Create tie-break lists:
        scores_all_gross = [tuple(all_scores.get(i, [])) for i in total_points.index]  # type: ignore
        scores_all_net = [tuple(all_net_scores.get(i, [])) for i in total_points.index]  # type: ignore
        a81_tie_break = [tuple(s_kept_scores_best_to_worst.get(i, [])) for i in total_points.index]  # type: ignore
        a82_tie_break = [tuple(s_all_scores_last_to_first.get(i, [])) for i in total_points.index]  # type: ignore
        points_total = total_points.values
        points_net = net_points.values
        ids = total_points.index.get_level_values(id_col)

        # logger.debug(f'total_points  \t= \n{total_points}')
        # logger.debug(f'net_points    \t= \n{net_points}')
        # logger.debug(f'total_points.index \t= \n{total_points.index}') # yapf: disable
        # logger.warning('FIXME: Remove breakpoint()!')
        # breakpoint()  #### FIXME BREAKPOINT #### yapf: disable

        # total_points.index is used to extract data in main dataframe.
        return (ids,
                scores_all_gross,
                scores_all_net,
                a81_tie_break,
                a82_tie_break,
                points_total,
                points_net,
                total_points.index,) # type: ignore


    def _rank(self, n_races: int,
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
        df_n_race_scores = (df_n_race_scores
                            .sort_values(by=[points_net_col, a81_tie_break_col, a82_tie_break_col]))

        # Create a tmp complete tuple that when sorted/ranked gives correct rank.
        tmp_col = "_combined_ranking_keys"
        df_n_race_scores[tmp_col] = (list(
            zip(df_n_race_scores[points_net_col],
                df_n_race_scores[a81_tie_break_col],
                df_n_race_scores[a82_tie_break_col])))

        # NOTE: This breaks on any pd.NA or NaN in tuples.
        #   May break on empty tuples too??.  They must all be float("inf") instead!
        # Get rank from tuple:
        if rank_group_cols:
            df_n_race_scores[rank_col] = (
                df_n_race_scores
                .groupby(rank_group_cols, sort=False)[tmp_col] #
                .rank(method="min").astype(int)
            )
        else:
            df_n_race_scores[rank_col] = (
                df_n_race_scores[tmp_col] # 
                .rank(method="min").astype(int))

        # Sort for diagnostic viewing
        df_n_race_scores = df_n_race_scores.sort_values(
            by=[*rank_group_cols, points_net_col, a81_tie_break_col, a82_tie_break_col],
            ascending=[*rank_group_sort_ascending, True, True, True]  # lowest points first
        )
        # if n_races == 7:
        #     logger.debug(f'n_races         \t= {n_races}') # yapf: disable
        #     logger.debug(f'rank_group_cols \t= {rank_group_cols}') # yapf: disable
        #     logger.debug('df_n_race_scores \t= \n%s', df_n_race_scores.to_string(max_rows=20, float_format=lambda x: f"{x:.3f}")) # yapf: disable

        return df_n_race_scores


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

        if is_progressive_scores:
            race_nos = df_races_scoring[Col.RACE_NO].unique()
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
                score_result: ProgressiveDivisionScoreStep = self.compute_progressive_scores_divisions(
                    n_races,
                    self._n_division_discards(series, n_races, fleet),
                    df_n_races,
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

    # def compute_progressive_scores_divisions_OLD(
    #     self,
    #     n_races: int,
    #     n_discards: int,
    #     df_n_races: pd.DataFrame,
    #     fleet: FleetType,
    # ) -> "ProgressiveScoreStep":
    #     """Calcs scores after n_races of a series factoring in discards.
    #     Calc either scratch or handicap scores based on fleet.
    #     Since Handicap Establishment Races (HER) are given maximum points,
    #     they get discarded naturally without special treatment.
    #     Then does a count back score to break overall ties.
    #     Complies with RRS: A2.1, A8.1 and A8.2
    #     :param n_races: number of races
    #     :param n_discards: total number of discards
    #     :param df_n_races: slice of N races or total.
    #     """
    #     # We add temporary data to this copy:
    #     df_races_scored = df_n_races.copy()
    #     team_group_cols = [Col.ID, Col.DIVISION_TYPE, Col.DIVISION]

    #     # with pd.option_context("display.max_rows", None, "display.max_columns", None, "display.width", 0, "display.max_colwidth", None, "display.precision", 3, "display.expand_frame_repr", False): # yapf: disable
    #     #     logger.debug(f'df_n_races \t= \n{df_n_races}') # yapf: disable
    #     # --------------------------------------------------------------
    #     # # Total number of races in the series (constant for all)
    #     # n_races = int(df_races_scored[Col.RACE_NO].nunique())

    #     # if fleet is FleetType.HANDICAP:
    #     #     n_discards, _ = series.handicap_settings.get_discards_allowed(
    #     #         race_count=n_races)
    #     # else:
    #     #     n_discards = series.scratch_settings.get_discards_allowed(
    #     #         race_count=n_races)

    #     # --------------------------------------------------------------
    #     # Canonical column names
    #     discard_col = canonical(SemanticCol.DISCARD_RACE, fleet=fleet)
    #     points_col = canonical(SemanticCol.POINTS_RACE_ADJUSTED, fleet=fleet)
    #     team_points_col = canonical(SemanticCol.POINTS_RACE_TEAM, fleet=fleet)
    #     points_total_col = canonical(SemanticCol.POINTS_SERIES_TOTAL,
    #                                  fleet=fleet)
    #     points_net_col = canonical(SemanticCol.POINTS_SERIES_NET, fleet=fleet)
    #     a81_tie_break_col = canonical(SemanticCol.A81_TIE_BREAK, fleet=fleet)
    #     a82_tie_break_col = canonical(SemanticCol.A82_TIE_BREAK, fleet=fleet)
    #     scores_all_gross_col = canonical(SemanticCol.SCORES_ALL_GROSS,
    #                                      fleet=fleet)
    #     scores_all_net_col = canonical(SemanticCol.SCORES_ALL_NET, fleet=fleet)
    #     rank_col = canonical(SemanticCol.RANK_SERIES, fleet=fleet)

    #     # --------------------------------------------------------------
    #     # Compute discard order per competitor per division
    #     # Note: "Disqualified, Not Excludable"... cannot discard!
    #     mask_discard_candidates = (df_races_scored[Col.SCORING_CODE].ne(
    #         Code.DISQUALIFIED_NOT_EXCLUDABLE)
    #                                | df_races_scored[Col.SCORING_CODE].isna())

    #     # Rank scores descending per competitor/division
    #     df_races_scored["_point_rank"] = (
    #         df_races_scored[mask_discard_candidates].groupby(team_group_cols)[
    #             points_col]  #
    #         .rank(method="first", ascending=False))

    #     # Mark discard: points_rank <= n_discards
    #     df_races_scored[discard_col] = False
    #     df_races_scored.loc[mask_discard_candidates, discard_col] = (
    #         df_races_scored.loc[mask_discard_candidates,
    #                             "_point_rank"] <= n_discards)

    #     # ==============================================================
    #     # Tie-break lists as pd.Series
    #     s_kept_scores_best_to_worst = (
    #         df_races_scored[~df_races_scored[discard_col]].
    #         sort_values(  # type: ignore
    #             by=[
    #                 Col.ID, Col.DIVISION_TYPE, Col.DIVISION, points_col,
    #                 Col.RACE_NO
    #             ],
    #             ascending=[True, True, True, True, True]).groupby(
    #                 team_group_cols)[points_col].agg(lambda s: list(map(float, s))))

    #     s_discarded_scores_best_to_worst = (
    #         df_races_scored[
    #             df_races_scored[discard_col]].sort_values(  # type: ignore
    #                 by=[
    #                     Col.ID, Col.DIVISION_TYPE, Col.DIVISION, points_col,
    #                     Col.RACE_NO
    #                 ],
    #                 ascending=[True, True, True, True,
    #                            True]).groupby(team_group_cols)[points_col].agg(
    #                                lambda s: list(map(float, s))))

    #     all_scores_last_to_first = (
    #         df_races_scored.sort_values(  # type: ignore
    #             by=[
    #                 Col.ID, Col.DIVISION_TYPE, Col.DIVISION, Col.RACE_NO,
    #                 points_col
    #             ],
    #             ascending=[True, True, True, False,
    #                        True]).groupby(team_group_cols)[points_col].agg(
    #                            lambda s: list(map(float, s))
    #                        )  # clean "Float64" from debug printouts
    #     )

    #     # All scores no discards:
    #     all_scores = (
    #         df_races_scored
    #         .sort_values( #
    #             by=[Col.ID, Col.DIVISION_TYPE, Col.DIVISION, Col.RACE_NO, points_col],
    #             ascending=[True, True, True, True, True])
    #         .groupby(team_group_cols)[points_col]
    #         .agg(lambda s: list(map(float, s)))
    #     ) # yapf: disable
    #     # All scores with discards:
    #     all_net_scores = (
    #         df_races_scored[~df_races_scored[discard_col]]
    #         .sort_values(  # type: ignore
    #             by=[Col.ID, Col.DIVISION_TYPE, Col.DIVISION, Col.RACE_NO, points_col],
    #             ascending=[True, True, True, True, True])
    #         .groupby(team_group_cols)[points_col]
    #         .agg(lambda s: list(map(float, s))
    #         )  # clean the "Float64" annotation from debug printouts.
    #     ) # yapf: disable
    #     # ==============================================================
    #     # Total and net points
    #     total_points = df_races_scored.groupby(team_group_cols)[points_col].sum()
    #     net_points = (df_races_scored[~df_races_scored[discard_col]].groupby(
    #         team_group_cols)[points_col].sum().reindex(total_points.index))
    #     # So we can copy across some key values:
    #     fleet_by_group = (
    #         df_races_scored.groupby(team_group_cols)[Col.FLEET]  #
    #         .first())
    #     registered_by_group = (
    #         df_races_scored.groupby(team_group_cols)[Col.REGISTERED]  #
    #         .first())
    #     # ==============================================================
    #     # logger.debug(f'n_races    \t= \n{n_races}')
    #     # logger.debug(f'n_discards \t= \n{n_discards}')
    #     # logger.debug(f'total_points  \t= \n{total_points }')
    #     # logger.debug(f'net_points    \t= \n{net_points}')

    #     df_n_team_race_scores = pd.DataFrame({
    #         Col.ID: total_points.index.get_level_values(Col.ID),
    #         Col.REGISTERED: registered_by_group.reindex(total_points.index).values,
    #         Col.DIVISION_TYPE: total_points.index.get_level_values(Col.DIVISION_TYPE),
    #         Col.DIVISION: total_points.index.get_level_values(Col.DIVISION),
    #         Col.FLEET: fleet_by_group.reindex(total_points.index).values,
    #         scores_all_gross_col: [tuple(all_scores.get(i, [])) for i in total_points.index],  # type: ignore
    #         points_total_col: total_points.values,
    #         scores_all_net_col: [tuple(all_net_scores.get(i, [])) for i in total_points.index],  # type: ignore
    #         points_net_col: net_points.values,
    #         a81_tie_break_col: [tuple(s_kept_scores_best_to_worst.get(i, [])) for i in total_points.index],  # type: ignore
    #         a82_tie_break_col: [tuple(all_scores_last_to_first.get(i, [])) for i in total_points.index],  # type: ignore
    #         # canonical(SemanticCol.A81_SAILBOARD_TIE_BREAK, fleet=fleet):
    #         #  [tuple(discarded_scores_best_to_worst.get(i, [])) for i in total_points.index],  # type: ignore
    #     }) # yapf: disable


    #     # Debug column:
    #     df_n_team_race_scores["_discarded_count"] = (
    #         n_races - df_n_team_race_scores[a81_tie_break_col].apply(len))
    #     # ==============================================================
    #     # Rank by net points + tie-breaks
    #     rank_group_cols = [Col.DIVISION_TYPE, Col.DIVISION]
    #     df_n_team_race_scores = df_n_team_race_scores.sort_values(by=[
    #         *rank_group_cols, points_net_col, a81_tie_break_col,
    #         a82_tie_break_col
    #     ])
    #     # Create a complete tuple that when sorted/ranked gives correct rank.
    #     df_n_team_race_scores[rank_col] = (list(
    #         zip(df_n_team_race_scores[points_net_col],
    #             df_n_team_race_scores[a81_tie_break_col],
    #             df_n_team_race_scores[a82_tie_break_col])))

    #     df_n_races = df_n_races.sort_values(
    #         by=[*rank_group_cols, Col.ID],
    #         ascending=[True, True, True])

    #     # logger.debug('df_n_race_scores \t= \n%s', df_n_race_scores.to_string(max_rows=14, float_format=lambda x: f"{x:.3f}")) # yapf: disable

    #     # NOTE: This breaks on pd.NA or NaN in tuples.
    #     #   May break on empty tuples too??.  They must all be float("inf") instead!
    #     # Get rank from tuple:
    #     df_n_team_race_scores[rank_col] = (df_n_team_race_scores.groupby(
    #         rank_group_cols,
    #         sort=False)[rank_col].rank(method="min").astype(int))

    #     # --------------------------------------------------------------
    #     # Sort for diagnostic viewing
    #     df_n_team_race_scores = df_n_team_race_scores.sort_values(
    #         by=[
    #             *rank_group_cols, points_net_col,
    #             a81_tie_break_col, a82_tie_break_col
    #         ],
    #         ascending=[True, True, True, True, True]  # lowest points first
    #     )

    #     # --------------------------------------------------------------
    #     # Create team race results.
    #     # No discards.  No team-level discards either.
    #     # Note: Teams of name NA do not appear in this dataframe.
    #     # This happens when boat(s) compete who belong to no team.
    #     df_team_races_scored = (
    #         df_races_scored.loc[
    #             df_races_scored[Col.DIVISION_TYPE].eq(Col.DIVISION_TYPE_FLEET),
    #             [Col.RACE_NO, Col.TEAM, Col.ID, team_points_col],] #
    #         .groupby([Col.RACE_NO, Col.TEAM], as_index=False)
    #         .agg(**{            #
    #                 Col.IDS_TEAM: (Col.ID, list),
    #                 team_points_col: (team_points_col, "first"),
    #             }
    #         )
    #         .sort_values([Col.RACE_NO, Col.TEAM])
    #     )


    #     # --------------------------------------------------------------
    #     # logger.warning('FIXME: TEMP test of indexing')
    #     # logger.debug('df_team_races \t= \n%s', df_team_races_scored.to_string(max_rows=40, float_format=lambda x: f"{x:.3f}")) # yapf: disable
    #     # logger.warning('FIXME: Remove breakpoint()!')
    #     # breakpoint()  #### FIXME BREAKPOINT #### yapf: disable



    #     # teams = df_races_scored[Col.TEAM].unique()
    #     # races = df_races_scored[Col.RACE_NO].unique()

    #     # idx = pd.MultiIndex.from_product(
    #     #     [races, teams],
    #     #     names=[Col.RACE_NO, Col.TEAM],
    #     # )

    #     # df_team_races3 = (
    #     #     df_team_races
    #     #     .set_index([Col.RACE_NO, Col.TEAM])
    #     #     # .reindex(idx)
    #     #     # .reset_index()
    #     # )
    #     # logger.debug('df_team_races3 \t= \n%s', df_team_races3.to_string(max_rows=40, float_format=lambda x: f"{x:.3f}")) # yapf: disable
    #     # --------------------------------------------------------------

    #     # ==============================================================
    #     # Attach fleet info
    #     # df_n_race_scores.attrs["fleet"] = fleet

    #     pss = ProgressiveScoreStep(fleet, n_races, df_n_team_race_scores,
    #                                df_races_scored)
    #     return pss



    def compute_progressive_scores_divisions(
        self,
        n_races: int,
        n_discards: int,
        df_n_races: pd.DataFrame,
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
        team_points_col = canonical(SemanticCol.POINTS_RACE_TEAM, fleet=fleet)
        points_total_col = canonical(SemanticCol.POINTS_SERIES_TOTAL,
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

        # Rank scores descending per competitor/division
        df_races_scored["_point_rank"] = (
            df_races_scored[mask_discard_candidates].groupby(division_group_cols)[
                points_col]  #
            .rank(method="first", ascending=False))

        # Mark discard: points_rank <= n_discards
        df_races_scored[discard_col] = False
        df_races_scored.loc[mask_discard_candidates, discard_col] = (
            df_races_scored.loc[mask_discard_candidates,
                                "_point_rank"] <= n_discards)

        # ==============================================================
        (ids, scores_all_gross, scores_all_net, a81_tie_break, a82_tie_break,
         points_total, points_net, total_points_idx) = self._create_scoring_lists(df_races_scored, Col.ID,
                                                                discard_col, points_col, division_group_cols)


        # # Tie-break lists as pd.Series
        # s_kept_scores_best_to_worst = (
        #     df_races_scored[~df_races_scored[discard_col]].
        #     sort_values(  # type: ignore
        #         by=[
        #             Col.ID, Col.DIVISION_TYPE, Col.DIVISION, points_col,
        #             Col.RACE_NO
        #         ],
        #         ascending=[True, True, True, True, True]).groupby(
        #             division_group_cols)[points_col].agg(lambda s: list(map(float, s))))

        # s_discarded_scores_best_to_worst = (
        #     df_races_scored[
        #         df_races_scored[discard_col]].sort_values(  # type: ignore
        #             by=[
        #                 Col.ID, Col.DIVISION_TYPE, Col.DIVISION, points_col,
        #                 Col.RACE_NO
        #             ],
        #             ascending=[True, True, True, True,
        #                        True]).groupby(division_group_cols)[points_col].agg(
        #                            lambda s: list(map(float, s))))

        # all_scores_last_to_first = (
        #     df_races_scored.sort_values(  # type: ignore
        #         by=[
        #             Col.ID, Col.DIVISION_TYPE, Col.DIVISION, Col.RACE_NO,
        #             points_col
        #         ],
        #         ascending=[True, True, True, False,
        #                    True]).groupby(division_group_cols)[points_col].agg(
        #                        lambda s: list(map(float, s))
        #                    )  # clean "Float64" from debug printouts
        # )

        # # All scores no discards:
        # all_scores = (
        #     df_races_scored
        #     .sort_values( #
        #         by=[Col.ID, Col.DIVISION_TYPE, Col.DIVISION, Col.RACE_NO, points_col],
        #         ascending=[True, True, True, True, True])
        #     .groupby(division_group_cols)[points_col]
        #     .agg(lambda s: list(map(float, s)))
        # ) # yapf: disable
        # # All scores with discards:
        # all_net_scores = (
        #     df_races_scored[~df_races_scored[discard_col]]
        #     .sort_values(  # type: ignore
        #         by=[Col.ID, Col.DIVISION_TYPE, Col.DIVISION, Col.RACE_NO, points_col],
        #         ascending=[True, True, True, True, True])
        #     .groupby(division_group_cols)[points_col]
        #     .agg(lambda s: list(map(float, s))
        #     )  # clean the "Float64" annotation from debug printouts.
        # ) # yapf: disable
        # # ==============================================================
        # # Total and net points
        # total_points = df_races_scored.groupby(division_group_cols)[points_col].sum()
        # net_points = (df_races_scored[~df_races_scored[discard_col]].groupby(
        #     division_group_cols)[points_col].sum().reindex(total_points.index))
        # ==============================================================

        # So we can copy across some key values:
        fleet_by_group = (
            df_races_scored.groupby(division_group_cols)[Col.FLEET]  #
            .first())
        registered_by_group = (
            df_races_scored.groupby(division_group_cols)[Col.REGISTERED]  #
            .first())
        # ==============================================================
        # logger.debug(f'n_races    \t= \n{n_races}')
        # logger.debug(f'n_discards \t= \n{n_discards}')
        # logger.debug(f'total_points  \t= \n{total_points }')
        # logger.debug(f'net_points    \t= \n{net_points}')

        df_n_race_division_scores = pd.DataFrame({
            Col.ID: total_points_idx.get_level_values(Col.ID), # ids,
            Col.REGISTERED: registered_by_group.reindex(total_points_idx).values,
            Col.DIVISION_TYPE: total_points_idx.get_level_values(Col.DIVISION_TYPE),
            Col.DIVISION: total_points_idx.get_level_values(Col.DIVISION),
            Col.FLEET: fleet_by_group.reindex(total_points_idx).values,
            scores_all_gross_col: scores_all_gross,
            points_total_col: points_total,
            scores_all_net_col: scores_all_net,
            points_net_col: points_net,
            a81_tie_break_col: a81_tie_break,
            a82_tie_break_col: a82_tie_break,
            # canonical(SemanticCol.A81_SAILBOARD_TIE_BREAK, fleet=fleet):
            #  [tuple(discarded_scores_best_to_worst.get(i, [])) for i in total_points.index],  # type: ignore
        }) # yapf: disable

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
        if n_races == 7:
            logger.debug(f'n_races         \t= {n_races}') # yapf: disable
            logger.debug('DIVISION: df_n_race_division_scores \t= \n%s', df_n_race_division_scores.to_string(max_rows=30, float_format=lambda x: f"{x:.3f}")) # yapf: disable

        pss = ProgressiveDivisionScoreStep(fleet, n_races, df_n_race_division_scores,
                                   df_races_scored)
        return pss







@dataclass
class SeriesTeamScorer(SeriesScorer):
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

        if is_progressive_scores:
            race_nos = df_races_scoring[Col.RACE_NO].unique()
            # logger.debug(f'DIVISIONS: ================ fleet = {fleet} ================') # yapf: disable
            # logger.debug(
            #     'DIVISIONS: ================================================================================'
            # )
            # for race_no in sorted(race_nos):
            #     # Slice up to and including this race
            #     df_n_races = pd.DataFrame(df_races_scoring[df_races_scoring[
            #         Col.RACE_NO] <= race_no]).copy()
            #     n_races = int(df_n_races[Col.RACE_NO].nunique())
            #     # Compute progressive scores for this slice
            #     score_result: ProgressiveScoreStep = self.compute_progressive_scores_divisions(
            #         n_races,
            #         self._n_division_discards(series, n_races, fleet),
            #         df_n_races,
            #         fleet=fleet)
            #     score_results.add(score_result)
            # logger.debug(f'TEAM: ================ fleet = {fleet} ================') # yapf: disable
            # logger.debug(
            #     'TEAM: ================================================================================'
            # )
            # logger.debug(
            #     f'################################################################################'
            # )
            # Teams:
            for race_no in sorted(race_nos):
                # Slice up to and including this race
                df_n_races = pd.DataFrame(df_races_scoring[df_races_scoring[
                    Col.RACE_NO] <= race_no]).copy()
                n_races = int(df_n_races[Col.RACE_NO].nunique())
                # Only fleet results:
                df_n_races = df_n_races.loc[
                    df_n_races[Col.DIVISION_TYPE].eq(Col.DIVISION_TYPE_FLEET)].copy()
                # Compute progressive scores for this slice
                score_result = self.compute_progressive_scores(
                    n_races,
                    self._n_team_discards(series, n_races, fleet),
                    df_n_races,
                    fleet=fleet)
                logger.warning('FIXME: Save results')
                score_results.add(score_result)
        return score_results



    def _n_team_discards(self, series: Series, n_races: int,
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
        logger.warning('FIXME: Get team discards!')
        return n_discards


    def compute_progressive_scores(
        self,
        n_races: int,
        n_discards: int,
        df_n_races: pd.DataFrame,
        fleet: FleetType,
    ) -> "ProgressiveTeamScoreStep":
        """Calcs scores after n_races of a series factoring in discards.
        Calc either scratch or handicap scores based on fleet.
        Since Handicap Establishment Races (HER) are given maximum points,
        they get discarded naturally without special treatment.
        Then does a count back score to break overall ties.
        Complies with RRS: A2.1, A8.1 and A8.2
        :param n_races: number of races
        :param n_discards: total number of discards
        :param df_n_races: slice of N races or total.
        """
        # We add temporary data to this copy:
        df_races_scored = df_n_races.copy()
        team_group_cols = [Col.TEAM]
        # --------------------------------------------------------------
        # Canonical column names
        discard_col = canonical(SemanticCol.DISCARD_RACE, fleet=fleet)
        team_points_col = canonical(SemanticCol.POINTS_RACE_TEAM, fleet=fleet)
        points_total_col = canonical(SemanticCol.POINTS_SERIES_TOTAL,
                                     fleet=fleet)
        points_net_col = canonical(SemanticCol.POINTS_SERIES_NET, fleet=fleet)
        a81_tie_break_col = canonical(SemanticCol.A81_TIE_BREAK, fleet=fleet)
        a82_tie_break_col = canonical(SemanticCol.A82_TIE_BREAK, fleet=fleet)
        scores_all_gross_col = canonical(SemanticCol.SCORES_ALL_GROSS,
                                          fleet=fleet)
        scores_all_net_col = canonical(SemanticCol.SCORES_ALL_NET, fleet=fleet)
        rank_col = canonical(SemanticCol.RANK_SERIES, fleet=fleet)

        # --------------------------------------------------------------
        # Create team race results.
        # Note: Teams of name NA do not appear in this dataframe.
        df_team_races_scored = (
            df_races_scored[[Col.RACE_NO, Col.TEAM, Col.ID, team_points_col]]
            .groupby([Col.RACE_NO, Col.TEAM], as_index=False)
            .agg(**{            # 
                    Col.IDS_TEAM: (Col.ID, list),
                    team_points_col: (team_points_col, "first"),
                }
            )
            .sort_values([Col.RACE_NO, Col.TEAM])
        )

        # --------------------------------------------------------------
        # For a team discard candidates are everyone!
        mask_discard_candidates = pd.Series(True, index=df_team_races_scored.index)

        logger.warning('FIXME: Required?????')
        # Rank scores descending per competitor/division
        df_team_races_scored["_point_rank"] = (
            df_team_races_scored.groupby([Col.TEAM])[
                team_points_col]  #
            .rank(method="first", ascending=False))

        # Mark discard: points_rank <= n_discards
        df_team_races_scored[discard_col] = False
        df_team_races_scored.loc[mask_discard_candidates, discard_col] = (
            df_team_races_scored.loc[mask_discard_candidates,
                                "_point_rank"] <= n_discards)


        (ids, scores_all_gross, scores_all_net, a81_tie_break, a82_tie_break,
         points_total, points_net, total_points_idx) = self._create_scoring_lists(df_team_races_scored, Col.TEAM,
                                                                discard_col, team_points_col, team_group_cols)

        # logger.debug(f'n_races    \t= \n{n_races}')
        # logger.debug(f'n_discards \t= \n{n_discards}')


        df_n_race_team_scores = pd.DataFrame({
            Col.TEAM: ids,
            scores_all_gross_col: scores_all_gross,
            points_total_col: points_total,
            scores_all_net_col: scores_all_net,
            points_net_col: points_net,
            a81_tie_break_col: a81_tie_break,
            a82_tie_break_col: a82_tie_break,
        }) # yapf: disable

        df_n_race_team_scores = self._rank(n_races, df_n_race_team_scores, rank_col,
                                           points_net_col, a81_tie_break_col, a82_tie_break_col, [])

        # if n_races == 7:
        #     logger.debug(f'n_races \t= \n{n_races}') # yapf: disable
        #     logger.debug('df_n_race_team_scores \t= \n%s', df_n_race_team_scores.to_string(max_rows=20, float_format=lambda x: f"{x:.3f}")) # yapf: disable

        pss = ProgressiveTeamScoreStep(fleet, n_races, df_n_race_team_scores,
                                   df_races_scored)
        return pss
