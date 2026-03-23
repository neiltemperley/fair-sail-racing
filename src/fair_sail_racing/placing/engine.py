from __future__ import annotations

import logging
import sys
from dataclasses import dataclass, field
from typing import TYPE_CHECKING

import pandas as pd

from ..placing.code_specs import scoring_codes_selection
from ..columns.canonical import Col
from ..columns.semantic import SemanticCol, canonical
from ..utils import FleetType
from ..group import GroupType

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

    def compute_group_placings(
        self,
        df_placings: pd.DataFrame,
        team_missing_member_points=10,
        team_best_n=3,
    ):
        """Calcs scores according to a given groups given in df_competitors.
            Boats must be registered.

        :param df_placings: multi-index [Col.RACE_NO, Col.ID]
        :param max_points: points for make-up members if numbers < min_group_number
        :param n_group_scored: number of group competitors counted.
        :returns: 
        
        """
        TEAM_POINTS = canonical(SemanticCol.TEAM_POINTS, fleet=self.fleet)
        corrected_pts_col = canonical(SemanticCol.CORRECTED_RACE_POINTS,
                                      self.fleet)

        # with pd.option_context("display.max_rows", 10, "display.max_columns", None, "display.width", 0, "display.max_colwidth", None, "display.precision", 3, "display.expand_frame_repr", False): # yapf: disable
        #     logger.debug(f'df_placings \t= \n{df_placings}')

        # Combined placings and groups.  No group placings yet.
        df_boat_placings_groups = df_placings.join(
            self.series.df_group_memberships, on=Col.ID, how="left")
        #  assert self.series.df_group_memberships.index.is_unique
        # ==============================================================

        df_races_divs = df_boat_placings_groups[df_boat_placings_groups[
            Col.GROUP_TYPE] == GroupType.DIVISION].reset_index()

        # Multi-index:
        df_races_divs = df_races_divs.set_index(
            [Col.GROUPING, Col.RACE_NO, Col.GROUP]).sort_index()
        # --------------------------------------------------------------
        # logger.warning('FIXME: This belongs in validation!')
        # dupes = df_divisions.duplicated(
        #     subset=[Col.RACE_NO, Col.GROUPING, Col.GROUP,
        #             Col.ID])  # pyright: ignore
        # assert not dupes.any(), (
        #     "Duplicate competitor in same division per race:\n"
        #     f"{df_divisions.loc[dupes]}")
        # --------------------------------------------------------------

        # Rank competitors within each division per race
        dfm_divisions_ranks = df_races_divs.copy()
        dfm_divisions_ranks["Rank"] = (dfm_divisions_ranks.groupby(
            [Col.RACE_NO, Col.GROUPING,
             Col.GROUP])[corrected_pts_col].rank(method="min", ascending=True))

        # ==============================================================
        # Teams
        # Set up multi-index scoring DataFrame:
        df_races_teams = df_boat_placings_groups[df_boat_placings_groups[
            Col.GROUP_TYPE] == GroupType.TEAM].reset_index()

        df_races_teams = df_races_teams.set_index(
             [Col.GROUPING, Col.RACE_NO, Col.GROUP]).sort_index()

        df_races_teams["_rank_in_team"] = (
            df_races_teams
            .groupby(level=[Col.GROUPING, Col.GROUP, Col.RACE_NO])[corrected_pts_col]
            .rank(method="first", ascending=True)
        )

        # ==============================================================
        # Score for race:
        def score_team(group):
            # sort by corrected points (low is good)
            g = group.sort_values(corrected_pts_col)
            # take best N
            top = g[corrected_pts_col].iloc[:team_best_n]
            # pad if needed
            if len(top) < team_best_n:
                missing = team_best_n - len(top)
                penalty = pd.Series([team_missing_member_points] * missing)
                top = pd.concat([top, penalty], ignore_index=True)
            return top.sum()
        # ==============================================================
        dfm_teams_scores = (df_races_teams
                            # .groupby(level=[0, 1, 2])
                            .groupby(level=[Col.GROUPING, Col.GROUP, Col.RACE_NO])
                            .apply(score_team).to_frame(name=TEAM_POINTS))

        dfm_teams_scores = dfm_teams_scores.reorder_levels(
            [Col.GROUPING, Col.RACE_NO, Col.GROUP]
        ).sort_index()

        # # Easier to handle discards:
        # pivot_scores = (dfm_team_scores.reset_index().pivot_table(
        #     index=[Col.GROUPING, Col.GROUP],
        #     columns=Col.RACE_NO,
        #     values=TEAM_POINTS))

        # with pd.option_context("display.max_rows", None, "display.max_columns", None, "display.width", 0, "display.max_colwidth", None, "display.precision", 3, "display.expand_frame_repr", False): # yapf: disable
        #     logger.debug(f'dfm_divisions_ranks \t= \n{dfm_divisions_ranks}')
        # with pd.option_context("display.max_rows", None, "display.max_columns", None, "display.width", 0, "display.max_colwidth", None, "display.precision", 3, "display.expand_frame_repr", False): # yapf: disable
        #     logger.debug(f'dfm_team_scores \t= \n{dfm_teams_scores}')

        return dfm_divisions_ranks, dfm_teams_scores


    def _compute_race_placing_correction(self, df: pd.DataFrame,
                                         max_penalty: int) -> pd.DataFrame:
        """Make place adjustments for scoring penalties or redress.
        If a penaltiy is prevented from exceeding the max race penalty.
        :param df: has same shape as self.series.df_races
        """
        pts_col = canonical(SemanticCol.RACE_POINTS, self.fleet)
        corrected_pts_col = canonical(SemanticCol.CORRECTED_RACE_POINTS,
                                      self.fleet)


        scs = scoring_codes_selection(is_placing_penalty=True)

        df[corrected_pts_col] = df[pts_col]  # initialise.
        for code in scs:
            mask = self.series.df_races[Col.SCORING_CODE] == code
            df.loc[mask, corrected_pts_col] = (
                df.loc[mask, pts_col] +
                self.series.df_races.loc[mask, Col.SCORING_PENALTY_OR_REDRESS])

        # Clamp per race
        # max_penalty_per_race = df.groupby(level="Race")[Col.RACE_PLACE].transform("max") + 1
        #
        # Clamp same for all races:
        max_penalty_per_race = max_penalty
        df[corrected_pts_col] = df[corrected_pts_col].clip(
            upper=max_penalty_per_race)



        # with pd.option_context("display.max_rows", 20, "display.max_columns", None, "display.width", 0, "display.max_colwidth", None, "display.precision", 3, "display.expand_frame_repr", False): # yapf: disable
        #     logger.debug(f'df \t= \n{df}')
        #     logger.debug(f'df.types \t= \n{df.dtypes}')  # or df.dtypes["A"]
        return df

    # def compute_race_placing_correction(self) -> pd.DataFrame:
    #     """Make place adjustments for scoring penalties or redress.
    #     """
    #     # logger.warning('FIXME: TODO')
    #     df_races = self.series.df_races
    #     scs = scoring_codes_selection(is_placing_penalty=True)
    #     for code in scs:
    #         code_spec = ALL_CODE_SPECS[code]
    #         mask = df_races[Col.SCORING_CODE] == code_spec.code
    #         df_races.loc[mask, Col.CORRECTED_RACE_PLACE] = (
    #             df_races.loc[mask, Col.RACE_PLACE] +
    #             df_races.loc[mask, Col.SCORING_PENALTY_OR_REDRESS])
    #     return df_races

    def compute_race_placings_and_rank(self) -> pd.DataFrame:
        """
        Assign positions and low-point scores for each race based on elapsed or corrected times.

        Ties are given equal positions and average points (e.g. two tied for 2nd each receive 2.5 points).
        Non-finishers (e.g. DNS, DNF, DSQ) receive points equal to number_of_finishers + 1.
        :return: Multi-index DataFrame matching self.series.df_races with Col.PLACE and Col.POINTS
        """
        # with pd.option_context("display.max_rows", 10, "display.max_columns", None, "display.width", 0, "display.max_colwidth", None, "display.precision", 3, "display.expand_frame_repr", False): # yapf: disable
        #     logger.debug(f'self.series.df_races \t= \n{self.series.df_races}')

        # Empty frame for holding placings and points only.  Has self.series.df_races structure
        df_placings = pd.DataFrame(index=self.series.df_races.index)

        # Placing are based on this column:
        logger.warning('FIXME: Yardstick version')
        time_col = canonical(
            Col.RACE_HANDICAP_CORRECTED_ELAPSED) if self.fleet is FleetType.HANDICAP else canonical(
                Col.ELAPSED)
        # Get the Scratch or Handicap column names:
        placing_col = canonical(SemanticCol.RACE_PLACE, self.fleet)
        pts_col = canonical(SemanticCol.RACE_POINTS, self.fleet)
        # Note: Ranking depends on final points not placing.
        rank_col = canonical(SemanticCol.RACE_RANK, self.fleet)

        # Initialise:
        n_competitors = self.series.df_competitors[Col.REGISTERED].sum() # Number competing and counted. len(self.series.df_competitors)
        df_placings[placing_col] = pd.NA # self.series.df_races[canonical(Col.STATUS)]  # e.g. OK, DNC yapf: disable
        df_placings[pts_col] = n_competitors + 1  # penalty value
        #df_placings[rank_col] = pd.NA
        # df[Col.SCORING_CODE] = self.series.df_races[Col.SCORING_CODE]
        # df[Col.SCORING_PENALTY_OR_REDRESS] = self.series.df_races[Col.SCORING_PENALTY_OR_REDRESS]

        df_placings = df_placings.astype({
            placing_col: "string",
            pts_col: float,
            #rank_col: "Int64",
        })

        # with pd.option_context("display.max_rows", 10, "display.max_columns", None, "display.width", 0, "display.max_colwidth", None, "display.precision", 3, "display.expand_frame_repr", False): # yapf: disable
        #     logger.debug(f'df \t= \n{df_placings}')
        # def non_empty(df) -> pd.Series:
        #     """Only non-empty columns."""
        #     return df.loc[:, df.notna().any()]

        her_points = n_competitors
        max_penalty_pts = n_competitors + 1


        # --------------------------------------------------------------
        df = self.series.df_races
        df_placings_cols = df_placings.columns

        # --- Masks for valid racers ---
        valid_mask = df[Col.VALID].fillna(False).astype(bool)

        # --- HANDICAP HER mask ---
        if self.fleet is FleetType.HANDICAP:
            her_mask = df[Col.NOMINAL_HER].fillna(False).astype(bool)
            place_mask = valid_mask & ~her_mask
        else:
            place_mask = valid_mask

        # --- NA logging per race (only for races that actually have NAs) ---
        na_mask = df[Col.VALID].isna()
        races_with_na = df.loc[na_mask].groupby(level=Col.RACE_NO)
        for race_no, df_na_race in races_with_na:
            with pd.option_context("display.max_rows", 10, "display.max_columns", None, "display.width", 0, "display.max_colwidth", None, "display.precision", 3, "display.expand_frame_repr", False): # yapf: disable
                logger.error(f'Found NAs in {Col.VALID} for race {race_no}. df_race =\n{df_na_race}')

        # --- Subset placing and non-placing boats ---
        df_places = df.loc[place_mask].copy()
        df_non_places = df.loc[~place_mask].copy()

        # --- Assign placings & points for scoring boats ---
        df_places[placing_col] = (
            df_places.groupby(level=Col.RACE_NO)[time_col]
            .rank(method="min")
            .astype("Int64")
            .astype(str)
        )
        df_places[pts_col] = (
            df_places.groupby(level=Col.RACE_NO)[time_col]
            .rank(method="average")
            .astype(float)
        )

        # --- Non-placing boats (not valid or HER) ---
        if self.fleet is FleetType.HANDICAP:
            df_non_places[placing_col] = Col.NOMINAL_HER
            df_non_places[pts_col] = her_points

        # Assign max penalty points and overwrite placing for invalid non-placing boats
        invalid_mask = ~df_non_places[Col.VALID].fillna(False).astype(bool)
        df_non_places.loc[invalid_mask, pts_col] = max_penalty_pts
        df_non_places.loc[invalid_mask, placing_col] = df_non_places.loc[invalid_mask, Col.SCORING_CODE].astype(str)

        # --- Recombine all boats ---
        upd = pd.concat([df_places, df_non_places])

        df_placings.loc[upd.index, df_placings_cols] = upd[df_placings_cols]




        # # --- Assign positions within each race ---
        # for race_no, df_race in self.series.df_races.groupby(level=Col.RACE_NO,
        #                                                      sort=False):
        #     # df_race[rank_col] = pd.NA

        #     # Subset of racers to score:
        #     if Col.VALID not in df_race.columns:
        #         raise KeyError(f'"{Col.VALID}" column missing from df_race')
        #     valid_na_mask = df_race[Col.VALID].isna()
        #     if bool(valid_na_mask.any()):
        #         with pd.option_context("display.max_rows", 10, "display.max_columns", None, "display.width", 0, "display.max_colwidth", None, "display.precision", 3, "display.expand_frame_repr", False): # yapf: disable
        #             logger.error(f'Programing error. Found NAs in {Col.VALID}. df_race \t= \n{df_race}')
        #     valid_mask = (df_race[Col.VALID].fillna(False).astype(bool))
        #     # logger.debug(f'valid_mask \t= \n{valid_mask}')

        #     if self.fleet is FleetType.HANDICAP:
        #         if Col.NOMINAL_HER not in df_race.columns:
        #             raise KeyError(f'{Col.NOMINAL_HER} column missing from df_race (HANDICAP fleet).')
        #         her_mask = (df_race[Col.NOMINAL_HER].fillna(False).astype(bool))
        #     else:
        #         her_mask = None  # not used

        #     # --- Subset racers ---
        #     if self.fleet is FleetType.HANDICAP:
        #         place_mask = valid_mask & ~her_mask # type: ignore
        #     else:
        #         place_mask = valid_mask

        #     df_places = df_race.loc[place_mask].sort_values(time_col).copy()
        #     df_non_places = df_race.loc[~place_mask].copy()

        #     # --- Assign placings & points ---
        #     if not df_places.empty:
        #         # Placings (ties share lowest rank)
        #         df_places[placing_col] = (
        #             df_places[time_col]
        #             .rank(method="min")
        #             .astype("Int64") # position numbers (ties share same rank) Int64 is nullable. Rank returns floats.
        #             .astype(str)
        #         )

        #         # Points (low-point system, averaged for ties)
        #         df_places[pts_col] = (
        #             df_places[time_col]
        #             .rank(method="average")
        #             .astype(float)
        #         )

        #     # Initialise values for Non-placing boats:
        #     if self.fleet is FleetType.HANDICAP:
        #         df_non_places[placing_col] = Col.NOMINAL_HER
        #         df_non_places[pts_col] = her_points

        #     # logger.debug(f'df_non_places \t= \n{df_non_places}')
        #     # Ensure df_non_places is not empty
        #     if not df_non_places.empty:
        #         invalid_mask = ~df_non_places[Col.VALID].fillna(False).astype(bool)

        #         # Ensure column exists
        #         if pts_col not in df_non_places.columns:
        #             df_non_places[pts_col] = max_penalty_pts

        #         # Only assign if there is at least one invalid row
        #         if invalid_mask.any():
        #             df_non_places.loc[invalid_mask, pts_col] = max_penalty_pts # overwrite any HERs

        #             # if Col.STATUS not in df_non_places.columns:
        #             #     raise KeyError('Col.STATUS column missing from df_race')
        #             # logger.debug(f'invalid_mask \t= \n{invalid_mask}')
        #             # Overwrite placing with non-finish code:
        #             df_non_places.loc[invalid_mask, placing_col] = (df_non_places.loc[invalid_mask, Col.SCORING_CODE].astype(str))
        #             # df_non_places.loc[invalid_mask, pts_col] = invalid_pts

        #     # logger.debug(f'df_non_places \t= \n{df_non_places}')


        #     # Reconstruct race results:
        #     #upd = pd.concat([non_empty(df_places), non_empty(df_non_places)])
        #     upd = pd.concat([df_places, df_non_places])


        #     # --------------------------------------------------------------
        #     # df.update(upd) # ..AVOID.  THIS HAS PROBLEMS.  Use this:...
        #     # Update one race in df:
        #     # with pd.option_context("display.max_rows", 10, "display.max_columns", None, "display.width", 0, "display.max_colwidth", None, "display.precision", 3, "display.expand_frame_repr", False): # yapf: disable
        #     #     logger.debug(f'upd \t= \n{upd}')
        #     #     logger.debug(f'df \t= \n{df_placings}')
        #     #     logger.debug(f'df_placings.columns \t= \n{df_placings.columns}')


        #     df_placings.loc[upd.index, df_placings.columns] = upd[df_placings.columns]

        # Finally apply any scoring penalties or redress:
        df_corrected_placings = self._compute_race_placing_correction(df_placings, max_penalty_pts)

        corrected_pts_col = canonical(SemanticCol.CORRECTED_RACE_POINTS,
                                      self.fleet)
        df_corrected_placings[rank_col] = (
            df_corrected_placings
            .groupby(level=Col.RACE_NO)[corrected_pts_col]
            .rank(method="min").astype("Int64")
        )
        # ==============================================================
        # Rankings per race:
        rank_col = canonical(SemanticCol.RACE_RANK, self.fleet)
        mask_not_her = ~self.series.df_races[Col.NOMINAL_HER]
        # Initialise:
        df_corrected_placings[rank_col] = pd.Series(pd.NA, index=df_corrected_placings.index, dtype="Int64")

        if self.fleet == FleetType.HANDICAP:
            # Only rank valid races:
            df_corrected_placings.loc[mask_not_her, rank_col] = (
                df_corrected_placings.groupby(Col.RACE_NO, group_keys=False)[corrected_pts_col]
                .rank(method="min")
                .astype("Int64")
            )
        else:
            # Set rank based on final points:
            df_corrected_placings[rank_col] = (
                df_corrected_placings.groupby(Col.RACE_NO, group_keys=False)[corrected_pts_col]
                .rank(method="min")
                .astype("Int64")
            )
        # ==============================================================

        self.df_placings = df_corrected_placings

        # with pd.option_context("display.max_rows", 10, "display.max_columns", None, "display.width", 0, "display.max_colwidth", None, "display.precision", 3, "display.expand_frame_repr", False): # yapf: disable
        #     logger.debug(f'df_corrected_placings \t= \n{df_corrected_placings}')
        return df_corrected_placings




@dataclass
class HandicapPlacings(RacePlacings):
    fleet: FleetType = FleetType.HANDICAP


@dataclass
class ScratchPlacings(RacePlacings):
    fleet: FleetType = FleetType.SCRATCH
