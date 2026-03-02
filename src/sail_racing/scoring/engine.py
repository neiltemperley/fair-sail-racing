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
    series: Series
    fleet: FleetType = field(init=False)  # OR FleetType.HANDICAP
    # df_scores: pd.DataFrame = field(init=False)  # scores for full series.

    # def __post_init__(self):
    #     self.fleet_prefix = "Handicap " if self.fleet == FleetType.HANDICAP else ""
    @property
    def fleet_prefix(self):
        return "Handicap " if self.fleet == FleetType.HANDICAP else ""

    def compute_series_scores(self, df_all_races: pd.DataFrame) -> ScoreResult:
        # n_races = df_races_slice.index.get_level_values(
        #     0).nunique()
        score_result = self.compute_progressive_scores(df_all_races.copy())
        # logger.debug(f'self.series.df_races \t= \n{self.series.df_races}')
        # df_handicap = self._compute_series_scores(is_handicap=True)
        # self.series.df_series = pd.merge(df_scratch, df_handicap, left_index=True, right_index=True)
        return score_result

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
        if self.fleet is FleetType.HANDICAP:
            n_discards, _ = self.series.handicap_settings.get_discards_allowed(
                race_count=n_races)
        else:
            n_discards = self.series.scratch_settings.get_discards_allowed(
                race_count=n_races)

        logger.warning('FIXME: Hardwired for testing!!!!!!')
        n_discards = 1
        logger.debug(f'n_discards \t= \n{n_discards}')

        discard_col = canonical(SemanticCol.RACE_DISCARD, fleet=self.fleet)
        corrected_points_col = TEAM_POINTS  # canonical(SemanticCol.CORRECTED_RACE_POINTS, fleet=self.fleet)

        group_levels = [Col.GROUPING, Col.GROUP]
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
            level=group_levels)[corrected_points_col].transform(mark_discards))

        # --- net points ---
        df["net_points"] = df[corrected_points_col].where(~df[discard_col], 0)

        # --- series totals ---
        df_series = (df.groupby(level=group_levels).agg(
            total_points=("net_points", "sum"),
            races=(corrected_points_col, "size"),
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
            df_races[Col.corrected_pts_col].where(mask_registered).groupby(
                [race_level, df_races[group]]).rank(method="first"))

        # --- Count only registered boats in top N
        df_races[COUNTED] = df_races[Col.corrected_pts_col].where(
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
            self, df_races_slice: pd.DataFrame) -> ScoreResult:
        """Calcs scores after n_races of a series factoring in discards.
        Since Handicap Establishment Races (HER) are given maximum points,
        they get dicarded naturally without special treatment.
        Then does a count back score to break overall ties.
        Complies with RRS: A2.1, A8.1 and A8.2
        """
        df_races_slice = df_races_slice.copy()
        n_races = df_races_slice.index.get_level_values(0).nunique()
        # logger.debug(f'n_races \t= {n_races}')
        # self.fleet_prefix = "Handicap " if self.fleet == FleetType.HANDICAP else ""
        if self.fleet is FleetType.HANDICAP:
            n_discards, _ = self.series.handicap_settings.get_discards_allowed(
                race_count=n_races)
        else:
            n_discards = self.series.scratch_settings.get_discards_allowed(
                race_count=n_races)
        # --------------------------------------------------------------
        discard_col = canonical(SemanticCol.RACE_DISCARD, fleet=self.fleet)
        points_col = canonical(SemanticCol.CORRECTED_RACE_POINTS, fleet=self.fleet)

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
        discarded_scores_best_to_worst = (
            df_races_slice[df_races_slice[discard_col]]  # only discarded races
            .sort_values(by=[Col.ID, points_col, Col.RACE_NO], ascending=[True, True, True]) # pyright: ignore 
            .groupby(Col.ID)[points_col]
            .agg(list)
        )
        # logger.debug(f'discarded_scores \t= \n{discarded_scores_best_to_worst}')

        all_scores_last_to_first = (
            df_races_slice
            .sort_values(by=[Col.ID, Col.RACE_NO, points_col], ascending=[True, False, True])
            .groupby(Col.ID)[points_col]
            .agg(list)
        )
        # All scores (without discards) should sum to net_points
        all_net_scores = (
            df_races_slice[~df_races_slice[discard_col]] # pyright: ignore 
            .sort_values(by=[Col.ID, Col.RACE_NO, points_col], ascending=[True, True, True])
            .groupby(Col.ID)[points_col]
            .agg(list)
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


        # ==============================================================
        # Example tie-break key function for sorting tied boats
        # def tie_break_key(boat_id):
        #     logger.debug(f'discarded_scores_best_to_worst.get(boat_id, []) \t= \n{discarded_scores_best_to_worst.get(boat_id, [])}')
        #     return (
        #         discarded_scores_best_to_worst.get(boat_id, []),        # A8.1
        #         all_scores_last_to_first.get(boat_id, [])       # A8.2
        #     )
        # def tie_break_key(boat_id):
        #     a81 = tuple(discarded_scores_best_to_worst.get(boat_id, []))
        #     a82 = tuple(all_scores_last_to_first.get(boat_id, []))
        #     logger.debug(f'boat_id = {boat_id};\t a81 \t= {a81}')
        #     logger.debug(f'boat_id = {boat_id};\t a82 \t= {a82}')
        #     return (a81, a82)
        # ==============================================================

        boats = df_races_slice.index.get_level_values(Col.ID).unique()
        # logger.warning('FIXME: Remove PDB!')
        # import pdb; pdb.set_trace()  #### FIXME PDB #### yapf: disable

        df_slice_results = pd.DataFrame({
            canonical(SemanticCol.TOTAL_POINTS, fleet=self.fleet): total_points,
            canonical(SemanticCol.NET_POINTS, fleet=self.fleet): net_points,
            "All Net Scores": tuple(all_net_scores), # tuple for consistency
            Col.A81_TIE_BREAK:
                [tuple(discarded_scores_best_to_worst.get(b, [])) # # type: ignore 
                for b in boats],
            Col.A82_TIE_BREAK: [tuple(
                all_scores_last_to_first.get(b, [])) # # type: ignore 
                for b in boats],
        }, index=boats)
        df_slice_results["discarded_count"] = df_slice_results[Col.A81_TIE_BREAK].apply(len)
        df_slice_results["counted_count"] = df_races_slice.groupby(Col.ID).apply(lambda g: (~g[discard_col]).sum())


        # ==============================================================
        # Rank them by first sorting on these keys:
        # If a key matches it moves to the next key.
        df_slice_results = df_slice_results.sort_values(
             by=[
                 canonical(SemanticCol.NET_POINTS, fleet=self.fleet),
                 Col.A81_TIE_BREAK,
                 Col.A82_TIE_BREAK,
             ]
        )
        # --------------------------------------------------------------
        # After sorting, calculate the rank.
        # Boats have the same rank if all sort keys match:
        df_slice_results[Col.RANK] = (
            list(zip(df_slice_results[canonical(SemanticCol.NET_POINTS, fleet=self.fleet)],
                     df_slice_results[Col.A81_TIE_BREAK],
                     df_slice_results[Col.A82_TIE_BREAK],)))

        df_slice_results[Col.RANK] = pd.Series(df_slice_results[Col.RANK]).rank(method="min").astype(int)
        # ==============================================================


        # with pd.option_context("display.max_rows", None, "display.max_columns", None, "display.width", 0, "display.max_colwidth", None, "display.precision", 3, "display.expand_frame_repr", False): # yapf: disable
        #     logger.debug(f'df_slice_results \t= \n{df_slice_results}')

        # ==============================================================
        # Example usage: sort tied boats
        # boats = list(df_slice_results.index)
        # boats.sort(key=tie_break_key)
        # logger.debug(f"Tie-break order: {boats}")

        # ==============================================================

        # from itertools import groupby

        # boats_sorted = sorted(boats, key=lambda b: net_points[b])

        # final_order = []

        # for _, group in groupby(boats_sorted, key=lambda b: net_points[b]):
        #     tied = list(group)

        #     if len(tied) > 1:
        #         tied = sorted(
        #             tied,
        #             key=lambda b: (
        #                 tuple(discarded_scores_best_to_worst.get(b, [])),
        #                 tuple(all_scores_last_to_first.get(b, []))
        #             )
        #         )

        #     final_order.extend(tied)

        # logger.debug(f'final_order \t= \n{final_order}')

        # logger.warning('FIXME: Remove PDB!')
        # import pdb; pdb.set_trace()  #### FIXME PDB #### yapf: disable


        # Since scores names may be fleet agnostic keep track!
        df_slice_results.attrs["fleet"] = self.fleet
        df_slice_results.attrs["fleet"] = self.fleet


        # # with pd.option_context("display.max_rows", 10, "display.max_columns", None, "display.width", 0, "display.max_colwidth", None, "display.precision", 3, "display.expand_frame_repr", False): # yapf: disable
        # #     logger.debug(f'df_slice_scores \t= \n{df_slice_scores}')
        # #     logger.debug(f'df_slice_discards \t= \n{df_slice_discards}')
        # #     logger.debug(f'df_slice_scores.attrs \t= {df_slice_scores.attrs}')
        # #     logger.debug(
        # #         f'df_slice_discards.attrs \t= {df_slice_discards.attrs}')

        # # logger.warning('FIXME: Under Construction!')
        # # self.compute_group_scores(df_races_slice, max_points=9)


        sr = ScoreResult(
             n_races_scored=n_races,
             df_scores=df_slice_results,  #
             df_discards=pd.DataFrame(df_races_slice[[discard_col]]),
             fleet=self.fleet)
        return sr

    def compute_progressive_scores_OLD(
            self, df_races_slice: pd.DataFrame) -> ScoreResult:
        """Calcs scores after n_races of a series factoring in discards.
        Since Handicap Establishment Races (HER) are given maximum points,
        they get dicarded naturally without special treatment.
        Then does a count back score to break overall ties.
        Complies with RRS: A2.1, A8.1 and A8.2
        """
        n_races = df_races_slice.index.get_level_values(0).nunique()
        # logger.debug(f'n_races \t= {n_races}')
        # self.fleet_prefix = "Handicap " if self.fleet == FleetType.HANDICAP else ""
        if self.fleet is FleetType.HANDICAP:
            n_discards, _ = self.series.handicap_settings.get_discards_allowed(
                race_count=n_races)
        else:
            n_discards = self.series.scratch_settings.get_discards_allowed(
                race_count=n_races)

        # Make a new Multi-index annotation for later merging with df_races_annotated
        # discard_col1 = f"{self.fleet_prefix}Discard"
        discard_col = canonical(SemanticCol.RACE_DISCARD, fleet=self.fleet)



        df_slice_discards = pd.DataFrame(index=df_races_slice.index)
        df_slice_discards[discard_col] = False  # initialise all
        results = []
        # df_races_slice[f"{self.fleet_prefix}Discard"] = False  # initialise
        for boat_id, df_boat in df_races_slice.groupby(level=Col.ID,
                                                       sort=False):
            total_points = df_boat[
                f"{canonical(SemanticCol.CORRECTED_RACE_POINTS, fleet=self.fleet)}"].sum(
                    min_count=1)  # without discards
            #
            # Want highest points then earliest races at end of the list! to comply with A2.1
            # Then we discard from the end of the list.
            dfb_sorted = df_boat.sort_values(
                by=[
                    f"{canonical(SemanticCol.CORRECTED_RACE_POINTS, fleet=self.fleet)}",
                    Col.RACE_NO
                ],
                ascending=[True, False],
            )

            #all_race_points = df_boat[f"{self.fleet_prefix}Points"].tolist(
            all_race_points = df_boat[
                f"{canonical(SemanticCol.CORRECTED_RACE_POINTS, fleet=self.fleet)}"].tolist(
                )  # points in race order.
            all_handicaps = df_boat[
                f"{canonical(Col.PRE_RACE_HANDICAP)}"].tolist(
                )  # handicaps (.tolist() converts to float)
            all_handicaps.append(
                float(
                    df_boat[f"{canonical(Col.POST_RACE_HANDICAP)}"].iloc[-1]))
            # all_handicaps_str = [f'{h:.4f}' for h in all_handicaps]
            all_handicaps = [round(h, 4) for h in all_handicaps]
            all_race_performances = [
                #                round(h, 4) for h in df_boat[f"Race Performance"].tolist()
                round(h, 4) for h in
                df_boat[f"{canonical(Col.RACE_PERFORMANCE)}"].tolist()
            ]
            all_handicap_performances = [
                #round(h, 4) for h in df_boat[f"Handicap Performance"].tolist()
                round(h, 4)
                for h in df_boat[f"{canonical(Col.HANDICAP_RACE_PERFORMANCE)}"]
                .tolist()
            ]
            #
            # ##############################################################
            # candidates (not DNE)
            mask_discard_candidates = dfb_sorted[Col.SCORING_CODE] != "DNE"

            # first n only
            mask_discards = mask_discard_candidates & (
                mask_discard_candidates.cumsum() <= n_discards
            )
            zdiscards = dfb_sorted.loc[mask_discards]
            discarded_races_list = (
                zdiscards.index.get_level_values(Col.RACE_NO).tolist()
            )
            race_points_col = f"{canonical(SemanticCol.CORRECTED_RACE_POINTS, fleet=self.fleet)}"
            discarded_points_list = zdiscards[race_points_col].tolist()

            zkeep = dfb_sorted.loc[~mask_discards]
            keep_points_list = zkeep[race_points_col].tolist()
            znet_points = zkeep[race_points_col].sum(min_count=1)


            # with pd.option_context("display.max_rows", 10, "display.max_columns", None, "display.width", 0, "display.max_colwidth", None, "display.precision", 3, "display.expand_frame_repr", False): # yapf: disable
            #     logger.debug(f'mask_discards \t= \n{mask_discards}')

            # mark discards
            df_sdcopy = df_slice_discards.copy()
            df_sdcopy.loc[dfb_sorted.index[mask_discards], discard_col] = True
            # with pd.option_context("display.max_rows", 10, "display.max_columns", None, "display.width", 0, "display.max_colwidth", None, "display.precision", 3, "display.expand_frame_repr", False): # yapf: disable
            #     logger.debug(f'df_sdcopy \t= \n{df_sdcopy}')
            #
            # mask_discard_candidates = dfb_sorted.index.get_level_values(Col.RACE_NO)[Col.SCORING_CODE] != "DNE"
            # mask_discards = mask_discard_candidates & (mask_discard_candidates.cumsum() <= n_discards)
            # zdiscards = dfb_sorted.loc[mask_discards]

            # dfb_sorted_dc = dfb_sorted.loc[mask_discard_candidates]
            # dfb_sorted_notdc = dfb_sorted.loc[~mask_discard_candidates]

            # zdiscarded_races = zdiscards.index.get_level_values(Col.RACE_NO).tolist()
            # # Capture discards:
            # mask_discards_dc = dfb_sorted.index.get_level_values(Col.RACE_NO).isin(zdiscarded_races)
            # # Tag them in df_slice_discards
            # df_sdcopy = df_slice_discards.copy().loc[dfb_sorted.index[mask_discards_dc],
            #                       discard_col] = True
            # race_points_col = f"{canonical(SemanticCol.CORRECTED_RACE_POINTS, fleet=self.fleet)}"

            # Points
            # zdiscarded_points = dfb_sorted_dc[race_points_col].iloc[
            #     -n_discards:].tolist()
            # ztie_break_races = dfb_sorted_notdc.index.get_level_values(
            #     Col.RACE_NO)[:-n_discards].tolist()  # only early items
            # ztie_break_points = dfb_sorted_notdc[
            #     race_points_col].iloc[:-n_discards].tolist()
            # zdf_kept = dfb_sorted.iloc[:-n_discards]  # only early items
            # # net_points = df_kept[f"{self.fleet_prefix}Points"].sum(
            # #     min_count=1)  # score on early (non drops)
            # znet_points = df_kept[race_points_col].sum(
            #     min_count=1)  # score on early (non drops)



            discarded_races = dfb_sorted.index.get_level_values(
                Col.RACE_NO)[-n_discards:].tolist()  # only last items
            # Capture discards:
            mask_discards = dfb_sorted.index.get_level_values(
                Col.RACE_NO).isin(discarded_races)

            df_slice_discards.loc[dfb_sorted.index[mask_discards],
                                  discard_col] = True

            race_points_col = f"{canonical(SemanticCol.CORRECTED_RACE_POINTS, fleet=self.fleet)}"
            discarded_points = dfb_sorted[race_points_col].iloc[
                -n_discards:].tolist()
            tie_break_races = dfb_sorted.index.get_level_values(
                Col.RACE_NO)[:-n_discards].tolist()  # only early items
            tie_break_points = dfb_sorted[
                race_points_col].iloc[:-n_discards].tolist()
            df_kept = dfb_sorted.iloc[:-n_discards]  # only early items
            # net_points = df_kept[f"{self.fleet_prefix}Points"].sum(
            #     min_count=1)  # score on early (non drops)
            net_points = df_kept[race_points_col].sum(
                min_count=1)  # score on early (non drops)
            results.append({
                Col.ID: boat_id,
                "All Race Points": all_race_points,  # All races in order.  Same as A8.2 tie breaking.
                f"{canonical(SemanticCol.TOTAL_POINTS, fleet=self.fleet)}": total_points,
                f"{canonical(SemanticCol.NET_POINTS, fleet=self.fleet)}": net_points,
                "Dropped Races": discarded_races,
                "Dropped Points": discarded_points,  # used for checking
                "A8.1 Tie Break Races": tie_break_races,  # used for checking
                "A8.1 Tie Break Points": tie_break_points,
                "A8.2 Tie Break Points": all_race_points,  # used for A8.2 tie breaking
                "EMA Handicaps": all_handicaps,  # All pre-race and final post-race handicaps 
                "All Handicap Performances": all_handicap_performances,
                "All Race Performances": all_race_performances,
            })                  # yapf: disable

        df_series = pd.DataFrame(results)

        # Sort breaking any ties according to A8.1 and A8.2
        records = df_series.to_dict("records")
        sorted_records = sorted(records,
                                key=cmp_to_key(self.compare_series_rows))
        ranked_records = self.ranker(sorted_records)
        df_series_ranked = pd.DataFrame(ranked_records)

        # with pd.option_context("display.max_rows", None, "display.max_columns", None, "display.width", 0, "display.max_colwidth", None, "display.precision", 3, "display.expand_frame_repr", False): # yapf: disable
        # logger.debug(f'df_series_sorted \t= \n{df_series_sorted}')

        df_slice_scores = df_series_ranked.set_index(
            Col.ID)  # set index for new frame.

        # Since scores names may be fleet agnostic keep track!
        df_slice_scores.attrs["fleet"] = self.fleet
        df_slice_discards.attrs["fleet"] = self.fleet
        with pd.option_context("display.max_rows", 10, "display.max_columns", None, "display.width", 0, "display.max_colwidth", None, "display.precision", 3, "display.expand_frame_repr", False): # yapf: disable
            logger.debug(f'df_slice_scores \t= \n{df_slice_scores}')
            logger.debug(f'df_slice_discards \t= \n{df_slice_discards}')
            logger.debug(f'df_slice_scores.attrs \t= {df_slice_scores.attrs}')
        #     logger.debug(
        #         f'df_slice_discards.attrs \t= {df_slice_discards.attrs}')

        # logger.warning('FIXME: Under Construction!')
        # self.compute_group_scores(df_races_slice, max_points=9)

        sr = ScoreResult(
            n_races_scored=n_races,
            df_scores=df_slice_scores,  # 
            df_discards=df_slice_discards,
            fleet=self.fleet)
        return sr

    def compare_series_rows(self, row_a, row_b):
        """Rows are dictionary keys."""
        # primary comparison: Net Points
        net_points = f"{canonical(SemanticCol.NET_POINTS, fleet=self.fleet)}"
        net_a = row_a[net_points]
        net_b = row_b[net_points]

        if net_a < net_b:
            return -1
        elif net_b < net_a:
            return 1

        # tied on net → apply A8.1
        key_a = row_a["A8.1 Tie Break Points"]
        key_b = row_b["A8.1 Tie Break Points"]
        for a_score, b_score in zip(key_a, key_b):
            if a_score < b_score:
                return -1
            elif b_score < a_score:
                return 1

        # If still tied → A8.2 backward through original races
        key2_a = row_a["A8.2 Tie Break Points"]
        key2_b = row_b["A8.2 Tie Break Points"]
        for a_score, b_score in zip(key2_a[::-1], key2_b[::-1]):
            if a_score < b_score:
                return -1
            elif b_score < a_score:
                return 1

        # A8.3 — still tied → remain tied
        return 0


    def ranker(self, sorted_records: list[dict]) -> list[dict]:
        """
        Rank already-sorted records using competition ranking (e.g. 1,2,2,4).
        Adds:
            - Rank
            - Tied (True only for true A8.3 ties)
        """

        prev = None
        rank = 0
        position = 0

        ranked_rows: list[dict] = []

        for rec in sorted_records:
            position += 1

            if prev is None:
                rank = 1
                tied = False
            else:
                cmp_result = self.compare_series_rows(prev, rec)

                if cmp_result == 0:
                    # True A8.3 tie
                    tied = True
                    # rank stays the same
                else:
                    rank = position  # competition ranking
                    tied = False

            # Create new dict (don’t mutate original)
            row = {
                **rec,
                Col.RANK: rank,
                "Tied": tied,
            }

            ranked_rows.append(row)
            prev = rec

        return ranked_rows

@dataclass
class HandicapScorer(SeriesScorer):
    fleet: FleetType = FleetType.HANDICAP


@dataclass
class ScratchScorer(SeriesScorer):
    fleet: FleetType = FleetType.SCRATCH
