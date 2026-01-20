from __future__ import annotations

import logging
import sys
from dataclasses import dataclass, field
from functools import cmp_to_key
from typing import TYPE_CHECKING

# import numpy as np
import pandas as pd

#from .discards import Discards
from ..utils import FleetType
from .result import ScoreResult
from ..columns.semantic import SemanticCol, canonical
from ..columns.canonical import Col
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

    def compute_progressive_scores(
            self, df_races_slice: pd.DataFrame) -> ScoreResult:
        """Calcs scores after n_races of a series factoring in discards.
        Since Handicap Establishment Races (HER) are given maximum points,
        they get dicarded naturally without special treatment.
        Then does a count back score to break overall ties.
        Complies with RRS: A2.1, A8.1 and A8.2
        """
        n_races = df_races_slice.index.get_level_values(0).nunique()
        logger.debug(f'n_races \t= {n_races}')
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
        for boat_id, df_boat in df_races_slice.groupby(level="ID", sort=False):
            total_points = df_boat[
                f"{canonical(SemanticCol.RACE_POINTS, fleet=self.fleet)}"].sum(
                    min_count=1)  # without discards
            #
            # Want highest points then earliest races at end of the list! to comply with A2.1
            # Then we discard from the end of the list.
            dfb_sorted = df_boat.sort_values(
                # by=[f"{self.fleet_prefix}Points", "Race No"],
                by=[
                    f"{canonical(SemanticCol.RACE_POINTS, fleet=self.fleet)}",
                    "Race No"
                ],
                ascending=[True, False],
            )

            #all_race_points = df_boat[f"{self.fleet_prefix}Points"].tolist(
            all_race_points = df_boat[
                f"{canonical(SemanticCol.RACE_POINTS, fleet=self.fleet)}"].tolist(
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
            discarded_races = dfb_sorted.index.get_level_values(
                "Race No")[-n_discards:].tolist()  # only last items
            # logger.debug(f'discarded_races \t= \n{discarded_races}')
            # mask = dfb_sorted.index.get_level_values("Race No").isin(
            #     discarded_races)
            # Create annotation column to indicate which columns are discards:
            # dfb_sorted[f"{self.fleet_prefix}Discard"] = False  # initialise
            # dfb_sorted.loc[mask, f"{self.fleet_prefix}Discard"] = True
            # Write back to the master DataFrame using the index
            # df_races_slice.loc[
            #     dfb_sorted.index[mask],
            #     f"{self.fleet_prefix}Discard",
            # ] = True
            # Capture discards:
            mask = dfb_sorted.index.get_level_values("Race No").isin(
                discarded_races)
            df_slice_discards.loc[dfb_sorted.index[mask], discard_col] = True

            race_points_col = f"{canonical(SemanticCol.RACE_POINTS, fleet=self.fleet)}"
            discarded_points = dfb_sorted[race_points_col].iloc[
                -n_discards:].tolist()
            tie_break_races = dfb_sorted.index.get_level_values(
                "Race No")[:-n_discards].tolist()  # only early items
            tie_break_points = dfb_sorted[
                race_points_col].iloc[:-n_discards].tolist()
            df_kept = dfb_sorted.iloc[:-n_discards]  # only early items
            # net_points = df_kept[f"{self.fleet_prefix}Points"].sum(
            #     min_count=1)  # score on early (non drops)
            net_points = df_kept[race_points_col].sum(
                min_count=1)  # score on early (non drops)
            results.append({
                "ID":
                boat_id,
                "All Race Points":
                all_race_points,  # All races in order.  Same as A8.2 tie breaking.
                f"{canonical(SemanticCol.TOTAL_POINTS, fleet=self.fleet)}": total_points,
                # "Total Points": total_points,
                f"{canonical(SemanticCol.NET_POINTS, fleet=self.fleet)}": net_points,
                 # "Net Points": net_points,  #
                "Dropped Races": discarded_races,
                "Dropped Points": discarded_points,  # used for checking
                "A8.1 Tie Break Races":
                tie_break_races,  # used for checking
                "A8.1 Tie Break Points":
                tie_break_points,
                "A8.2 Tie Break Points":
                all_race_points,  # used for A8.2 tie breaking
                "EMA Handicaps":
                all_handicaps,  # All pre-race and final post-race handicaps 
                "All Handicap Performances":
                all_handicap_performances,
                "All Race Performances":
                all_race_performances,
            })                  # yapf: disable

        df_series = pd.DataFrame(results)
        # df_series_sorted = df_series.sort_values(f"Net Points")
        # df_series_sorted["Rank"] = range(1, len(df_series_sorted) + 1)

        # Sort breaking any ties according to A8.1 and A8.2
        records = df_series.to_dict("records")
        sorted_records = sorted(records,
                                key=cmp_to_key(self.compare_series_rows))
        df_series_sorted = pd.DataFrame(sorted_records)
        df_series_sorted["Rank"] = range(1, len(df_series_sorted) + 1)

        df_slice_scores = df_series_sorted.set_index(
            "ID")  # set index for new frame.

        # Since scores names may be fleet agnostic keep track!
        df_slice_scores.attrs["fleet"] = self.fleet
        df_slice_discards.attrs["fleet"] = self.fleet
        # with pd.option_context("display.max_rows", 10, "display.max_columns", None, "display.width", 0, "display.max_colwidth", None, "display.precision", 3, "display.expand_frame_repr", False): # yapf: disable
        #     logger.debug(f'df_slice_scores \t= \n{df_slice_scores}')
        #     logger.debug(f'df_slice_discards \t= \n{df_slice_discards}')
        #     logger.debug(f'df_slice_scores.attrs \t= {df_slice_scores.attrs}')
        #     logger.debug(
        #         f'df_slice_discards.attrs \t= {df_slice_discards.attrs}')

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

    # def races_with_drops_marked_DEPRECATED(
    #         self, df_races_slice: pd.DataFrame,
    #         df_scores: pd.DataFrame) -> pd.DataFrame:
    #     """For each boat tags race colums with dropped races.
    #     Use this prior to printing points to put dropped points in brackets.
    #     :returns: df_races with extra columns that tag the dropped races in the series.
    #     """
    #     logger.warning('FIXME: Just have a special column in slice.')
    #     df = df_races_slice  #.copy()
    #     for boat_id, df_boat in df.groupby(level="ID"):
    #         dropped_idxs = df_scores.loc[
    #             boat_id, "Dropped Races"]  # list of race numbers
    #         mask = df_boat.index.get_level_values("Race No").isin(dropped_idxs)
    #         df.loc[df_boat.index, f"{self.fleet_prefix}Discard"] = mask
    #     # with pd.option_context("display.max_rows", None, "display.max_columns", None, "display.width", 0, "display.max_colwidth", None, "display.precision", 3,
    #     #                        "display.expand_frame_repr", False):
    #     #     logger.debug(f'df \t= \n{df}')
    #     return df

    # def format_placings(self, df_races_slice: pd.DataFrame) -> pd.Series:
    #     """Ties can have half marks so one decimal place is required.
    #     :param df_races:
    #     :returns: formated string with () around discards.
    #     """
    #     logger.warning('FIXME: This relies on a column')
    #     df = df_races_slice.copy()
    #     # df = pd.Series(df_races.apply(lambda row: f"({int(row['Points'])})" if row["Discard"] else f"{int(row['Points'])}", axis=1))
    #     # with pd.option_context("display.max_rows", None, "display.max_columns", None, "display.width", 0, "display.max_colwidth", None, "display.precision", 3,
    #     #                        "display.expand_frame_repr", False):
    #     #     logger.debug(f'df \t= \n{df}')
    #     # logger.warning('FIXME: Remove PDB!')
    #     # import pdb
    #     # pdb.set_trace()  #### FIXME PDB ####
    #     return pd.Series(
    #         df.apply(lambda row: f"({row['Points']:.1f})" if row[
    #             f"{self.fleet_prefix}Discard"] else f"{row['Points']:.1f}",
    #                  axis=1))


@dataclass
class HandicapScorer(SeriesScorer):
    fleet: FleetType = FleetType.HANDICAP


@dataclass
class ScratchScorer(SeriesScorer):
    fleet: FleetType = FleetType.SCRATCH
