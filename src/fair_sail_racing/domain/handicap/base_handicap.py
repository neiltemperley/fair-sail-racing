# Copyright (c) 2025-2026 Neil Temperley
# SPDX-License-Identifier: MIT
# See the LICENSE file in the project root for full license text.
# https://github.com/neiltemperley/fair-sail-racing

import logging
from dataclasses import dataclass

import numpy as np
import pandas as pd

from fair_sail_racing.schema import Code, Col

# ##############################################################
logger = logging.getLogger(__name__)
# ##############################################################


@dataclass
class HandicapModel:

    def assign_blend_factors(self, df_races: pd.DataFrame,
                             n_her_required: int) -> pd.DataFrame:
        raise NotImplementedError(
            'Subclasses must implement "assign_blend_factors()"')

    def calc_handicap_data(self, df_competitors: pd.DataFrame,
                           df_races: pd.DataFrame):
        raise NotImplementedError(
            'Subclasses must implement "calc_handicap_data()"')

    def log_performance_to_performance(self, log_performance):
        """Convert log value back to peformance
        :param log_performance: float or vector
        :returns: 
        """
        return (np.exp(log_performance) - 1)

    def _calculate_her(self, df_races: pd.DataFrame,
                       n_her_required: int) -> pd.DataFrame:
        """
        Calculate which races will be Handicap Establishment Races.
        For each boat, these are the first n_her_required races that have valid finishes.
        Results marked Col.HANDICAP_EXCLUDE don't help establish a handicap, so
        they are neither counted nor made HERs; they are scored normally.
        Updates df_races with extra columns indicating HER status.
        _, n_her_required = self.series.handicap_settings.get_discards_allowed(race_count=len(self.series.df_races))
     
        :param df_races: 
        :param n_her_required: 
        :returns: modified df_races Col.VALID_COUNT and Col.NOMINAL_HER added.

        """
        # if self.fleet is not FleetType.HANDICAP:
        #     logger.warning(f'Call to calculate_her() without handicap.')
        #     return
        # _, n_her_required = self.series.handicap_settings.get_discards_allowed(race_count=len(self.series.df_races))
        # logger.debug(f'n_her_required \t= {n_her_required}')

        df_work = df_races.copy()

        # --------------------------------------------------------------
        valid_time = df_work[Col.TIME_YARDSTICK_HANDICAP_POST_REDRESS].notna()
        excluded = valid_time & df_work[Col.HANDICAP_EXCLUDE]
        used_for_handicap = valid_time & ~excluded
        df_work[Col.VALID_COUNT] = (used_for_handicap.groupby(
            df_work[Col.ID]).cumsum())

        # --------------------------------------------------------------
        # Any result with a valid Col.TIME_YARDSTICK_HANDICAP_REDRESS can be used
        # as a Handicap Establishment Race, unless excluded from handicapping!
        df_work[Col.NOMINAL_HER] = (
            used_for_handicap
            & (df_work[Col.VALID_COUNT] <= n_her_required))

        # --------------------------------------------------------------
        df_work[Col.FIRST_VALID_PRE_RACE_HANDICAP] = False
        df_work[Col.FIRST_VALID_PRE_RACE_HANDICAP] = (
            df_work[Col.VALID_COUNT] == n_her_required + 1)

        her_counts: pd.Series = pd.Series(
            df_work.groupby(Col.ID)[Col.NOMINAL_HER].sum())
        assert her_counts.le(
            n_her_required).all(), "A boat has more HERs scored than allowed"

        # --------------------------------------------------------------
        # Scored using a handicap that isn't established yet:
        mask_early = excluded & (df_work[Col.VALID_COUNT] < n_her_required)
        for _, row in df_work.loc[mask_early].iterrows():
            logger.warning(
                f'Race {row[Col.RACE_NO]}, boat "{row[Col.BOAT_NO]}": '
                f'"{Col.HANDICAP_EXCLUDE}" is set before this boat\'s handicap is '
                "established. The race is scored normally and doesn't count as a "
                f"Handicap Establishment Race ({Code.HANDICAP_ESTABLISHMENT_RACE}).")

        # df_placings = pd.DataFrame(index=df_work.index)
        # df_placings[Col.NOMINAL_HER] = df_work[Col.NOMINAL_HER]

        # self.df_placings = self.df_placings.assign(xHER=df_work[Col.NOMINAL_HER]) # write back
        # with pd.option_context("display.max_rows", 10, "display.max_columns", None, "display.width", 0, "display.max_colwidth", None, "display.precision", 3, "display.expand_frame_repr", False): # yapf: disable
        #     logger.debug(f'df_work \t= \n{df_work}')
        #     logger.debug(f'df_placings \t= \n{df_placings}')
        return df_work

    def race_statistics_OLD(self, df_races, race_n, ids_valid, read_name: str,
                            write_name: str):
        """Helper  function
        :param df_races: 
        :param race_n: 
        :param ids_valid: 
        :param read_name: 
        :param write_name: 
        :returns: 
        """
        subset = df_races.loc[(race_n, ids_valid), f"{read_name}"]
        mean = subset.mean() if not subset.empty else np.nan
        std = subset.std() if not subset.empty else np.nan
        df_races.loc[(race_n, ids_valid), f"{write_name} Mean"] = mean
        df_races.loc[(race_n, ids_valid), f"{write_name} Std Devn"] = std

    def performance_mean_abs_deviation_OLD(self, df_race: pd.DataFrame):
        """Mean Absolute Deviation.
        Shows how well handicapping is working.
        Absolute Deviation is less liable to be affected by outliers than a variance-style residual.
        

        :param df_race: 
        :returns: 

        """
        # Expected vs Predicted
        deviations = df_race[Col.PERFORMANCE_RACE_SCRATCH] - df_race[
            Col.HANDICAP_PRE_RACE]
        mad = deviations.abs().mean()
        # Alternative [more robust in large fleets.]
        #median_residual = deviations.median()
        #mad = (deviations - median_residual).abs().median()
        return mad

    def carry_forward_by_id(
        self,
        df: pd.DataFrame,
        *,
        race_from: int,
        race_to: int,
        src_col: str,
        dst_col: str,
        initialise: object = np.nan,
    ) -> None:
        """Carry values forward from one race to the next by ID.

        Assumes df has Col.RACE_NO and Col.ID as ordinary columns.

        - Values are aligned by ID
        - Missing IDs are skipped
        - Extra IDs are left initialised
        - Never raises KeyError or length-mismatch errors

        :param df: 
        :param race_from: 
        :param race_to: 
        :param src_col: 
        :param dst_col: 
        :param initialise: 
        :returns: 

        """

        # Initialise destination race
        mask_dst = df[Col.RACE_NO] == race_to
        df.loc[mask_dst, dst_col] = initialise

        # Source values
        mask_src = df[Col.RACE_NO] == race_from
        src = df.loc[mask_src, [Col.ID, src_col]]

        if src.empty:
            logger.warning(f"No source values to carry forward "
                           f"(race {race_from} → race {race_to})")
            return

        # Destination IDs
        dst_ids = df.loc[mask_dst, Col.ID]
        src_ids = src[Col.ID]

        # Align by ID
        common_ids = src_ids[src_ids.isin(dst_ids)]

        if common_ids.empty:
            logger.warning(f"No common competitors between race {race_from} "
                           f"and race {race_to}")
            return

        # Assign aligned values
        src_by_id = src.set_index(Col.ID)[src_col]
        mask_common = mask_dst & df[Col.ID].isin(common_ids)

        df.loc[mask_common, dst_col] = (df.loc[mask_common,
                                               Col.ID].map(src_by_id))

        # Domain-aware logging
        missing = set(src_ids) - set(dst_ids)
        extra = set(dst_ids) - set(src_ids)

        if missing:
            logger.warning(
                f"Competitors missing in race {race_to}: {sorted(missing)}")

        if extra:
            logger.info(f"New competitors in race {race_to}: {sorted(extra)}")
        return

    def carry_forward_by_id_OLD(
        self,
        df: pd.DataFrame,
        *,
        race_from: int,
        race_to: int,
        src_col: str,
        dst_col: str,
        initialise: object = np.nan,
    ) -> None:
        """Carry values forward from one race to the next by ID.

        Assumes df has a MultiIndex: (Col.RACE_NO, Col.ID).

        - Values are aligned by ID
        - Missing IDs are skipped
        - Extra IDs are left initialised
        - Never raises KeyError or length-mismatch errors

        :param df: 
        :param race_from: 
        :param race_to: 
        :param src_col: 
        :param dst_col: 
        :param initialise: 
        :returns: 

        """

        idx = pd.IndexSlice

        # --- Initialise destination race
        df.loc[idx[race_to, :], dst_col] = initialise

        # --- Source values
        src = df.loc[idx[race_from, :], src_col]

        if src.empty:
            logger.warning(f"No source values to carry forward "
                           f"(race {race_from} → race {race_to})")
            return

        # --- Destination IDs
        dst_ids = df.loc[idx[race_to, :]][Col.ID]
        src_ids = src[Col.ID]

        # --- Align by ID
        common_ids = src_ids.intersection(dst_ids)

        if common_ids.empty:
            logger.warning(f"No common competitors between race {race_from} "
                           f"and race {race_to}")
            return

        # --- Assign aligned values
        df.loc[idx[race_to, common_ids],
               dst_col] = src.loc[idx[race_from, common_ids]].values

        # --- Domain-aware logging
        missing = set(src_ids) - set(dst_ids)
        extra = set(dst_ids) - set(src_ids)

        if missing:
            logger.warning(
                f"Competitors missing in race {race_to}: {sorted(missing)}")

        if extra:
            logger.info(f"New competitors in race {race_to}: {sorted(extra)}")
        return
