import logging
import sys
from dataclasses import dataclass, field
from typing import ClassVar

import numpy as np
import pandas as pd
from fair_sail_racing.schema import (BlendFactorConfidenceKey, Col,
                                     HandicapBlendingBalance)
from scipy.stats import hmean

from .base_handicap import HandicapModel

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
class ProgressiveEMAHandicap(HandicapModel):
    df_competitors: pd.DataFrame
    blend_factor_adjustment_choice: str  # e.g. "Recommended"
    blend_factor_adjustment: dict = field(
        init=False)  # Multiply blend factor by this factor before applying.

    BLEND_FACTOR_CONFIDENCES: ClassVar[dict] = {
        BlendFactorConfidenceKey.ZERO: {
            "pattern": [1.0, 0.5, 0.3333, 0.3],
            "help":
            "Can't count first race.  Depending on series length, try not to count race two either.  Ideally shouldn't count third too.",
        },
        BlendFactorConfidenceKey.LOW: {
            "pattern": [0.5, 0.3333, 0.3],
            "help":
            "Can't count first completed race; shouldn't count second either; handicaps are valid from 3rd completed race onward.",
        },
        BlendFactorConfidenceKey.MEDIUM: {
            "pattern": [0.3333, 0.3],
            "help":
            "Can't count first completed race; handicaps are valid from 2nd completed race onward.",
        },
        BlendFactorConfidenceKey.HIGH: {
            "pattern": [0.3],
            "help":
            "No Handicap Establishment Races; handicaps are valid from 1st completed race onward.",
        },
    }                     # yapf: disable
    # --------------------------------------------------------------

    # We apply once HERs are complete.
    BLEND_FACTOR_ADJUSTMENTS: ClassVar[dict] = { #
        HandicapBlendingBalance.RECOMMENDED: {"Increasing": 1.0, "Declining": 0.5}, # RYA 2025 values
        HandicapBlendingBalance.INDENTICAL:  {"Increasing": 1.0, "Declining": 1.0}, # ECHO values
    } # yapf: disable
    # --------------------------------------------------------------

    def __post_init__(self):
        try:
            self.blend_factor_adjustment = (self.BLEND_FACTOR_ADJUSTMENTS[
                self.blend_factor_adjustment_choice])
        except KeyError as exc:
            logger.error(f"Unknown blend factor adjustment choice: "
                         f"{self.blend_factor_adjustment_choice!r}")
            raise ValueError(
                f"Unknown blend factor adjustment choice: "
                f"{self.blend_factor_adjustment_choice!r}") from exc

    def _blend_adjustment_factor_vector(
            self,
            new_performance: np.ndarray,
            old_performance: np.ndarray,
            averaging_races: np.ndarray | bool = False) -> np.ndarray:
        """
        We alter the nominal blend factor by this adjustment factor
        except during Handicap Establishment Races.
        The adjustment will differ by this factor if performance has decreased
        vs increasing performance.
        
        If it's a Handicap Establishment Race we enforce this value = 1.0
        Vectorised version of blend_adjustment_factor.

        :param new_performance: array of latest race performances
        :param old_performance: array of previous race performances
        :param averaging_races: array of booleans or single bool indicating averaging in progress and
        therefore don't apply blend factor adjustments.
        :returns: array of blend adjustment factors
        """
        # Ensure inputs are arrays
        new_perf = np.asarray(new_performance)
        old_perf = np.asarray(old_performance)

        # Set default if is_handicap_establishment_race is a scalar:
        if isinstance(averaging_races, bool):
            # Make an is_her array matching new_perf shape:
            is_averaging_races = np.full_like(new_perf,
                                              averaging_races,
                                              dtype=bool)
        else:
            is_averaging_races = np.asarray(averaging_races, dtype=bool)

        # Start blend adjustment factor with the default: increasing factor
        baf = np.full_like(new_perf,
                           self.blend_factor_adjustment["Increasing"],
                           dtype=float)

        # Apply decreasing factor where new < old
        mask_decreasing = new_perf < old_perf
        baf[mask_decreasing] = self.blend_factor_adjustment["Declining"]

        # If it is a handicap establishment race we don't alter the nominal
        # Blend Factor by multiplying by baf < 1.0.
        baf[is_averaging_races] = 1.0  # Overwrite values above.

        # logger.debug(f'baf \t= \n{baf}')
        return baf

    def assign_blend_factors(self, df_races: pd.DataFrame,
                             n_her_required: int) -> pd.DataFrame:
        """
        Assign blend factors and HER flags to all boats in a MultiIndex df_races.
        Assumes Col.ID is in the index and Col.RACE_NO is a column.
        Usage:
        df_races.update(df_races.groupby(Col.ID, group_keys=False).apply(assign_boat_factors))
        """

        # with pd.option_context("display.max_rows", None, "display.max_columns",
        #                        None, "display.width", 0, "display.max_colwidth", None,
        #                        "display.precision", 3, "display.expand_frame_repr", False): # yapf: disable
        #     logger.debug(f'self.competitors \t= \n{self.competitors}')

        # ++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++
        # Embedded helper method:
        def _assign_boat_factors(df_boat):
            """Given a list of a boats race results work out blend factors to apply and
            which races are Handicap Establishment Races (HERs)
            Note: Any new columns must exist in calling DataFrame
            :param df_boat: all races for one boat
            :returns: df_boat with added HER and Blend Factor columns
            """
            # df_boat is all races for one boat
            # with pd.option_context("display.max_rows", None, "display.max_columns", None, "display.width", 0, "display.max_colwidth", None, "display.precision", 3, "display.expand_frame_repr", False): # yapf: disable
            #     logger.debug(f'df_boat \t= \n{df_boat}') # yapf: disable
            #     logger.debug(f'self.competitor_data.df \t= \n{self.competitor_data.df}') # yapf: disable

            # --------------------------------------------------------------
            df_competitors = self.df_competitors.set_index(Col.ID) # for lookup.
            boat_id = df_boat.name  # this is the ID when using groupby(Col.ID)

            sail_no = df_competitors.loc[boat_id, Col.SAIL_NO]
            confidence = df_competitors.loc[
                boat_id, Col.HANDICAP_CONFIDENCE_PRE_SERIES]
            # --------------------------------------------------------------

            # Collapse Series → scalar
            if isinstance(confidence, pd.Series):
                confidence = confidence.iloc[0]

            # logger.debug(f'confidence\t= {confidence!r}')

            # Normalise to string safely
            if confidence is None or pd.isna(confidence):
                confidence = ""
            else:
                confidence = str(confidence).strip().lower()

            if confidence == "" or confidence == "unknown":
                if isinstance(sail_no, pd.Series):
                    sail_no = sail_no.iloc[0]
                logger.error(
                    f'\n⚠️ Missing or unknown confidence for Sail No "{sail_no}".'
                )
                confidence = BlendFactorConfidenceKey.ZERO

            # Defensive lookup
            try:
                blend_factors = self.BLEND_FACTOR_CONFIDENCES[confidence][
                    "pattern"]
            except KeyError as exc:
                raise KeyError(
                    f"Invalid confidence level {confidence!r} "
                    f"for \"{Col.SAIL_NO}\" \"{sail_no}\", boat_id=\"{boat_id}\""
                ) from exc

            # Compute indices, capped at last list index:
            blend_factor_indices = np.clip(df_boat[Col.VALID_COUNT] - 1, 0,
                                           len(blend_factors) - 1)
            # Assign values from list:
            # Note: until Col.VALID_COUNT ==1, index = 0...
            df_boat[Col.NOMINAL_BLEND_FACTOR] = np.array(
                blend_factors)[blend_factor_indices]
            # True when applying a PROGRESSIVE_BLEND_FACTOR to create an average handicap.
            df_boat[Col.AVERAGING] = (
                (df_boat[Col.VALID_COUNT] > 0) &
                (df_boat[Col.VALID_COUNT] < len(blend_factors)))

            # logger.debug('df_boat \t= \n%s', df_boat.to_string(max_rows=14, float_format=lambda x: f"{x:.3f}")) # yapf: disable
            return df_boat
        # ++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++

        # Creates Col.VALID_COUNT and Col.NOMINAL_HER:
        df_races = self._calculate_her(df_races, n_her_required=n_her_required)
        # Apply per boat (groupby the ID index level)
        # Sort in place
        df_races.sort_values(Col.RACE_NO, inplace=True)
        # Add these columns for updating by assign_boat_factors()
        df_races[Col.NOMINAL_BLEND_FACTOR] = np.nan
        df_races[Col.BLEND_FACTOR] = np.nan  # initialise actual one used.
        df_races[Col.AVERAGING] = False
        logger.warning('FIXME: INDEX REMOVAL')
        # df_races.update(
        #     df_races.groupby(level=Col.ID,
        #                      group_keys=False).apply(_assign_boat_factors))
        df_races.reset_index(drop=True, inplace=True)
        df_factors = (
            df_races.groupby(
                Col.ID,
                group_keys=False,
            )
            .apply(
                _assign_boat_factors,
                include_groups=False,
            )
        )
        # logger.debug(f'df_races.groupby(Col.ID, group_keys=False,) \t= \n{df_races.groupby(Col.ID, group_keys=False,)}') # yapf: disable
        # logger.debug('df_factors \t= \n%s', df_factors.to_string(max_rows=14, float_format=lambda x: f"{x:.3f}")) # yapf: disable

        df_races.update(
            df_races.groupby(Col.ID,
                             group_keys=False).apply(_assign_boat_factors, include_groups=False))

        # logger.debug('df_races \t= \n%s', df_races.to_string(max_rows=14, float_format=lambda x: f"{x:.3f}")) # yapf: disable
        return df_races

    def calc_handicap_data(self, df_competitors: pd.DataFrame,
                           df_races: pd.DataFrame) -> pd.DataFrame:
        """Calcs each boat's handicap results and new handicaps.
        Also assigns PRE and POST series handicaps to each competitor.
        The index Col.RACE_NO index must be an integer 1..NoOfRaces.

        :param df_competitors: Index level (Col.ID) x (Pandas Default).
        :param df_races: Index level (Col.RACE_NO, Col.ID) x (Pandas Default).
        :returns: Modified df_races
        """
        # --------------------------------------------------------------
        #logger.debug('df_races.columns \t= \n%s', df_races.to_string(max_rows=30, float_format=lambda x: f"{x:.3f}")) # yapf: disable
        logger.debug(f'df_races.columns \t= \n{df_races.columns}') # yapf: disable

        df_races = df_races.copy()
        # Safety: Ensure unique indexes:
        df_races.reset_index(drop=True, inplace=True)
        logger.debug('BEFORE: df_races. \t= \n%s', df_races.to_string(max_rows=60, float_format=lambda x: f"{x:.3f}")) # yapf: disable

        # Make Col.ID index to enable mapping by index:
        df_competitors = df_competitors.copy().set_index(Col.ID)

        # --------------------------------------------------------------
        # Map Col.HANDICAP_PRE_SERIES to all Col.IDs in Race 1, with NAs if no match:
        race_numbers = df_races[Col.RACE_NO]               # not unique list here!
        mask_race1 = (race_numbers == race_numbers.min())
        logger.warning('FIXME: INDEX REMOVAL')
        df_races[Col.HANDICAP_PRE_SERIES] = (
            #df_races.index.get_level_values(Col.ID)
            df_races[Col.ID] #
            .map(df_competitors[Col.HANDICAP_PRE_SERIES]) # type: ignore 
        )
        df_races.loc[mask_race1, Col.HANDICAP_PRE_RACE] = (
            df_races.loc[mask_race1, Col.HANDICAP_PRE_SERIES])

        # --------------------------------------------------------------
        # Make sure the races are in numeric order
        race_numbers_unique = sorted(race_numbers.unique())
        # We have to analyse race by race due to Pre/Post Race Handicap dependence!
        # Note: Results are written back to df_races.
        for i, race_n in enumerate(sorted(race_numbers_unique)):

            # Slice: Select all boats in this race.
            mask_race = df_races[Col.RACE_NO] == race_n
            # Input Only: results are written back to df_races!
            df_race = df_races.loc[mask_race]

            logger.debug('df_race \t= \n%s', df_race.to_string(max_rows=14, float_format=lambda x: f"{x:.3f}")) # yapf: disable

            mask_valid = df_race[Col.TIME_YARDSTICK_HANDICAP_POST_REDRESS].notna()
            mask_invalid = ~mask_valid
            # Pre-extract columns:
            # Has redress time correction:
            time_yardstick_elapsed_redress = df_race[Col.TIME_YARDSTICK_HANDICAP_POST_REDRESS]
            pre_race_handicap = df_race[Col.HANDICAP_PRE_RACE]
            logger.debug('df_race \t= \n%s', df_race.to_string(max_rows=14, float_format=lambda x: f"{x:.3f}")) # yapf: disable

            logger.debug(f'yardstick_elapsed_redress \t= {time_yardstick_elapsed_redress}') # yapf: disable
            # Corrected elapsed time:
            time_handicap = (time_yardstick_elapsed_redress * pre_race_handicap).where(mask_valid)

            # Harmonic mean
            # Note:dropna() not needed because valid covers it....
            time_handicap_valid = time_handicap[mask_valid].dropna()
            #logger.debug(f'corrected_valid \t= \n{corrected_valid}')
            time_harmonic_mean = (hmean(time_handicap_valid) if not time_handicap_valid.empty else np.nan)
            time_harmonic_mean_series = pd.Series(time_harmonic_mean, index=df_race.index)

            race_performance = (time_harmonic_mean / time_yardstick_elapsed_redress).where(mask_valid)
            handicap_performance = (time_harmonic_mean / time_handicap).where(mask_valid)

            # Blend
            nominal_blend_factor = df_race[Col.NOMINAL_BLEND_FACTOR]
            averaging = df_race[Col.AVERAGING]

            blend_adjustment = self._blend_adjustment_factor_vector(
                race_performance[mask_valid],
                pre_race_handicap[mask_valid],
                averaging[mask_valid]
            )

            blend_factor = pd.Series(np.nan, index=df_race.index) # initialise
            blend_factor.loc[mask_valid] = nominal_blend_factor[mask_valid] * blend_adjustment

            post_race_handicap = pd.Series(index=df_race.index, dtype=float)
            post_race_handicap.loc[mask_valid] = (
                pre_race_handicap[mask_valid] * (1 - blend_factor.loc[mask_valid]) +
                race_performance[mask_valid] * blend_factor.loc[mask_valid]
            )

            # Invalid so copy through:
            post_race_handicap.loc[mask_invalid] = pre_race_handicap[mask_invalid]

            # Performance increase
            perf_increase = (post_race_handicap - pre_race_handicap).where(mask_valid)

            # --------------------------------------------------------------
            # Assign back (single write per column)
            df_races.loc[mask_race, Col.TIME_PLACING_HANDICAP] = time_handicap.values
            df_races.loc[mask_race, Col.TIME_HANDICAP_HARMONIC_MEAN] = time_harmonic_mean_series.values
            df_races.loc[mask_race, Col.PERFORMANCE_RACE_SCRATCH] = race_performance.values
            df_races.loc[mask_race, Col.PERFORMANCE_RACE_HANDICAP] = handicap_performance.values
            df_races.loc[mask_race, Col.BLEND_FACTOR] = blend_factor.values
            df_races.loc[mask_race, Col.HANDICAP_POST_RACE] = post_race_handicap.values
            df_races.loc[mask_race, Col.PERFORMANCE_INCREASE] = perf_increase.values
            # --------------------------------------------------------------
            # Carry forward (sequential dependency)
            if i < len(race_numbers_unique) - 1:
                race_next = race_numbers_unique[i + 1]
                self.carry_forward_by_id(df_races,
                                         race_from=race_n,
                                         race_to=race_next,
                                         src_col=Col.HANDICAP_POST_RACE,
                                         dst_col=Col.HANDICAP_PRE_RACE)

        # --------------------------------------------------------------
        # Get each sailor's final handicap
        logger.warning('FIXME: INDEX REMOVAL')
        # final_handicap = (
        #     post_race_handicap
        #     #.groupby(level=Col.ID) # type: ignore
        #     .groupby(Col.ID) # type: ignore
        #     .last()
        # )
        mask_final_race = df_races[Col.RACE_NO] == race_numbers_unique[-1]
        final_handicap = (
            df_races.loc[mask_final_race]
            .set_index(Col.ID)[Col.HANDICAP_POST_RACE]
        )


        logger.warning('FIXME: INDEX REMOVAL')
        df_races[Col.HANDICAP_POST_SERIES] = (
            #df_races.index.get_level_values(Col.ID).map(final_handicap)
            df_races[Col.ID].map(final_handicap) # type: ignore 
        )

        logger.debug('AFTER: df_races \t= \n%s', df_races.to_string(max_rows=60, float_format=lambda x: f"{x:.3f}")) # yapf: disable

        return df_races
