from __future__ import annotations

import logging
import sys
from dataclasses import dataclass
from typing import TYPE_CHECKING

import numpy as np
import pandas as pd

from ..columns.canonical import Col
from ..columns.semantic import SemanticCol, canonical
from ..utils import FleetType
from .scoring_results import ProgressiveScoreStep, ScoreResults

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
class SeriesScorer:
    """Does scoring for n races of the series.
    NOT NECESSARILY ALL RACES! This enables calculation of progressive scores;
    Score up to race n including discards.
    Create an instance for each type of fleet, e.g. FleetType.HANDICAP
    Stateless: does scoring calcs but doesn't store results.
    """

    # def performance_mean_abs_deviation_DEPRECATED(self, df_race: pd.DataFrame):
    #     """Mean Absolute Deviation.
    #     Shows how well handicapping is working.
    #     Absolute Deviation is less liable to be affected by outliers than a variance-style residual.

    #     :param df_race:
    #     :returns:

    #     """
    #     # Expected vs Predicted
    #     # with pd.option_context("display.max_rows", 10, "display.max_columns", None, "display.width", 0, "display.max_colwidth", None, "display.precision", 3, "display.expand_frame_repr", False): # yapf: disable
    #     #     logger.debug(f'df_race \t= \n{df_race}') # yapf: disable
    #     deviations = (df_race[Col.PERFORMANCE_RACE_SCRATCH] -
    #                   df_race[Col.HANDICAP_PRE_RACE])
    #     mad = deviations.abs().mean()
    #     # Alternative [more robust in large fleets.]
    #     #median_residual = deviations.median()
    #     #mad = (deviations - median_residual).abs().median()
    #     return mad

    def compute_competitor_statistics(
        self,
        df_races_analysis: pd.DataFrame,
    ) -> pd.DataFrame:
        """
        Summary statistics for all valid boat times over series.
        :param series: 
        :param df_races_analysis: Handicap races (Col.RACE_NO, Col.ID) x (Field)
        :param fleet: 
        :returns: MultiIndex columns (Col.ID) x (Field, Statistic)
        """
        # with pd.option_context("display.max_rows", 10, "display.max_columns", None, "display.width", 0, "display.max_colwidth", None, "display.precision", 3, "display.expand_frame_repr", False): # yapf: disable
        #     logger.debug(f'df_races \t= \n{df_races}') # yapf: disable

        # I'd think I want this (non-valid should safely be NAs)
        #df_races = df_races_analysis.loc[df_races_analysis[Col.VALID]].copy()
        df_races = df_races_analysis.copy()

        df_stats = (
            df_races # 
            .groupby(Col.ID)
            .agg(
                **{
                Col.PERFORMANCE_RACE_SCRATCH_MEAN: (Col.PERFORMANCE_RACE_SCRATCH, "mean"),
                Col.PERFORMANCE_RACE_SCRATCH_STD_DEV: (Col.PERFORMANCE_RACE_SCRATCH, "std"),
                # Col.PERFORMANCE_RACE_SCRATCH_MEAN_ABS_DEVN: ("_deviation", lambda s: s.abs().mean()),
                Col.PERFORMANCE_RACE_HANDICAP_MEAN: (Col.PERFORMANCE_RACE_HANDICAP, "mean"),
                Col.PERFORMANCE_RACE_HANDICAP_STD_DEV: (Col.PERFORMANCE_RACE_HANDICAP, "std"),
            })
        ) # yapf: disable

        # df_series_stats.columns = [f"{col}_{stat}" for col, stat in df_series_stats.columns]

        # with pd.option_context("display.max_rows", 10, "display.max_columns", None, "display.width", 0, "display.max_colwidth", None, "display.precision", 3, "display.expand_frame_repr", False): # yapf: disable
        #     logger.debug(f'df _stats\t= \n{df_stats}') # yapf: disable
        return df_stats # type: ignore

    def compute_series_statistics(
        self,
        df_races_analysis: pd.DataFrame,
    ) -> pd.DataFrame:
        """
        Summary statistics for all boats over series when elpased times are valid.
        :param series: 
        :param df_races_analysis: Handicap races. Levels named (Col.RACE_NO, Col.ID) x (Pandas default)
        :param fleet: 
        :returns: MultiIndex levels: named (Col.RACE_NO) x unnamed (Field, Statistic)
        """
        # with pd.option_context("display.max_rows", 10, "display.max_columns", None, "display.width", 0, "display.max_colwidth", None, "display.precision", 3, "display.expand_frame_repr", False): # yapf: disable
        #     logger.debug(f'df_races_analysis \t= \n{df_races_analysis}') # yapf: disable

        # I'd think I want this (non-valid should safely be NAs)
        #df_races = df_races_analysis.loc[df_races_analysis[Col.VALID]].copy()
        df_races = df_races_analysis.copy()
        df_races["_deviation"] = (df_races[Col.PERFORMANCE_RACE_SCRATCH] - df_races[Col.HANDICAP_PRE_RACE])

        logger.warning('FIXME: This is probably better!')
        df_series_stats = (
            df_races
            .groupby(Col.RACE_NO)
            .agg(
                **{
                    Col.PERFORMANCE_RACE_SCRATCH_MEAN: (Col.PERFORMANCE_RACE_SCRATCH, "mean"),
                    Col.PERFORMANCE_RACE_SCRATCH_STD_DEV: (Col.PERFORMANCE_RACE_SCRATCH, "std"),
                    Col.PERFORMANCE_RACE_SCRATCH_MEAN_ABS_DEVN: ("_deviation", lambda s: s.abs().mean()),
                    Col.PERFORMANCE_RACE_HANDICAP_MEAN: (Col.PERFORMANCE_RACE_HANDICAP, "mean"),
                    Col.PERFORMANCE_RACE_HANDICAP_STD_DEV: (Col.PERFORMANCE_RACE_HANDICAP, "std"),
                    Col.HANDICAP_PRE_RACE_MEAN: (Col.HANDICAP_PRE_RACE, "mean"),
                    Col.HANDICAP_PRE_RACE_STD_DEV: (Col.HANDICAP_PRE_RACE, "std"),
                    Col.HANDICAP_POST_RACE_MEAN: (Col.HANDICAP_POST_RACE, "mean"),
                    Col.HANDICAP_POST_RACE_STD_DEV: (Col.HANDICAP_POST_RACE, "std"),
                 }
            )
        )

        # with pd.option_context("display.max_rows", 10, "display.max_columns", None, "display.width", 0, "display.max_colwidth", None, "display.precision", 3, "display.expand_frame_repr", False): # yapf: disable
        #     logger.debug(f'df_series_stats \t= \n{df_series_stats}') # yapf: disable
        return df_series_stats # type: ignore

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
            for race_no in sorted(race_nos):
                # Slice up to and including this race
                df_n_races = pd.DataFrame(df_races_scoring[df_races_scoring[
                    Col.RACE_NO] <= race_no]).copy()
                # Compute progressive scores for this slice
                score_result: ProgressiveScoreStep = self.compute_progressive_scores(
                    series, df_n_races, fleet=fleet)
                score_results.add(score_result)
        return score_results

    @classmethod
    def clean_tuple_fixed(cls, values, width: int = 2):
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

    @classmethod
    def compute_progressive_scores(
        cls,
        series: Series,
        df_n_races: pd.DataFrame,
        fleet: FleetType,
    ) -> "ProgressiveScoreStep":
        """Calcs scores after n_races of a series factoring in discards.
        Calc either scratch or handicap scores based on fleet.
        Since Handicap Establishment Races (HER) are given maximum points,
        they get discarded naturally without special treatment.
        Then does a count back score to break overall ties.
        Complies with RRS: A2.1, A8.1 and A8.2
        :param df_n_races: slice of N races or total.
        """
        # We add temporary data to this copy:
        df_races_scored = df_n_races.copy()
        group_cols = [Col.ID, Col.DIVISION_TYPE, Col.DIVISION]
        # --------------------------------------------------------------
        # Total number of races in the series (constant for all)
        n_races = int(df_races_scored[Col.RACE_NO].nunique())

        if fleet is FleetType.HANDICAP:
            n_discards, _ = series.handicap_settings.get_discards_allowed(
                race_count=n_races)
        else:
            n_discards = series.scratch_settings.get_discards_allowed(
                race_count=n_races)

        # --------------------------------------------------------------
        # Canonical column names
        discard_col = canonical(SemanticCol.DISCARD_RACE, fleet=fleet)
        points_col = canonical(SemanticCol.POINTS_RACE_ADJUSTED, fleet=fleet)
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
        # Note: DNE = "Disqualified, Not Excludable"... cannot discard!
        mask_discard_candidates = (df_races_scored[Col.SCORING_CODE].ne("DNE")
                                   | df_races_scored[Col.SCORING_CODE].isna())

        # Rank scores descending per competitor/division
        df_races_scored["_point_rank"] = (
            df_races_scored[mask_discard_candidates].groupby(group_cols)[
                points_col]  #
            .rank(method="first", ascending=False))

        # Mark discard: points_rank <= n_discards
        df_races_scored[discard_col] = False
        df_races_scored.loc[mask_discard_candidates, discard_col] = (
            df_races_scored.loc[mask_discard_candidates,
                                "_point_rank"] <= n_discards)

        # ==============================================================
        # Tie-break lists as pd.Series
        kept_scores_best_to_worst = (
            df_races_scored[~df_races_scored[discard_col]].
            sort_values(  # type: ignore 
                by=[
                    Col.ID, Col.DIVISION_TYPE, Col.DIVISION, points_col,
                    Col.RACE_NO
                ],
                ascending=[True, True, True, True, True]).groupby(
                    group_cols)[points_col].agg(lambda s: list(map(float, s))))

        discarded_scores_best_to_worst = (
            df_races_scored[
                df_races_scored[discard_col]].sort_values(  # type: ignore 
                    by=[
                        Col.ID, Col.DIVISION_TYPE, Col.DIVISION, points_col,
                        Col.RACE_NO
                    ],
                    ascending=[True, True, True, True,
                               True]).groupby(group_cols)[points_col].agg(
                                   lambda s: list(map(float, s))))

        all_scores_last_to_first = (
            df_races_scored.sort_values(  # type: ignore 
                by=[
                    Col.ID, Col.DIVISION_TYPE, Col.DIVISION, Col.RACE_NO,
                    points_col
                ],
                ascending=[True, True, True, False,
                           True]).groupby(group_cols)[points_col].agg(
                               lambda s: list(map(float, s))
                           )  # clean "Float64" from debug printouts
        )

        # All scores no discards:
        all_scores = (
            df_races_scored
            .sort_values( #
                by=[Col.ID, Col.DIVISION_TYPE, Col.DIVISION, Col.RACE_NO, points_col],
                ascending=[True, True, True, True, True])
            .groupby(group_cols)[points_col]
            .agg(lambda s: list(map(float, s)))
        ) # yapf: disable
        # All scores with discards:
        all_net_scores = (
            df_races_scored[~df_races_scored[discard_col]]
            .sort_values(  # type: ignore 
                by=[Col.ID, Col.DIVISION_TYPE, Col.DIVISION, Col.RACE_NO, points_col],
                ascending=[True, True, True, True, True])
            .groupby(group_cols)[points_col]
            .agg(lambda s: list(map(float, s))
            )  # clean "Float64" from debug printouts
        ) # yapf: disable
        # ==============================================================
        # Total and net points
        total_points = df_races_scored.groupby(group_cols)[points_col].sum()
        net_points = (df_races_scored[~df_races_scored[discard_col]].groupby(
            group_cols)[points_col].sum().reindex(total_points.index))
        # So we can copy across some key values:
        fleet_by_group = (
            df_races_scored.groupby(group_cols)[Col.FLEET]  # 
            .first())
        registered_by_group = (
            df_races_scored.groupby(group_cols)[Col.REGISTERED]  # 
            .first())
        # ==============================================================
        # logger.debug(f'n_races    \t= \n{n_races}')
        # logger.debug(f'n_discards \t= \n{n_discards}')
        # logger.debug(f'total_points  \t= \n{total_points }')
        # logger.debug(f'net_points    \t= \n{net_points}')

        df_n_race_scores = pd.DataFrame({
            Col.ID: total_points.index.get_level_values(Col.ID),
            Col.REGISTERED: registered_by_group.reindex(total_points.index).values,
            Col.DIVISION_TYPE: total_points.index.get_level_values(Col.DIVISION_TYPE),
            Col.DIVISION: total_points.index.get_level_values(Col.DIVISION),
            Col.FLEET: fleet_by_group.reindex(total_points.index).values,
            scores_all_gross_col: [tuple(all_scores.get(i, [])) for i in total_points.index],  # type: ignore
            points_total_col: total_points.values,
            scores_all_net_col: [tuple(all_net_scores.get(i, [])) for i in total_points.index],  # type: ignore
            points_net_col: net_points.values,
            a81_tie_break_col: [tuple(kept_scores_best_to_worst.get(i, [])) for i in total_points.index],  # type: ignore
            a82_tie_break_col: [tuple(all_scores_last_to_first.get(i, [])) for i in total_points.index],  # type: ignore
            # canonical(SemanticCol.A81_SAILBOARD_TIE_BREAK, fleet=fleet):
            #  [tuple(discarded_scores_best_to_worst.get(i, [])) for i in total_points.index],  # type: ignore
        }) # yapf: disable


        # Debug column:
        df_n_race_scores["_discarded_count"] = (
            n_races - df_n_race_scores[a81_tie_break_col].apply(len))
        # ==============================================================
        # Rank by net points + tie-breaks
        rank_group_cols = [Col.DIVISION_TYPE, Col.DIVISION]
        df_n_race_scores = df_n_race_scores.sort_values(by=[
            *rank_group_cols, points_net_col, a81_tie_break_col,
            a82_tie_break_col
        ])
        # Create a complete tuple that when sorted/ranked gives correct rank.
        df_n_race_scores[rank_col] = (list(
            zip(df_n_race_scores[points_net_col],
                df_n_race_scores[a81_tie_break_col],
                df_n_race_scores[a82_tie_break_col])))

        df_n_races = df_n_races.sort_values(
            by=[Col.DIVISION_TYPE, Col.DIVISION, Col.ID],
            ascending=[True, True, True])

        # NOTE: Sometimes? this breaks on empty tuples or pd.NA or NaN in tuples??.  They must all be float("inf") instead!
        # Get rank from tuple:
        df_n_race_scores[rank_col] = (df_n_race_scores.groupby(
            [Col.DIVISION_TYPE, Col.DIVISION],
            sort=False)[rank_col].rank(method="min").astype(int))

        # --------------------------------------------------------------
        # Sort for diagnostic viewing
        df_n_race_scores = df_n_race_scores.sort_values(
            by=[
                Col.DIVISION_TYPE, Col.DIVISION, points_net_col,
                a81_tie_break_col, a82_tie_break_col
            ],
            ascending=[True, True, True, True, True]  # lowest points first
        )
        # with pd.option_context("display.max_rows", None, "display.max_columns", None, "display.width", 0, "display.max_colwidth", None, "display.precision", 3, "display.expand_frame_repr", False): # yapf: disable
        #     logger.debug(f'df_slice_scores \t= \n{df_n_race_scores}')
        #     logger.debug(f'n_races \t= {n_races}')
        # logger.warning('FIXME: Remove PDB!')
        # import pdb; pdb.set_trace()  #### FIXME PDB #### yapf: disable


        # ==============================================================
        # Attach fleet info
        # df_n_race_scores.attrs["fleet"] = fleet

        pss = ProgressiveScoreStep(fleet, n_races, df_n_race_scores,
                                   df_races_scored)
        return pss
