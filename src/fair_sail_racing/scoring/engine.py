from __future__ import annotations

import logging
import pdb
import sys
from dataclasses import dataclass, field
from functools import cmp_to_key
from typing import TYPE_CHECKING

import pandas as pd

from ..columns.canonical import Col
from ..columns.semantic import SemanticCol, canonical
from ..utils import FleetType
from .result import ScoreResult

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
    series: Series
    fleet: FleetType = field(init=False)  # OR FleetType.HANDICAP
    # df_scores: pd.DataFrame = field(init=False)  # scores for full series.

    # def __post_init__(self):
    #     self.fleet_prefix = "Handicap " if self.fleet == FleetType.HANDICAP else ""
    @property
    def fleet_prefix(self):
        return "Handicap " if self.fleet == FleetType.HANDICAP else ""

    def compute_series_scores_JUNK(
        self,
        df_all_races: pd.DataFrame,
        is_progressive_scores: bool = True,
    ) -> "ScoreResult":
        """
        Calc series scores and progressive scores for scratch or handicap based on self.fleet.
        Mutates df_all_races by adding progressive series columns.

        :param is_progressive_scores: True, do full progressive score calcs. False for debugging with less recomputes and printout.
        """
        # --------------------------------------------------------------
        # Define series columns for fleet/divisions
        pts_race_adjusted_col = canonical(SemanticCol.POINTS_RACE_ADJUSTED,
                                          fleet=self.fleet)
        pts_series_col = canonical(SemanticCol.POINTS_SERIES_NET,
                                   fleet=self.fleet)
        rank_series_col = canonical(SemanticCol.RANK_SERIES, fleet=self.fleet)

        # Ensure df is sorted for cumulative calculations
        df_all_races = df_all_races.sort_values([Col.ID, Col.RACE_NO])

        # Initialise new columns
        df_all_races[pts_series_col] = pd.Series(pd.NA,
                                                 index=df_all_races.index,
                                                 dtype="Float64")
        df_all_races[rank_series_col] = pd.Series(pd.NA,
                                                  index=df_all_races.index,
                                                  dtype="Int64")

        # --------------------------------------------------------------
        logger.warning(
            'FIXME: Needs work.  Ignore this method. See compute_progressive_scores'
        )
        # Compute progressive scores vectorized
        if is_progressive_scores:
            # Progressive (cumulative) points per competitor per group
            df_all_races[pts_series_col] = (df_all_races.groupby(
                [Col.ID, Col.DIVISION_TYPE,
                 Col.DIVISION])[pts_race_adjusted_col].cumsum())

        # --------------------------------------------------------------
        # Compute ranks per race, per group
        # Low points = better rank
        df_all_races[rank_series_col] = (df_all_races.groupby([
            Col.RACE_NO, Col.DIVISION_TYPE, Col.DIVISION
        ])[pts_series_col].rank(method="min", ascending=True).astype("Int64"))

        # --------------------------------------------------------------
        # Optional: prepare df_progressive_scores for debug/inspection
        df_progressive_scores = df_all_races.copy()
        df_progressive_scores.set_index([Col.RACE_NO, Col.ID], inplace=True)
        # Shift POINTS_RACE_ADJUSTED to far left for context
        pts_race_adjusted_col = canonical(SemanticCol.POINTS_RACE_ADJUSTED,
                                          fleet=self.fleet)
        cols = [pts_race_adjusted_col] + [
            c for c in df_progressive_scores.columns
            if c != pts_race_adjusted_col
        ]
        df_progressive_scores = df_progressive_scores[cols]

        with pd.option_context("display.max_rows", None, "display.max_columns",
                               None, "display.width", 0,
                               "display.max_colwidth", None,
                               "display.precision", 3,
                               "display.expand_frame_repr", False):
            logger.debug(
                f'df_progressive_scores \t= \n{df_progressive_scores}')

        # --------------------------------------------------------------
        # Return final series scores object
        final_result = self.compute_progressive_scores(df_all_races)
        return final_result

    def compute_series_scores(
        self,
        df_all_races: pd.DataFrame,
        is_progressive_scores: bool = True,
    ) -> ScoreResult:
        """Calc series scores and progressive scores for scratch or handicap based on self.fleet.
        Mutates df_all_races by adding progressive series columns.
        
        :param is_progressive_scores: True, do full progressive score calcs. False for debugging with less recomputes and printout.
        """

        pts_series_col = canonical(SemanticCol.POINTS_SERIES_NET,
                                   fleet=self.fleet)
        rank_series_col = canonical(SemanticCol.RANK_SERIES, fleet=self.fleet)

        df_all_races = df_all_races.sort_index()

        # Initialise new columns
        df_all_races[pts_series_col] = pd.Series(pd.NA,
                                                 index=df_all_races.index,
                                                 dtype="Float64")
        df_all_races[rank_series_col] = pd.Series(pd.NA,
                                                  index=df_all_races.index,
                                                  dtype="Int64")

        df_list = []
        df_progressive_scores = pd.DataFrame()

        # --------------------------------------------------------------
        pts_race_adjusted_col = canonical(SemanticCol.POINTS_RACE_ADJUSTED,
                                          fleet=self.fleet)

        if is_progressive_scores:
            # Keep RACE_NO and ID as columns
            race_nos = df_all_races[Col.RACE_NO].unique()
            df_list: list[pd.DataFrame] = []

            for race_no in sorted(race_nos):
                # Slice up to and including this race
                df_slice = pd.DataFrame(
                    df_all_races[df_all_races[Col.RACE_NO] <= race_no]).copy()

                with pd.option_context("display.max_rows", 10, "display.max_columns", None, "display.width", 0, "display.max_colwidth", None, "display.precision", 3, "display.expand_frame_repr", False): # yapf: disable
                    logger.debug(f'df_slice for race {race_no} = \n{df_slice}')

                # Compute progressive scores for this slice
                score_result = self.compute_progressive_scores(df_slice)

                # Write back progressive points and ranks to df_all_races
                # Merge on RACE_NO and ID to align
                df_all_races = df_all_races.merge(
                    score_result.df_scores[[pts_series_col,
                                            rank_series_col]].reset_index(),
                    on=[Col.RACE_NO, Col.ID],
                    how="left",
                    suffixes=('', '_prog'))
                df_all_races[pts_series_col] = df_all_races[pts_series_col +
                                                            '_prog']
                df_all_races[rank_series_col] = df_all_races[rank_series_col +
                                                             '_prog']
                df_all_races.drop(columns=[
                    pts_series_col + '_prog', rank_series_col + '_prog'
                ],
                                  inplace=True)

                # Prepare df for concatenation: keep RACE_NO and ID as columns
                df_scores_copy = score_result.df_scores.reset_index()
                df_list.append(df_scores_copy)

            # Concatenate all slices for progressive scores
            df_progressive_scores = pd.concat(df_list, ignore_index=True)

            # Ensure points adjusted column is visible first
            df_progressive_scores = df_progressive_scores.merge(
                df_all_races[[Col.RACE_NO, Col.ID, pts_race_adjusted_col]],
                on=[Col.RACE_NO, Col.ID],
                how="left")
            cols = [pts_race_adjusted_col] + [
                c for c in df_progressive_scores.columns
                if c != pts_race_adjusted_col
            ]
            df_progressive_scores = df_progressive_scores[cols]

    # if is_progressive_scores:
    #         race_levels = df_all_races.index.get_level_values(Col.RACE_NO)
    #         race_nos = race_levels.unique()

    #         for race_no in race_nos:
    #             # slice up to and including this race
    #             mask = race_levels <= race_no
    #             df_slice = df_all_races.loc[mask]

    #             with pd.option_context("display.max_rows", 10, "display.max_columns", None, "display.width", 0, "display.max_colwidth", None, "display.precision", 3, "display.expand_frame_repr", False): # yapf: disable
    #                 logger.debug(f'df_slice \t= \n{df_slice}')

    #             # compute progressive scores for this slice
    #             score_result = self.compute_progressive_scores(df_slice)

    #             # Write back scores and ranks to df_all_races
    #             idx = pd.IndexSlice[race_no, :]
    #             ids = df_all_races.loc[idx].index.get_level_values(Col.ID)

    #             # Reindex to match df_all_races order
    #             df_all_races.loc[idx, pts_series_col] = score_result.df_scores[
    #                 pts_series_col].reindex(ids)
    #             df_all_races.loc[idx,
    #                              rank_series_col] = score_result.df_scores[
    #                                  rank_series_col].reindex(ids)

    #             # Prepare df for concatenation: add Race number as column
    #             df_scores_copy = score_result.df_scores.copy()
    #             df_scores_copy[Col.RACE_NO] = race_no
    #             df_scores_copy[
    #                 Col.ID] = df_scores_copy.index  # ensure ID is a column
    #             df_list.append(df_scores_copy)

    #             # Concatenate all slices and set MultiIndex
    #             df_progressive_scores = pd.concat(df_list, ignore_index=True)
    #             df_progressive_scores.set_index([Col.RACE_NO, Col.ID],
    #                                             inplace=True)

    #     # --------------------------------------------------------------
    #     pts_race_adjusted_col = canonical(SemanticCol.POINTS_RACE_ADJUSTED,
    #                                       fleet=self.fleet)
    #     # Include to see the points that progressive scores are based on:
    #     df_progressive_scores = (df_progressive_scores.reset_index().merge(
    #         df_all_races[[pts_race_adjusted_col]].reset_index(),
    #         on=[Col.RACE_NO, Col.ID],
    #         how="left").set_index([Col.RACE_NO, Col.ID]))
    #     # Shift it to far left:
    #     cols = [pts_race_adjusted_col] + [
    #         c for c in df_progressive_scores.columns
    #         if c != pts_race_adjusted_col
    #     ]
    #     df_progressive_scores = df_progressive_scores[cols]
    # --------------------------------------------------------------

    # Final result for all races.
        final_result = self.compute_progressive_scores(
            df_all_races)
        if is_progressive_scores:
            with pd.option_context("display.max_rows", None, "display.max_columns", None, "display.width", 0, "display.max_colwidth", None, "display.precision", 3, "display.expand_frame_repr", False): # yapf: disable
                logger.debug(f'df_progressive_scores \t= \n{df_progressive_scores}')
        with pd.option_context("display.max_rows", 10, "display.max_columns", None, "display.width", 0, "display.max_colwidth", None, "display.precision", 3, "display.expand_frame_repr", False): # yapf: disable
            logger.debug(f'final_result \t= \n{final_result}')
        return final_result

    def compute_group_series_scores(
        self,
        #df_races_slice: pd.DataFrame,
        df,
    ):
        logger.warning('FIXME: Only works on teams!!!')
        TEAM_POINTS = canonical(SemanticCol.TEAM_POINTS, fleet=self.fleet)

        # with pd.option_context("display.max_rows", None, "display.max_columns", None, "display.width", 0, "display.max_colwidth", None, "display.precision", 3, "display.expand_frame_repr", False): # yapf: disable
        #     logger.debug(f'df \t= \n{df}')

        n_races = df.index.get_level_values(0).nunique()

        if not self.series.handicap_settings:
            raise ValueError("Handicap settings are missing!")

        if self.fleet is FleetType.HANDICAP:
            n_discards, _ = self.series.handicap_settings.get_discards_allowed(
                race_count=n_races)
        else:
            n_discards = self.series.scratch_settings.get_discards_allowed( # pyright: ignore 
                race_count=n_races)

        logger.warning('FIXME: Hardwired for testing!!!!!!')
        n_discards = 1
        logger.debug(f'n_discards \t= \n{n_discards}')

        discard_col = canonical(SemanticCol.DISCARD_RACE, fleet=self.fleet)
        points_adjusted_col = TEAM_POINTS  # canonical(SemanticCol.CORRECTED_RACE_POINTS, fleet=self.fleet)

        group_levels = [Col.GROUPING, Col.DIVISION]
        # --- ensure sorted for deterministic ranking ---
        df = df.sort_index()

        # ++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++
        # --- mark discards ---
        def mark_discards(s: pd.Series) -> pd.Series:
            n = len(s)
            n_disc = n_discards
            if n_disc == 0:
                return pd.Series(False, index=s.index)
            ranks = s.rank(method="first", ascending=False)
            return ranks <= n_disc

        # ++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++
        df[discard_col] = (df.groupby(
            level=group_levels)[points_adjusted_col].transform(mark_discards))

        # --- net points ---
        df["net_points"] = df[points_adjusted_col].where(~df[discard_col], 0)

        # --- series totals ---
        df_series = (df.groupby(level=group_levels).agg(
            total_points=("net_points", "sum"),
            races=(points_adjusted_col, "size"),
            discards=(discard_col, "sum"),
        ))

        # --- ranking within each grouping ---
        df_series["rank"] = (df_series.groupby(
            level=Col.GROUPING)["total_points"].rank(method="min"))

        # with pd.option_context("display.max_rows", None, "display.max_columns", None, "display.width", 0, "display.max_colwidth", None, "display.precision", 3, "display.expand_frame_repr", False): # yapf: disable
        #     logger.debug(f'df \t= \n{df}')
        #     logger.debug(f'df_series \t= \n{df_series}')

        return df, df_series

    def compute_group_scores_OLD(
        self,
        df_races: pd.DataFrame,
        group: Col = Col.CLUB,
        max_points: int = 0,
        n_group_scored: int = 5,
    ):
        """Calcs scores according to a given group given in df_competitors.
        Boats must be registered.
        This method works on a series or on a race.

        :param df: multi-index [Col.RACE_NO, Col.ID]
        :param  group: Group column in Competitors sheet, e.g. Col.CLUB
        :param max_points: points for make-up members if numbers < min_group_number
        :param n_group_scored: number of group competitors counted.
        :returns: 

        """
        RANK_WITHIN_GROUP = "_in_group_rank"
        COUNTED = "group_counted"

        # Add grouping column to copy of races:
        df_races = df_races.join(
            self.series.df_competitors[[group,
                                        Col.REGISTERED]], on=Col.ID).copy()
        race_level = df_races.index.get_level_values(Col.RACE_NO)

        mask_registered = df_races[Col.REGISTERED]  # .fillna(False)
        df_group = df_races.groupby([Col.RACE_NO, group])
        # --- Rank only registered boats
        df_races[RANK_WITHIN_GROUP] = (
            df_races[Col.POINTS_RACE_SCRATCH_ADJUSTED].where(mask_registered).groupby(
                [race_level, df_races[group]]).rank(method="first").astype("Int64"))

        # --- Count only registered boats in top N
        df_races[COUNTED] = df_races[Col.POINTS_RACE_SCRATCH_ADJUSTED].where(
            (df_races[RANK_WITHIN_GROUP] <= n_group_scored) & mask_registered)
        # --- Sum counted points
        group_score = df_group[COUNTED].sum(min_count=1)
        # --- Count registered boats only
        group_counts = pd.Series(df_group[Col.REGISTERED].sum(min_count=1))
        missing = (n_group_scored - group_counts).clip(lower=0)
        group_score = group_score + missing * max_points
        #
        df_group_score = pd.DataFrame(group_score)
        with pd.option_context("display.max_rows", 30, "display.max_columns", None, "display.width", 0, "display.max_colwidth", None, "display.precision", 3, "display.expand_frame_repr", False): # yapf: disable
            logger.debug(f'df_races \t= \n{df_races}')
            logger.debug(f'df_group_score \t= \n{df_group_score}')
            logger.debug(f'missing    \t=\n{missing}')
        return df_races


    def compute_progressive_scores(
            self, df_races_slice: pd.DataFrame) -> "ScoreResult":
        """Calcs scores after n_races of a series factoring in discards.
        Calc either scratch or handicap scores based on self.fleet.
        Since Handicap Establishment Races (HER) are given maximum points,
        they get discarded naturally without special treatment.
        Then does a count back score to break overall ties.
        Complies with RRS: A2.1, A8.1 and A8.2
        :param df_races_slice: slice of N races or total.
        """
        df_races = df_races_slice.copy()

        # --------------------------------------------------------------
        # Total number of races in the series (constant for all)
        n_races = int(df_races[Col.RACE_NO].nunique())

        if self.fleet is FleetType.HANDICAP:
            n_discards, _ = self.series.handicap_settings.get_discards_allowed(
                race_count=n_races)
        else:
            n_discards = self.series.scratch_settings.get_discards_allowed(
                race_count=n_races)

        # --------------------------------------------------------------
        # Canonical column names
        discard_col = canonical(SemanticCol.DISCARD_RACE, fleet=self.fleet)
        points_col = canonical(SemanticCol.POINTS_RACE_ADJUSTED, fleet=self.fleet)
        points_total_col = canonical(SemanticCol.POINTS_SERIES_TOTAL, fleet=self.fleet)
        points_net_col = canonical(SemanticCol.POINTS_SERIES_NET, fleet=self.fleet)
        a81_tie_break_col = canonical(SemanticCol.A81_TIE_BREAK, fleet=self.fleet)
        a82_tie_break_col = canonical(SemanticCol.A82_TIE_BREAK, fleet=self.fleet)
        rank_col = canonical(SemanticCol.RANK_SERIES, fleet=self.fleet)

        # --------------------------------------------------------------
        # Compute discard order per competitor per division
        mask_discard_candidates = df_races[Col.SCORING_CODE] != "DNE"

        logger.warning('FIXME: NEW WAY...')
        # Rank scores descending per competitor/division
        df_races["_point_rank"] = df_races[mask_discard_candidates].groupby(
            [Col.ID, Col.DIVISION_TYPE, Col.DIVISION]
        )[points_col].rank(method="first", ascending=False)

        # Mark discard: points_rank <= n_discards
        df_races[discard_col] = False
        df_races.loc[mask_discard_candidates, discard_col] = (
            df_races.loc[mask_discard_candidates, "_point_rank"] <= n_discards
        )

        logger.warning('FIXME: OLD WAY...')
        df_races["_discard_order"] = (
            df_races.loc[mask_discard_candidates]
            .sort_values(
                by=[Col.ID, Col.DIVISION_TYPE, Col.DIVISION, points_col, Col.RACE_NO],
                ascending=[True, True, True, False, True]
            )
            .groupby([Col.ID, Col.DIVISION_TYPE, Col.DIVISION])
            .cumcount()
        )

        # df_races[discard_col] = False
        # df_races.loc[mask_discard_candidates, discard_col] = \
        #     df_races.loc[mask_discard_candidates, "_discard_order"] < n_discards

        # ==============================================================
        # Tie-break lists as pd.Series
        kept_scores_best_to_worst = (
            df_races[~df_races[discard_col]]
            .sort_values(
                by=[Col.ID, Col.DIVISION_TYPE, Col.DIVISION, points_col, Col.RACE_NO],
                ascending=[True, True, True, True, True]
            )
            .groupby([Col.ID, Col.DIVISION_TYPE, Col.DIVISION])[points_col]
            .agg(lambda s: list(map(float, s)))
        )

        discarded_scores_best_to_worst = (
            df_races[df_races[discard_col]]
            .sort_values(
                by=[Col.ID, Col.DIVISION_TYPE, Col.DIVISION, points_col, Col.RACE_NO],
                ascending=[True, True, True, True, True]
            )
            .groupby([Col.ID, Col.DIVISION_TYPE, Col.DIVISION])[points_col]
            .agg(lambda s: list(map(float, s)))
        )

        all_scores_last_to_first = (
            df_races
            .sort_values(
                by=[Col.ID, Col.DIVISION_TYPE, Col.DIVISION, Col.RACE_NO, points_col],
                ascending=[True, True, True, False, True]
            )
            .groupby([Col.ID, Col.DIVISION_TYPE, Col.DIVISION])[points_col]
            .agg(lambda s: list(map(float, s)))
        )

        all_net_scores = (
            df_races[~df_races[discard_col]]
            .sort_values(
                by=[Col.ID, Col.DIVISION_TYPE, Col.DIVISION, Col.RACE_NO, points_col],
                ascending=[True, True, True, True, True]
            )
            .groupby([Col.ID, Col.DIVISION_TYPE, Col.DIVISION])[points_col]
            .agg(lambda s: list(map(float, s)))
        )

        # ==============================================================
        # Total and net points
        total_points = df_races.groupby([Col.ID, Col.DIVISION_TYPE, Col.DIVISION])[points_col].sum()
        net_points = df_races[~df_races[discard_col]].groupby(
            [Col.ID, Col.DIVISION_TYPE, Col.DIVISION])[points_col].sum()

        # ==============================================================
        # Build df_slice_scores
        idx = total_points.index  # MultiIndex (ID, DIVISION_TYPE, DIVISION)
        all_net_scores_col = canonical(SemanticCol.ALL_NET_SCORES, fleet=self.fleet)

        df_slice_scores = pd.DataFrame({
            points_total_col: total_points,
            points_net_col: net_points,
            all_net_scores_col: [tuple(all_net_scores.get(i, [])) for i in idx],
            a81_tie_break_col: [tuple(kept_scores_best_to_worst.get(i, [])) for i in idx],
            a82_tie_break_col: [tuple(all_scores_last_to_first.get(i, [])) for i in idx],
            canonical(SemanticCol.A81_SAILBOARD_TIE_BREAK, fleet=self.fleet):
                [tuple(discarded_scores_best_to_worst.get(i, [])) for i in idx],
        }, index=idx)

        # Optional debug columns
        df_slice_scores["_discarded_count"] = df_slice_scores[a81_tie_break_col].apply(len)
        logger.warning('FIXME: Uncomment')
        # df_slice_scores["_counted_count"] = df_races.groupby(
        #     [Col.ID, Col.DIVISION_TYPE, Col.DIVISION])[~df_races[discard_col]].sum()

        # ==============================================================
        # Rank by net points + tie-breaks
        df_slice_scores = df_slice_scores.sort_values(
            by=[points_net_col, a81_tie_break_col, a82_tie_break_col]
        )
        df_slice_scores[rank_col] = (
            list(zip(df_slice_scores[points_net_col],
                     df_slice_scores[a81_tie_break_col],
                     df_slice_scores[a82_tie_break_col]))
        )
        # --------------------------------------------------------------
        # # Sort by index first (ID, DIVISION_TYPE, DIVISION) to stabilize order
        # df_slice_scores = df_slice_scores.sort_index()

        # # Then sort by points and tie-breaks
        # df_slice_scores = df_slice_scores.sort_values(
        #     by=[points_net_col, a81_tie_break_col, a82_tie_break_col],
        #     ascending=[True, True, True]  # lowest points first
        # )
        # Sort for diagnostic viewing
        df_slice_scores = df_slice_scores.sort_values(
            by=[Col.DIVISION_TYPE, Col.DIVISION, points_net_col, a81_tie_break_col, a82_tie_break_col],
            ascending=[True, True, True, True, True]  # lowest points first
        )
        with pd.option_context("display.max_rows", None, "display.max_columns", None, "display.width", 0, "display.max_colwidth", None, "display.precision", 3, "display.expand_frame_repr", False): # yapf: disable
            logger.debug(f'df_slice_scores \t= \n{df_slice_scores}')
            logger.debug(f'n_races \t= {n_races}')
        logger.warning('FIXME: Remove PDB!')
        import pdb; pdb.set_trace()  #### FIXME PDB #### yapf: disable

        logger.warning('FIXME: Uncomment/..')
        # df_slice_scores[rank_col] = pd.Series(df_slice_scores[rank_col]).rank(method="min").astype(int)

        # ==============================================================
        # Attach fleet info
        df_slice_scores.attrs["fleet"] = self.fleet

        # Return ScoreResult
        sr = ScoreResult(
             n_races_scored=n_races,
             df_scores=df_slice_scores,
             df_discards=pd.DataFrame(df_races[[discard_col]]),
             fleet=self.fleet
        )
        return sr

    # def compute_progressive_scores(
    #         self, df_races: pd.DataFrame) -> "ScoreResult":
    #     """Calcs scores after n_races of a series factoring in discards.
    #     Calc either scratch or handicap scores based on self.fleet
    #     Since Handicap Establishment Races (HER) are given maximum points,
    #     they get discarded naturally without special treatment.
    #     Then does a count back score to break overall ties.
    #     Complies with RRS: A2.1, A8.1 and A8.2
    #     """
    #     df_races = df_races.copy()

    #     # Long format: count races per competitor per group
    #     n_races = df_races.groupby([Col.ID, Col.DIVISION_TYPE, Col.DIVISION])[Col.RACE_NO].nunique().max()

    #     if self.fleet is FleetType.HANDICAP:
    #         n_discards, _ = self.series.handicap_settings.get_discards_allowed(
    #             race_count=n_races)
    #     else:
    #         n_discards = self.series.scratch_settings.get_discards_allowed(
    #             race_count=n_races)

    #     # --------------------------------------------------------------
    #     discard_col = canonical(SemanticCol.DISCARD_RACE, fleet=self.fleet)
    #     points_col = canonical(SemanticCol.POINTS_RACE_ADJUSTED, fleet=self.fleet)
    #     points_total_col = canonical(SemanticCol.POINTS_SERIES_TOTAL, fleet=self.fleet)
    #     points_net_col = canonical(SemanticCol.POINTS_SERIES_NET, fleet=self.fleet)
    #     a81_tie_break_col = canonical(SemanticCol.A81_TIE_BREAK, fleet=self.fleet)
    #     a82_tie_break_col = canonical(SemanticCol.A82_TIE_BREAK, fleet=self.fleet)
    #     rank_col = canonical(SemanticCol.RANK_SERIES, fleet=self.fleet)
    #     # --------------------------------------------------------------

    #     # ------------------------
    #     # Compute discard order per competitor per group
    #     mask_discard_candidates = df_races[Col.SCORING_CODE] != "DNE"
    #     df_races["_discard_order"] = (
    #         df_races[mask_discard_candidates]
    #         .sort_values(by=[Col.ID, Col.DIVISION_TYPE, Col.DIVISION, points_col, Col.RACE_NO],
    #                      ascending=[True, True, True, False, True])
    #         .groupby([Col.ID, Col.DIVISION_TYPE, Col.DIVISION])
    #         .cumcount()
    #     ) # yapf: disable
    #     df_races[discard_col] = False
    #     df_races.loc[mask_discard_candidates, discard_col] = \
    #         df_races.loc[mask_discard_candidates, "_discard_order"] < n_discards

    #     # ==============================================================
    #     # Tie-break lists as pd.Series
    #     kept_scores_best_to_worst = (
    #         df_races[~df_races[discard_col]]
    #         .sort_values(by=[Col.ID, Col.DIVISION_TYPE, Col.DIVISION, points_col, Col.RACE_NO],
    #                      ascending=[True, True, True, True, True])
    #         .groupby([Col.ID, Col.DIVISION_TYPE, Col.DIVISION])[points_col]
    #         .agg(lambda s: list(map(float, s)))
    #     ) # yapf: disable

    #     discarded_scores_best_to_worst = (
    #         df_races[df_races[discard_col]]
    #         .sort_values(by=[Col.ID, Col.DIVISION_TYPE, Col.DIVISION, points_col, Col.RACE_NO],
    #                      ascending=[True, True, True, True, True])
    #         .groupby([Col.ID, Col.DIVISION_TYPE, Col.DIVISION])[points_col]
    #         .agg(lambda s: list(map(float, s)))
    #     ) # yapf: disable

    #     all_scores_last_to_first = (
    #         df_races
    #         .sort_values(by=[Col.ID, Col.DIVISION_TYPE, Col.DIVISION, Col.RACE_NO, points_col],
    #                      ascending=[True, True, True, False, True])
    #         .groupby([Col.ID, Col.DIVISION_TYPE, Col.DIVISION])[points_col]
    #         .agg(lambda s: list(map(float, s)))
    #     ) # yapf: disable

    #     all_net_scores = (
    #         df_races[~df_races[discard_col]]
    #         .sort_values(by=[Col.ID, Col.DIVISION_TYPE, Col.DIVISION, Col.RACE_NO, points_col],
    #                      ascending=[True, True, True, True, True])
    #         .groupby([Col.ID, Col.DIVISION_TYPE, Col.DIVISION])[points_col]
    #         .agg(lambda s: list(map(float, s)))
    #     ) # yapf: disable

    #     # ==============================================================
    #     # Total and net points
    #     total_points = df_races.groupby([Col.ID, Col.DIVISION_TYPE, Col.DIVISION])[points_col].sum()
    #     net_points = df_races[~df_races[discard_col]].groupby(
    #         [Col.ID, Col.DIVISION_TYPE, Col.DIVISION])[points_col].sum()

    #     # ==============================================================
    #     # Build df_slice_scores
    #     idx = total_points.index  # MultiIndex (ID, DIVISION_TYPE, DIVISION)
    #     all_net_scores_col = canonical(SemanticCol.ALL_NET_SCORES, fleet=self.fleet)

    #     df_slice_scores = pd.DataFrame({
    #         points_total_col: total_points,
    #         points_net_col: net_points,
    #         all_net_scores_col: [tuple(all_net_scores.get(i, [])) for i in idx],
    #         a81_tie_break_col: [tuple(kept_scores_best_to_worst.get(i, [])) for i in idx],
    #         a82_tie_break_col: [tuple(all_scores_last_to_first.get(i, [])) for i in idx],
    #         canonical(SemanticCol.A81_SAILBOARD_TIE_BREAK, fleet=self.fleet):
    #             [tuple(discarded_scores_best_to_worst.get(i, [])) for i in idx],
    #     }, index=idx) # yapf: disable

    #     # Optional debug columns
    #     df_slice_scores["_discarded_count"] = df_slice_scores[a81_tie_break_col].apply(len)
    #     df_slice_scores["_counted_count"] = df_races.groupby(
    #         [Col.ID, Col.DIVISION_TYPE, Col.DIVISION])[~df_races[discard_col]].sum()

    #     # ==============================================================
    #     # Rank by net points + tie-breaks
    #     df_slice_scores = df_slice_scores.sort_values(
    #         by=[points_net_col, a81_tie_break_col, a82_tie_break_col]
    #     )
    #     df_slice_scores[rank_col] = (
    #         list(zip(df_slice_scores[points_net_col],
    #                  df_slice_scores[a81_tie_break_col],
    #                  df_slice_scores[a82_tie_break_col]))
    #     )
    #     df_slice_scores[rank_col] = pd.Series(df_slice_scores[rank_col]).rank(method="min").astype(int)

    #     # ==============================================================
    #     # Attach fleet info
    #     df_slice_scores.attrs["fleet"] = self.fleet

    #     # Return
    #     sr = ScoreResult(
    #          n_races_scored=n_races,
    #          df_scores=df_slice_scores,
    #          df_discards=pd.DataFrame(df_races[[discard_col]]),
    #          fleet=self.fleet
    #     )
    #     return sr


    def compute_progressive_scores_OLD_WIDE_GROUPS(
            self, df_races_slice: pd.DataFrame) -> ScoreResult:
        """Calcs scores after n_races of a series factoring in discards.
        Calc either scratch or handicap scores based on self.fleet
        Since Handicap Establishment Races (HER) are given maximum points,
        they get dicarded naturally without special treatment.
        Then does a count back score to break overall ties.
        Complies with RRS: A2.1, A8.1 and A8.2
        """
        df_races_slice = df_races_slice.copy()
        n_races = df_races_slice.index.get_level_values(Col.RACE_NO).nunique()
        # n_races = df_races_slice.index.get_level_values(0).nunique()
        # logger.debug(f'n_races \t= {n_races}')
        # self.fleet_prefix = "Handicap " if self.fleet == FleetType.HANDICAP else ""
        if self.fleet is FleetType.HANDICAP:
            n_discards, _ = self.series.handicap_settings.get_discards_allowed(
                race_count=n_races)
        else:
            n_discards = self.series.scratch_settings.get_discards_allowed(
                race_count=n_races)
        # --------------------------------------------------------------
        discard_col = canonical(SemanticCol.DISCARD_RACE, fleet=self.fleet)
        points_col = canonical(SemanticCol.POINTS_RACE_ADJUSTED, fleet=self.fleet)
        points_total_col = canonical(SemanticCol.POINTS_SERIES_TOTAL, fleet=self.fleet)
        points_net_col = canonical(SemanticCol.POINTS_SERIES_NET, fleet=self.fleet)
        a81_tie_break_col = canonical(SemanticCol.A81_TIE_BREAK, fleet=self.fleet)
        a82_tie_break_col = canonical(SemanticCol.A82_TIE_BREAK, fleet=self.fleet)
        rank_col = canonical(SemanticCol.RANK_SERIES, fleet=self.fleet)
        # --------------------------------------------------------------

        logger.warning('FIXME: Check this DNE thing.  DNR???')
        mask_discard_candidates = df_races_slice[Col.SCORING_CODE] != "DNE"
        df_races_slice["_discard_order"] = (
            df_races_slice[mask_discard_candidates]
            .sort_values(by=[Col.ID, points_col, Col.RACE_NO], # pyright: ignore 
                         ascending=[True, False, True])
            .groupby(level=Col.ID)
            .cumcount()
        )
        df_races_slice[discard_col] = False
        df_races_slice.loc[mask_discard_candidates, discard_col] = df_races_slice["_discard_order"] < n_discards

        # ==============================================================
        # Tie-break lists as pd.Series
        kept_scores_best_to_worst = (
            df_races_slice[~df_races_slice[discard_col]]  # only non discarded races
            .sort_values(by=[Col.ID, points_col, Col.RACE_NO], ascending=[True, True, True]) # pyright: ignore 
            .groupby(Col.ID)[points_col]
            .agg(lambda s: list(map(float, s)))  # map float over the Series, then make list
        )
        # Sailboard criteria:
        discarded_scores_best_to_worst = (
            df_races_slice[df_races_slice[discard_col]]  # only discarded races
            .sort_values(by=[Col.ID, points_col, Col.RACE_NO], ascending=[True, True, True]) # pyright: ignore
            .groupby(Col.ID)[points_col]
            .agg(lambda s: list(map(float, s)))  # map float over the Series, then make list
        )
        # logger.debug(f'discarded_scores \t= \n{discarded_scores_best_to_worst}')

        all_scores_last_to_first = (
            df_races_slice
            .sort_values(by=[Col.ID, Col.RACE_NO, points_col], ascending=[True, False, True])
            .groupby(Col.ID)[points_col]
            .agg(lambda s: list(map(float, s)))  # map float over the Series, then make list
        )
        # All scores (without discards) should sum to net_points
        all_net_scores = (
            df_races_slice[~df_races_slice[discard_col]] # pyright: ignore 
            .sort_values(by=[Col.ID, Col.RACE_NO, points_col], ascending=[True, True, True])
            .groupby(Col.ID)[points_col]
            .agg(lambda s: list(map(float, s)))  # map float over the Series, then make list
        )
        # ==============================================================
        # Total points (all races)
        total_points = df_races_slice.groupby(Col.ID)[points_col].sum()

        net_points = (
            df_races_slice[~df_races_slice[discard_col]] # pyright: ignore 
            # .sort_values(by=[Col.ID, Col.RACE_NO, points_col], ascending=[True, True, True])
            .groupby(Col.ID)[points_col]
            .sum()
        )
        # ==============================================================

        boats = df_races_slice.index.get_level_values(Col.ID).unique()
        # logger.warning('FIXME: Remove PDB!')
        # import pdb; pdb.set_trace()  #### FIXME PDB #### yapf: disable
        all_net_scores_col = canonical(SemanticCol.ALL_NET_SCORES, fleet=self.fleet)

        df_slice_scores = pd.DataFrame({
            points_total_col: total_points,
            points_net_col: net_points,
            all_net_scores_col: [tuple(all_net_scores.get(b, []))  # type: ignore 
                for b in boats],# (all_net_scores), # tuple for consistency
            a81_tie_break_col:
                [tuple(kept_scores_best_to_worst.get(b, []))  # type: ignore 
                for b in boats],
            a82_tie_break_col: [tuple(
                all_scores_last_to_first.get(b, [])) #  type: ignore 
                            for b in boats],
            # TODO: Sailboards have a different criteria (I've kept one, but check A82):
            canonical(SemanticCol.A81_SAILBOARD_TIE_BREAK, fleet=self.fleet): [tuple(
                discarded_scores_best_to_worst.get(b, []))  # type: ignore
                            for b in boats],
        }, index=boats)

        # Checking only:
        df_slice_scores["_discarded_count"] = df_slice_scores[a81_tie_break_col].apply(len)
        df_slice_scores["_counted_count"] = df_races_slice.groupby(Col.ID).apply(lambda g: (~g[discard_col]).sum())


        # ==============================================================
        # Rank them by first sorting on these keys:
        # If a key matches it moves to the next key.
        df_slice_scores = df_slice_scores.sort_values(
             by=[
                 points_net_col,
                 a81_tie_break_col,
                 a82_tie_break_col,
             ]
        )
        # --------------------------------------------------------------
        # After sorting, calculate the rank.
        # Boats have the same rank if all sort keys match:
        df_slice_scores[rank_col] = (
            list(zip(df_slice_scores[points_net_col],
                     df_slice_scores[a81_tie_break_col],
                     df_slice_scores[a82_tie_break_col],)))

        df_slice_scores[rank_col] = pd.Series(df_slice_scores[rank_col]).rank(method="min").astype(int)
        # ==============================================================


        # Since scores names may be fleet agnostic keep track!
        df_slice_scores.attrs["fleet"] = self.fleet


        # # with pd.option_context("display.max_rows", 10, "display.max_columns", None, "display.width", 0, "display.max_colwidth", None, "display.precision", 3, "display.expand_frame_repr", False): # yapf: disable
        # #     logger.debug(f'df_slice_scores \t= \n{df_slice_scores}')
        # #     logger.debug(f'df_slice_discards \t= \n{df_slice_discards}')
        # #     logger.debug(f'df_slice_scores.attrs \t= {df_slice_scores.attrs}')
        # #     logger.debug(
        # #         f'df_slice_discards.attrs \t= {df_slice_discards.attrs}')

        # # logger.warning('FIXME: Under Construction!')
        # # self.compute_group_scores(df_races_slice, max_points=9)

        # These only match the size of the slice; n of M races.
        sr = ScoreResult(
             n_races_scored=n_races,
             df_scores=df_slice_scores,  #
             df_discards=pd.DataFrame(df_races_slice[[discard_col]]),
             fleet=self.fleet)
        return sr


    # def compare_series_rows_OLD(self, row_a, row_b):
    #     """Rows are dictionary keys."""
    #     # primary comparison: Net Points
    #     net_points = f"{canonical(SemanticCol.POINTS_NET, fleet=self.fleet)}"
    #     net_a = row_a[net_points]
    #     net_b = row_b[net_points]

    #     if net_a < net_b:
    #         return -1
    #     elif net_b < net_a:
    #         return 1

    #     # tied on net → apply A8.1
    #     key_a = row_a["A8.1 Tie Break Points"]
    #     key_b = row_b["A8.1 Tie Break Points"]
    #     for a_score, b_score in zip(key_a, key_b):
    #         if a_score < b_score:
    #             return -1
    #         elif b_score < a_score:
    #             return 1

    #     # If still tied → A8.2 backward through original races
    #     key2_a = row_a["A8.2 Tie Break Points"]
    #     key2_b = row_b["A8.2 Tie Break Points"]
    #     for a_score, b_score in zip(key2_a[::-1], key2_b[::-1]):
    #         if a_score < b_score:
    #             return -1
    #         elif b_score < a_score:
    #             return 1

    #     # A8.3 — still tied → remain tied
    #     return 0


    # # def ranker_OLD(self, sorted_records: list[dict]) -> list[dict]:
    # #     """
    # #     Rank already-sorted records using competition ranking (e.g. 1,2,2,4).
    # #     Adds:
    # #         - Rank
    # #         - Tied (True only for true A8.3 ties)
    # #     """

    # #     prev = None
    # #     rank = 0
    # #     position = 0

    # #     ranked_rows: list[dict] = []

    # #     for rec in sorted_records:
    # #         position += 1

    # #         if prev is None:
    # #             rank = 1
    # #             tied = False
    # #         else:
    # #             cmp_result = self.compare_series_rows(prev, rec)

    # #             if cmp_result == 0:
    # #                 # True A8.3 tie
    # #                 tied = True
    # #                 # rank stays the same
    # #             else:
    # #                 rank = position  # competition ranking
    # #                 tied = False

    # #         # Create new dict (don’t mutate original)
    # #         row = {
    # #             **rec,
    # #             Col.RANK_SERIES_SCRATCH: rank,
    # #             "Tied": tied,
    # #         }

    # #         ranked_rows.append(row)
    # #         prev = rec

    # #     return ranked_rows

@dataclass
class HandicapScorer(SeriesScorer):
    fleet: FleetType = FleetType.HANDICAP


@dataclass
class ScratchScorer(SeriesScorer):
    fleet: FleetType = FleetType.SCRATCH
