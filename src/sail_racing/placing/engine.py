from __future__ import annotations

import logging
import sys
from dataclasses import dataclass, field
from typing import TYPE_CHECKING

import pandas as pd
from pandas.io.stata import _pad_bytes

from ..columns.semantic import SemanticCol, canonical
from ..exporters.html_tables import Col
#from .discards import Discards
from ..utils import FleetType, non_finish_codes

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
class RacePlacings:
    series: "Series"
    fleet: FleetType = field(init=False)  # SCRATCH OR FleetType.HANDICAP
    df_placings: pd.DataFrame = field(init=False)

    def compute_race_placings(self) -> pd.DataFrame:
        """
        Assign positions and low-point scores for each race based on elapsed or corrected times.

        Ties are given equal positions and average points (e.g. two tied for 2nd each receive 2.5 points).
        Non-finishers (e.g. DNS, DNF, DSQ) receive points equal to number_of_finishers + 1.
        :return: Multi-index DataFrame matching self.series.df_races with Col.PLACE and Col.POINTS
        """
        # with pd.option_context("display.max_rows", 10, "display.max_columns", None, "display.width", 0, "display.max_colwidth", None, "display.precision", 3, "display.expand_frame_repr", False): # yapf: disable
        #     logger.debug(f'self.series.df_races \t= \n{self.series.df_races}')
        fleet = self.fleet
        df = pd.DataFrame(index=self.series.df_races.index
                          )  # empty frame with self.series.df_races structure

        if non_finish_codes is None:
            raise ValueError(
                f'Bad or missing non_finish_codes = {non_finish_codes}')

        # Placing are based on this column:
        time_col = canonical(
            Col.CORRECTED_ELAPSED) if fleet is FleetType.HANDICAP else canonical(
                Col.ELAPSED)
        placing_col = canonical(SemanticCol.RACE_PLACE, fleet)  # f"{result_prefix}Placing"
        pts_col = canonical(SemanticCol.RACE_POINTS, fleet)  # = f"{result_prefix}Points"

        # Initialise:
        df[placing_col] = self.series.df_races[canonical(Col.STATUS)]  # e.g. OK, DNC yapf: disable
        df[pts_col] = len(self.series.df_competitors) + 1  # penalty value


        df = df.astype({
            placing_col: str,
            pts_col: float,
        })

        # def non_empty(df) -> pd.Series:
        #     """Only non-empty columns."""
        #     return df.loc[:, df.notna().any()]

        # --- Assign positions within each race ---
        for race_no, df_race in self.series.df_races.groupby(level="Race No",
                                                             sort=False):

            n_competitors = len(self.series.df_competitors)
            her_points = n_competitors
            invalid_pts = n_competitors + 1

            # Subset of racers to score:
            if "Valid" not in df_race.columns:
                raise KeyError('"Valid" column missing from df_race')
            valid_mask = (df_race["Valid"].fillna(False).astype(bool))
            # logger.debug(f'valid_mask \t= \n{valid_mask}')

            if fleet is FleetType.HANDICAP:
                if canonical(Col.NOMINAL_HER) not in df_race.columns:
                    raise KeyError(f'{canonical(Col.NOMINAL_HER)} column missing from df_race (HANDICAP fleet).')
                her_mask = (df_race[canonical(Col.NOMINAL_HER)].fillna(False).astype(bool))
            else:
                her_mask = None  # not used

            # --- Subset racers ---
            if fleet is FleetType.HANDICAP:
                place_mask = valid_mask & ~her_mask # type: ignore
            else:
                place_mask = valid_mask

            df_places = df_race.loc[place_mask].sort_values(time_col).copy()
            df_non_places = df_race.loc[~place_mask].copy()

            # --- Assign placings & points ---
            if not df_places.empty:
                # Placings (ties share lowest rank)
                df_places[placing_col] = (
                    df_places[time_col]
                    .rank(method="min")
                    .astype("Int64") # position numbers (ties share same rank) Int64 is nullable. Rank returns floats.
                    .astype(str)
                )

                # Points (low-point system, averaged for ties)
                df_places[pts_col] = (
                    df_places[time_col]
                    .rank(method="average")
                    .astype(float)
                )

            # Initialise values for Non-placing boats:
            if fleet is FleetType.HANDICAP:
                df_non_places[placing_col] = canonical(Col.NOMINAL_HER)
                df_non_places[pts_col] = her_points

            # logger.debug(f'df_non_places \t= \n{df_non_places}')
            # Ensure df_non_places is not empty
            if not df_non_places.empty:
                invalid_mask = ~df_non_places["Valid"].fillna(False).astype(bool)

                # Ensure column exists
                if pts_col not in df_non_places.columns:
                    df_non_places[pts_col] = invalid_pts

                # Only assign if there is at least one invalid row
                if invalid_mask.any():
                    df_non_places.loc[invalid_mask, pts_col] = invalid_pts # overwrite any HERs

                    if "Status" not in df_non_places.columns:
                        raise KeyError('"Status" column missing from df_race')
                    # logger.debug(f'invalid_mask \t= \n{invalid_mask}')
                    # Overwrite placing with non-finish code:
                    df_non_places.loc[invalid_mask, placing_col] = (df_non_places.loc[invalid_mask, "Status"].astype(str))
                    # df_non_places.loc[invalid_mask, pts_col] = invalid_pts

            # logger.debug(f'df_non_places \t= \n{df_non_places}')

            # ##############################################################

            # # her_points = len(self.series.df_competitors)
            # # invalid_pts = len(self.series.df_competitors) + 1

            # # Subset of racers to score:
            # her_mask = df_race["HER"]  #
            # valid_mask = df_race["Valid"]

            # # if fleet is FleetType.HANDICAP:
            # #     df_places = df_race.loc[(valid_mask & ~her_mask)].sort_values(time_col).copy() # yapf: disable
            # #     df_non_places = df_race.loc[~(valid_mask & ~her_mask)].copy()
            # # else:
            # #     df_places = df_race.loc[valid_mask].sort_values(time_col).copy() # yapf: disable
            # #     df_non_places = df_race.loc[~valid_mask].copy()

            # # Assign positions with ties handled (average position)
            # if not df_places.empty:
            #     # logger.debug(f'df_places \t= \n{df_places}')
            #     df_places[placing_col] = df_places[time_col].rank(
            #         method="min").astype(
            #             "Int64").astype(str) # position numbers (ties share same rank) Int64 is nullable. Rank returns floats.
            #     # Points with tie averaging (low-point)
            #     df_places[pts_col] = (df_places[time_col].rank(
            #         method="average").astype(
            #             float))

            # if fleet is FleetType.HANDICAP:
            #     # Initialise with HER values:
            #     df_non_places[placing_col] = "HER"
            #     df_non_places[pts_col] = her_points  # N competitors
            # # Override with invalid races:
            # invalid_mask = ~df_non_places["Valid"]
            # df_non_places.loc[invalid_mask, placing_col] = df_non_places.loc[invalid_mask, "Status"] # yapf: disable
            # logger.debug(f'df_race["Valid"] \t= \n{df_race["Valid"]}')
            # logger.debug(f'invalid_mask \t= \n{invalid_mask}')
            # logger.debug(f'pts_col \t= \n{pts_col}')
            # df_non_places.loc[invalid_mask, pts_col] = invalid_pts



            # Reconstruct race results:
            #upd = pd.concat([non_empty(df_places), non_empty(df_non_places)])
            upd = pd.concat([df_places, df_non_places])

            # with pd.option_context("display.max_rows", None, "display.max_columns", None, "display.width", 0, "display.max_colwidth", None, "display.precision", 3, "display.expand_frame_repr", False): # yapf: disable
            #      logger.debug(f'upd \t= \n{upd}')
            #      logger.debug(f'upd.types \t= \n{upd.dtypes}')
            #      logger.debug(f'non_empty(df_places) \t= \n{non_empty(df_places)}') # yapf: disable
            #      logger.debug(f'non_empty(df_places).types \t= \n{non_empty(df_places).dtypes}') # yapf: disable
            #      logger.debug(f'non_empty(df_non_places) \t= \n{non_empty(df_non_places)}')      # yapf: disable
            #      logger.debug(f'non_empty(df_non_places) \t= \n{non_empty(df_non_places).dtypes}') # yapf: disable

            # for col in upd.columns.intersection(df.columns):
            #     if upd[col].dtype != df[col].dtype:
            #         logger.debug(f'col \t= \n{col}')
            #         print(col, df[col].dtype, "←", upd[col].dtype)

            # --------------------------------------------------------------
            # with pd.option_context("display.max_rows", 10, "display.max_columns", None, "display.width", 0, "display.max_colwidth", None, "display.precision", 3, "display.expand_frame_repr", False): # yapf: disable
            #     logger.debug(f'upd[df.columns] \t= \n{upd[df.columns]}')
            #     logger.debug(f'df.loc[upd.index, df.columns]\t= \n{df.loc[upd.index, df.columns]}')
            # logger.debug(f'df.columns\t= \n{df.columns}')
            # logger.debug(f'df.types \t= \n{df.dtypes}') # or df.dtypes["A"]
            #
            # df.update(upd) # ..AVOID.  THIS HAS PROBLEMS.  Use this:...
            # Update one race in df:
            df.loc[upd.index, df.columns] = upd[df.columns]


            # with pd.option_context("display.max_rows", None, "display.max_columns", None, "display.width", 0, "display.max_colwidth", None, "display.precision", 3, "display.expand_frame_repr", False): # yapf: disable
            #     logger.debug(f'fleet \t= {fleet}')
            #     logger.debug(f'df \t= \n{df}')
            #     logger.debug(f'df.columns \t= \n{df.columns}')
            #     logger.debug(f'upd.index \t= \n{upd.index}') # (Race No, Sail No)

        # # --------------------------------------------------------------
        # df = df.astype({
        #     placing_col: str,
        #     pts_col: float,
        # })
        # --------------------------------------------------------------
        # with pd.option_context("display.max_rows", 20, "display.max_columns", None, "display.width", 0, "display.max_colwidth", None, "display.precision", 3, "display.expand_frame_repr", False): # yapf: disable
        #     logger.debug(f'fleet = {fleet}; self.df \t= \n{df}')
        # logger.debug(f'df.types \t= \n{df.dtypes}')
        # --------------------------------------------------------------

        # # --------------------------------------------------------------
        # if self.fleet is FleetType.HANDICAP:
        #     n_discards, n_her_required = self.series.handicap_settings.get_discards_allowed(
        #         race_count=len(self.series.df_races))
        # else:
        #     n_her_required= 0
        # logger.debug(f'n_her_required \t= {n_her_required}')

        # df_work = self.series.df_races.copy()
        # df_work["_HER_seq"] = (df_work.groupby(level="ID")[canonical(Col.VALID)].cumsum())
        # df_work[canonical(Col.NOMINAL_HER)] = (df_work[canonical(Col.VALID)] & (df_work["_HER_seq"] <= n_her_required))

        # her_counts: pd.Series = pd.Series(df_work.groupby(level="ID")[canonical(Col.NOMINAL_HER)].sum())
        # assert her_counts.le(n_her_required).all(), "A boat has more HERs scored than allowed"
        # with pd.option_context("display.max_rows", 10, "display.max_columns", None, "display.width", 0, "display.max_colwidth", None, "display.precision", 3, "display.expand_frame_repr", False): # yapf: disable
        #     logger.debug(f'df_work \t= \n{df_work}')

        # df = df.assign(her_scored=df_work[canonical(Col.NOMINAL_HER)]) # write back


        # with pd.option_context("display.max_rows", 10, "display.max_columns", None, "display.width", 0, "display.max_colwidth", None, "display.precision", 3, "display.expand_frame_repr", False): # yapf: disable
        #     logger.debug(f'df \t= \n{df}')
        # --------------------------------------------------------------

        self.df_placings = df
        return self.df_placings



@dataclass
class HandicapPlacings(RacePlacings):
    fleet: FleetType = FleetType.HANDICAP


@dataclass
class ScratchPlacings(RacePlacings):
    fleet: FleetType = FleetType.SCRATCH
