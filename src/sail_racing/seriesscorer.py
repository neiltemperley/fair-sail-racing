from __future__ import annotations

import logging
import sys
from dataclasses import dataclass, field
from functools import cmp_to_key
from pathlib import Path
from typing import TYPE_CHECKING

# import numpy as np
import pandas as pd

#from .discards import Discards
from .utils import FleetType

if TYPE_CHECKING:
    from .series import Series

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
    NOT NECESSARILY ALL RACES!
    Create an instance for each type of fleet, e.g. FleetType.HANDICAP
    Stateless: does scoring calcs but doesn't store results.
    """
    series: "Series"
    #discards: Discards = field(init=False)
    fleet: FleetType = FleetType.SCRATCH  # OR FleetType.HANDICAP

    # df_scores: pd.DataFrame = field(init=False)  # results go here (may not contain all races!)

    def __post_init__(self):
        # Read discard plan:
        # self.discards = Discards.from_excel(
        #     Path(self.series.race_series_workbook))
        # self.df_scores = pd.DataFrame()  # empty frame
        pass

    def apply_discards(self):
        logger.warning('FIXME: Work on this!')
        # self.series.df_races = self.discards.apply_in_place(self.series.df_races, fleet=self.fleet)
        # self.series.df_races = self.discards.apply_in_place(self.series.df_races, is_handicap=True)

    def compute_series_scores(self) -> pd.DataFrame:
        n_races = self.series.df_races.index.get_level_values(0).nunique()
        df_scores = self.compute_progressive_scores(n_races=n_races)
        # logger.debug(f'self.series.df_races \t= \n{self.series.df_races}')
        # df_handicap = self._compute_series_scores(is_handicap=True)
        # self.series.df_series = pd.merge(df_scratch, df_handicap, left_index=True, right_index=True)
        return df_scores

    def compute_progressive_scores(self, n_races: int = 1) -> pd.DataFrame:
        """Calcs final scores factoring in discards.
        Then does a count back score to break overall ties.
        Complies with RRS: A2.1, A8.1 and A8.2
        """
        fleet_prefix = "Handicap " if self.fleet == FleetType.HANDICAP else ""
        n_discards = self.series.discards.get_discards_allowed(
            race_count=n_races, is_handicap=(self.fleet == FleetType.HANDICAP))
        results = []
        for boat_id, df_boat in self.series.df_races.groupby(level="ID",
                                                             sort=False):
            total_points = df_boat[f"{fleet_prefix}Points"].sum(
                min_count=1)  # without discards
            # Want highest points then earliest races at end of the list! to comply with A2.1
            # Then we discard from the end of the list.
            df_sorted = df_boat.sort_values(
                by=[f"{fleet_prefix}Points", "Race No"],
                ascending=[True, False],
            )

            all_race_points = df_boat[f"{fleet_prefix}Points"].tolist(
            )  # points in race order.
            all_handicaps = df_boat[f"Pre-Race Handicap"].tolist(
            )  # handicaps (.tolist() converts to float)
            all_handicaps.append(float(
                df_boat[f"Post-Race Handicap"].iloc[-1]))
            # all_handicaps_str = [f'{h:.4f}' for h in all_handicaps]
            all_handicaps = [round(h, 4) for h in all_handicaps]
            all_race_performances = [
                round(h, 4) for h in df_boat[f"Race Performance"].tolist()
            ]
            all_handicap_performances = [
                round(h, 4) for h in df_boat[f"Handicap Performance"].tolist()
            ]
            #
            discarded_races = df_sorted.index.get_level_values(
                "Race No")[-n_discards:].tolist()  # only last items
            discarded_points = df_sorted[f"{fleet_prefix}Points"].iloc[
                -n_discards:].tolist()
            tie_break_races = df_sorted.index.get_level_values(
                "Race No")[:-n_discards].tolist()  # only early items
            tie_break_points = df_sorted[
                f"{fleet_prefix}Points"].iloc[:-n_discards].tolist()
            df_kept = df_sorted.iloc[:-n_discards]  # only early items
            net_points = df_kept[f"{fleet_prefix}Points"].sum(
                min_count=1)  # score on early (non drops)
            results.append({
                "ID": boat_id,
                "All Race Points":
                all_race_points,  # All races in order.  Same as A8.2 tie breaking.
                "Total Points": total_points,
                "Net Points": net_points,  #
                "Dropped Races": discarded_races,
                "Dropped Points": discarded_points,  # used for checking
                "A8.1 Tie Break Races": tie_break_races,  # used for checking
                "A8.1 Tie Break Points": tie_break_points,
                "A8.2 Tie Break Points":
                all_race_points,  # used for A8.2 tie breaking
                "EMA Handicaps":
                all_handicaps,  # All pre-race and final post-race handicaps 
                "All Handicap Performances": all_handicap_performances,
                "All Race Performances": all_race_performances,
            })

        df_series = pd.DataFrame(results)
        # df_series_sorted = df_series.sort_values(f"Net Points")
        # df_series_sorted["Rank"] = range(1, len(df_series_sorted) + 1)

        # Sort breaking any ties according to A8.1 and A8.2
        records = df_series.to_dict("records")
        sorted_records = sorted(records,
                                key=cmp_to_key(self.compare_series_rows))
        df_series_sorted = pd.DataFrame(sorted_records)
        df_series_sorted["Rank"] = range(1, len(df_series_sorted) + 1)

        df_scores = df_series_sorted.set_index(
            "ID")  # set index for new frame.
        return df_scores

    def compare_series_rows(self, row_a, row_b):
        """Rows are dictionary keys."""
        # primary comparison: Net Points
        net_a = row_a["Net Points"]
        net_b = row_b["Net Points"]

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

    # def get_points_for_boat(self, df_races: pd.DataFrame, boat_id, result_prefix: str) -> np.ndarray:
    #     return (df_races.loc[boat_id, f"{result_prefix}Points"].replace({pd.NA: np.nan}).to_numpy(dtype=float))

    #from functools import cmp_to_key

    # from functools import cmp_to_key
    # import numpy as np
    # import pandas as pd

    # def make_tie_breaker(self, df_races: pd.DataFrame):
    #     """
    #     Returns a comparator function for A8.1 and A8.2 tie-break sorting.
    #     df_races must contain races indexed by boat ID.
    #     """
    #     # Precompute race points for each ID (already sorted by race number)
    #     df_races = df_races.set_index("ID")
    #     boat_points = {bid: grp[f"Net Points"].astype(float).to_numpy() for bid, grp in df_races.groupby(level="ID", sort=False)}

    #     def cmp(a, b):
    #         """Comparator implementing RRS A8.1 and A8.2 (best-to-worst, then backwards)."""
    #         pa = boat_points[a]
    #         pb = boat_points[b]
    #         # 1. Sort each boat’s scores best → worst
    #         sa = np.sort(pa)
    #         sb = np.sort(pb)
    #         # Apply A8.1 Compare sorted (best→worst)
    #         for x, y in zip(sa, sb):
    #             if x != y:
    #                 return -1 if x < y else 1
    #         # If still tied → A8.2 backward through original races
    #         for x, y in zip(pa[::-1], pb[::-1]):  # reverse original race order
    #             if x != y:
    #                 return -1 if x < y else 1
    #         return 0  # complete tie

    #     return cmp

    # # def comparator(a_row, b_row):
    # #     a_id = a_row["ID"]
    # #     b_id = b_row["ID"]

    # #     # first compare Net Points
    # #     a_net = a_row[f"{result_prefix}Net Points"]
    # #     b_net = b_row[f"{result_prefix}Net Points"]

    # #     if a_net < b_net:
    # #         return -1
    # #     elif b_net < a_net:
    # #         return 1

    # #     # tied → apply A8.1 then A8.2
    # #     return compare_boats(a_id, b_id, df_races, result_prefix)

    # # def compare_boats(self, boat_a, boat_b, df_races, result_prefix):
    # #     pts_a = self.get_points_for_boat(df_races, boat_a, result_prefix)
    # #     pts_b = self.get_points_for_boat(df_races, boat_b, result_prefix)
    # #     return self.break_tie(pts_a, pts_b)

    # # def break_tie(self, points_a: np.ndarray, points_b: np.ndarray) -> int:
    # #     """
    # #     Apply A8.1 then A8.2.
    # #     """
    # #     r = self.tiebreak_a8_1(points_a, points_b)
    # #     if r != 0:
    # #         return r
    # #     r = self.tiebreak_a8_2(points_a, points_b)
    # #     if r != 0:
    # #         return r
    # #     return 0  # A8.3 ties remain

    # # def tiebreak_a8_1(self, points_a: np.ndarray, points_b: np.ndarray) -> int:
    # #     """
    # #     RRS A8.1: Compare sorted scores best→worst.
    # #     Returns:
    # #       -1 if A wins,
    # #        1 if B wins,
    # #        0 if still tied.
    # #     """
    # #     # a = points_a[~np.isnan(points_a)]
    # #     # b = points_b[~np.isnan(points_b)]

    # #     a_sorted = np.sort(points_a)
    # #     b_sorted = np.sort(points_b)

    # #     for pa, pb in zip(a_sorted, b_sorted):
    # #         if pa < pb:
    # #             return -1
    # #         elif pb < pa:
    # #             return 1
    # #     return 0  # still tied

    # # def tiebreak_a8_2(self, points_a: np.ndarray, points_b: np.ndarray) -> int:
    # #     """
    # #     RRS A8.2: If still tied after A8.1,
    # #     compare last race, then second last, etc.
    # #     Lower score wins.

    # #     Returns:
    # #       -1 if A wins,
    # #        1 if B wins,
    # #        0 if still tied.
    # #     """
    # #     # a = points_a[~np.isnan(points_a)]
    # #     # b = points_b[~np.isnan(points_b)]

    # #     # Ensure same number of races
    # #     assert len(points_a) == len(points_b), f"Check length {points_a} == length {points_b}"
    # #     n = min(len(points_a), len(points_b))
    # #     # Walk backwards
    # #     for i in range(1, n + 1):
    # #         pa = points_a[-i]
    # #         pb = points_b[-i]
    # #         if pa < pb:
    # #             return -1
    # #         elif pb < pa:
    # #             return 1
    # #     return 0

    # # def compute_series_scoresALT(
    # #     self,
    # #     result_prefix: str,
    # #     is_handicap: bool = False,
    # # ):  # -> pd.DataFrame:
    # #     # time_col = "Corrected Elapsed" if is_handicap else "Elapsed"
    # #     result_prefix = "Handicap " if is_handicap else ""
    # #     pts_col = f"{result_prefix}Points"
    # #     df_series = (self.series.df_races.groupby("ID")[pts_col].sum().reset_index(
    # #         name=f"{result_prefix}Total Points").sort_values(f"{result_prefix}Total Points").reset_index(drop=True))

    def races_with_drops_marked(self, df_scores: pd.DataFrame) -> pd.DataFrame:
        """For each boat tags race colums with dropped races.
        Use this prior to printing points to put dropped points in brackets.
        :returns: df_races with extra columns that tag the dropped races in the series.
        """
        df = self.series.df_races.copy()
        for boat_id, df_boat in df.groupby(level="ID"):
            dropped_idxs = df_scores.loc[
                boat_id, "Dropped Races"]  # list of race numbers
            mask = df_boat.index.get_level_values("Race No").isin(dropped_idxs)
            df.loc[df_boat.index, "Discard"] = mask
        # with pd.option_context("display.max_rows", None, "display.max_columns", None, "display.width", 0, "display.max_colwidth", None, "display.precision", 3,
        #                        "display.expand_frame_repr", False):
        #     logger.debug(f'df \t= \n{df}')
        return df

    def format_placings(self, df_races: pd.DataFrame) -> pd.Series:
        """Ties can have half marks so one decimal place is required.
        :param df_races: 
        :returns: formated string with () around discards.
        """

        # df = pd.Series(df_races.apply(lambda row: f"({int(row['Points'])})" if row["Discard"] else f"{int(row['Points'])}", axis=1))
        # with pd.option_context("display.max_rows", None, "display.max_columns", None, "display.width", 0, "display.max_colwidth", None, "display.precision", 3,
        #                        "display.expand_frame_repr", False):
        #     logger.debug(f'df \t= \n{df}')
        # logger.warning('FIXME: Remove PDB!')
        # import pdb
        # pdb.set_trace()  #### FIXME PDB ####
        return pd.Series(
            df_races.apply(lambda row: f"({row['Points']:.1f})"
                           if row["Discard"] else f"{row['Points']:.1f}",
                           axis=1))
