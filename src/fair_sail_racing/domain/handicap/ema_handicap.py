import logging
import sys
from dataclasses import dataclass, field
from typing import ClassVar

import numpy as np
import pandas as pd
from fair_sail_racing.schema import (BlendFactorConfidenceKey, Col,
                                     HandicapBlendingBalance)
from scipy.stats import hmean

# from fair_sail_racing.schema.canonical import YARDSTICK_REFERENCE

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
        df_races = df_races.copy()
        # Safety: Ensure unique indexes:
        df_races.reset_index(drop=True, inplace=True)

        # logger.debug('df_races \t= \n%s', df_races.to_string(max_rows=30, float_format=lambda x: f"{x:.3f}")) # yapf: disable

        # Make Col.ID index to enable mapping by index:
        df_competitors = df_competitors.copy().set_index(Col.ID)

        # --------------------------------------------------------------
        # Map Col.HANDICAP_PRE_SERIES to all Col.IDs in Race 1, with NAs if no match:
        s_race_numbers = df_races[Col.RACE_NO]               # not unique list here!
        mask_race1 = (s_race_numbers == s_race_numbers.min())
        df_races[Col.HANDICAP_PRE_SERIES] = (
            df_races[Col.ID] #
            .map(df_competitors[Col.HANDICAP_PRE_SERIES]) # type: ignore 
        )
        df_races.loc[mask_race1, Col.HANDICAP_PRE_RACE] = (
            df_races.loc[mask_race1, Col.HANDICAP_PRE_SERIES])

        # --------------------------------------------------------------
        # Make sure the races are in numeric order
        race_numbers_unique = sorted(s_race_numbers.unique())
        # We have to analyse race by race due to Pre/Post Race Handicap dependence!
        # Note: Results are written back to df_races.
        for i, race_n in enumerate(sorted(race_numbers_unique)):

            # Slice: Select all boats in this race.
            mask_race = df_races[Col.RACE_NO] == race_n
            # Input Only: results are written back to df_races!
            df_race = df_races.loc[mask_race]

            # logger.debug('df_race \t= \n%s', df_race.to_string(max_rows=14, float_format=lambda x: f"{x:.3f}")) # yapf: disable

            mask_valid = df_race[Col.TIME_YARDSTICK_HANDICAP_POST_REDRESS].notna()
            mask_invalid = ~mask_valid
            # Pre-extract columns (series):
            # Has redress time correction:
            s_time_yardstick_elapsed_redress = df_race[Col.TIME_YARDSTICK_HANDICAP_POST_REDRESS]
            s_pre_race_handicap = df_race[Col.HANDICAP_PRE_RACE]

            # Corrected elapsed time:
            s_time_handicap = (s_time_yardstick_elapsed_redress * s_pre_race_handicap).where(mask_valid)

            # Harmonic mean
            # Note:dropna() not needed because valid covers it....
            s_time_handicap_valid = s_time_handicap[mask_valid].dropna()
            #logger.debug(f'corrected_valid \t= \n{corrected_valid}')
            time_harmonic_mean = (hmean(s_time_handicap_valid) if not s_time_handicap_valid.empty else np.nan)
            s_time_harmonic_mean = pd.Series(time_harmonic_mean, index=df_race.index)

            s_race_performance = (time_harmonic_mean / s_time_yardstick_elapsed_redress).where(mask_valid)
            s_handicap_performance = (time_harmonic_mean / s_time_handicap).where(mask_valid)

            # Blend
            s_nominal_blend_factor = df_race[Col.NOMINAL_BLEND_FACTOR]
            s_averaging = df_race[Col.AVERAGING]

            blend_adjustment = self._blend_adjustment_factor_vector(
                s_race_performance[mask_valid],
                s_pre_race_handicap[mask_valid],
                s_averaging[mask_valid]
            )

            s_blend_factor = pd.Series(np.nan, index=df_race.index) # initialise
            s_blend_factor.loc[mask_valid] = s_nominal_blend_factor[mask_valid] * blend_adjustment

            s_post_race_handicap = pd.Series(index=df_race.index, dtype=float)
            s_post_race_handicap.loc[mask_valid] = (
                s_pre_race_handicap[mask_valid] * (1 - s_blend_factor.loc[mask_valid]) +
                s_race_performance[mask_valid] * s_blend_factor.loc[mask_valid]
            )

            # Invalid so copy through:
            s_post_race_handicap.loc[mask_invalid] = s_pre_race_handicap[mask_invalid]

            # Post to Pre handicap/performance increase.
            s_perf_increase = (s_post_race_handicap - s_pre_race_handicap).where(mask_valid)

            # --------------------------------------------------------------
            # Assign back (single write per column)
            df_races.loc[mask_race, Col.TIME_PLACING_HANDICAP] = s_time_handicap.values
            df_races.loc[mask_race, Col.TIME_HANDICAP_HARMONIC_MEAN] = s_time_harmonic_mean.values
            df_races.loc[mask_race, Col.PERFORMANCE_RACE_SCRATCH] = s_race_performance.values
            df_races.loc[mask_race, Col.PERFORMANCE_RACE_HANDICAP] = s_handicap_performance.values
            df_races.loc[mask_race, Col.BLEND_FACTOR] = s_blend_factor.values
            df_races.loc[mask_race, Col.HANDICAP_POST_RACE] = s_post_race_handicap.values
            df_races.loc[mask_race, Col.PERFORMANCE_INCREASE] = s_perf_increase.values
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
        mask_final_race = df_races[Col.RACE_NO] == race_numbers_unique[-1]
        final_handicap = (
            df_races.loc[mask_final_race]
            .set_index(Col.ID)[Col.HANDICAP_POST_RACE]
        )

        df_races[Col.HANDICAP_POST_SERIES] = (
            df_races[Col.ID].map(final_handicap) # type: ignore 
        )

        # logger.debug('AFTER: df_races \t= \n%s', df_races.to_string(max_rows=60, float_format=lambda x: f"{x:.3f}")) # yapf: disable

        return df_races


    @staticmethod
    def validate_calculations(df_races: pd.DataFrame) -> None:

        """Cross-check handicap calculations using reverse calculations.
        Note:
        Doesn't check redress adjusted finish times.
        Doesn't check Blend Factor selection.
        Doesn't check yardstick corrections.
        
        :param df_races: Long-form with all handicap performances but not placings.
        :returns: N/A
        
        """
        # This form is more useful for diagnostics:
        df_races = df_races.sort_values([Col.ID, Col.RACE_NO]).copy()
        # logger.debug('df_races \t= \n%s', df_races.to_string(max_rows=14, float_format=lambda x: f"{x:.3f}")) # yapf: disable

        # --------------------------------------------------------------
        # Reference values for checking:
        # Time used for handicapping:
        s_time_yardstick_elapsed_redress_ref = df_races[Col.TIME_YARDSTICK_HANDICAP_POST_REDRESS]
        s_time_elapsed_raw_ref = df_races[Col.TIME_ELAPSED_RAW]
        s_time_placing_scratch_ref = df_races[Col.TIME_PLACING_SCRATCH]
        s_time_placing_handicap_ref = df_races[Col.TIME_PLACING_HANDICAP]
        s_race_performance_ref = df_races[Col.PERFORMANCE_RACE_SCRATCH]
        s_handicap_performance_ref = df_races[Col.PERFORMANCE_RACE_HANDICAP]
        s_blend_factor_ref = df_races[Col.BLEND_FACTOR]
        s_pre_race_handicap_ref = df_races[Col.HANDICAP_PRE_RACE]
        s_post_race_handicap_ref = df_races[Col.HANDICAP_POST_RACE]
        s_perf_increase_ref = df_races[Col.PERFORMANCE_INCREASE]
        s_time_handicap_harmonic_mean_ref = df_races[Col.TIME_HANDICAP_HARMONIC_MEAN]
        s_yardstick = df_races[Col.YARDSTICK]

        # --------------------------------------------------------------
        # Recover blend factor:
        s_diff_race_perf_pre_race_hcp = (s_race_performance_ref - s_pre_race_handicap_ref)
        mask_blend_recoverable = (
            # s_diff_race_perf_pre_race_hcp.notna() &
            s_diff_race_perf_pre_race_hcp.ne(0)
        )
        s_blend_factor_recovered = (
            (s_post_race_handicap_ref - s_pre_race_handicap_ref)
            .where(mask_blend_recoverable)
            / s_diff_race_perf_pre_race_hcp.where(mask_blend_recoverable)
        )

        # --------------------------------------------------------------
        # Recover scratch performance:
        mask_performance_recoverable = (
            # s_blend_factor_ref.notna() &
            s_blend_factor_ref.ne(0)
        )
        s_race_performance_recovered = (
            (s_post_race_handicap_ref
             - (s_pre_race_handicap_ref * (1 - s_blend_factor_ref))
             ).where(mask_performance_recoverable) / #
            s_blend_factor_ref.where(mask_performance_recoverable))

        # s_time_elapsed_raw_recovered = (
        #     (s_yardstick / YARDSTICK_REFERENCE) *
        #     (s_time_handicap_harmonic_mean_ref / s_race_performance_recovered))

        # Corrected time:
        s_time_handicap_recovered = s_time_handicap_harmonic_mean_ref / s_handicap_performance_ref

        s_pre_race_handicap_recovered = (
            s_time_handicap_recovered / s_time_yardstick_elapsed_redress_ref)


        s_time_harmonic_mean_recovered = (
            s_time_handicap_recovered.groupby(df_races[Col.RACE_NO])
            .transform(lambda s: s.count() / (1 / s).sum())
            .astype("Float64")
        )

        # --------------------------------------------------------------
        # Check pre to post race handicaps copied across correctly:
        s_post_race_prev = (
            df_races.groupby(Col.ID)[Col.HANDICAP_POST_RACE]
            .shift(1)
        )

        # ==============================================================
        # Write errors back to df_races:
        df_races[Col.TIME_HANDICAP_HARMONIC_MEAN_ERROR] = (
            (s_time_harmonic_mean_recovered - s_time_handicap_harmonic_mean_ref)
        .astype("Float64"))
        df_races[Col.HANDICAP_PRE_RACE_ERROR] = (
            (s_pre_race_handicap_recovered - s_pre_race_handicap_ref)
            .astype("Float64"))
        df_races[Col.BLEND_FACTOR_ERROR] = (
            (s_blend_factor_recovered - s_blend_factor_ref)
            .where(mask_blend_recoverable, pd.NA)
            .astype("Float64"))
        df_races[Col.PERFORMANCE_RACE_SCRATCH_ERROR] = (
            (s_race_performance_recovered - s_race_performance_ref)
            .where(mask_performance_recoverable, pd.NA)
            .astype("Float64"))
        df_races[Col.HANDICAP_PRE_RACE_ERROR] = (
            (df_races[Col.HANDICAP_PRE_RACE] - s_post_race_prev)
            .astype("Float64"))

        # logger.debug('df_races \t= \n%s', df_races.to_string(max_rows=50, float_format=lambda x: f"{x:.3f}")) # yapf: disable


        # ==============================================================
        # Report Large Errors:

        error_cols: list[Col] = [
            Col.BLEND_FACTOR_ERROR,
            Col.PERFORMANCE_RACE_SCRATCH_ERROR,
            Col.TIME_HANDICAP_HARMONIC_MEAN_ERROR,
            Col.HANDICAP_PRE_RACE_ERROR,
        ]

        # Absolute tolerances for each error column.
        tolerances: dict[Col, float] = {
            Col.BLEND_FACTOR_ERROR: 1e-6,
            Col.PERFORMANCE_RACE_SCRATCH_ERROR: 1e-6,
            Col.TIME_HANDICAP_HARMONIC_MEAN_ERROR: 1e-6,
            Col.HANDICAP_PRE_RACE_ERROR: 1e-9,
        }

        # Find rows with at least one error exceeding its tolerance.
        mask_large_error = pd.Series(False, index=df_races.index)

        for col in error_cols:
            mask_large_error |= df_races[col].abs().gt(tolerances[col]).fillna(False)

        df_large_errors = df_races.loc[
            mask_large_error,
            [Col.RACE_NO, Col.ID, *error_cols],
        ]

        if not df_large_errors.empty:
            logger.error(f"Found {len(df_large_errors)} rows with large calculation errors:")
            logger.error('df \t= \n%s', df_large_errors.to_string(max_rows=14, float_format=lambda x: f"{x:.4e}")) # yapf: disable
        # else:
        #     print("No large calculation errors found.")


        # ==============================================================
        debug_cols = [
            Col.RACE_NO,
            Col.ID,
            Col.HANDICAP_PRE_RACE,
            Col.PERFORMANCE_RACE_SCRATCH,
            Col.AVERAGING,
            Col.NOMINAL_BLEND_FACTOR,
            Col.BLEND_FACTOR,
            Col.HANDICAP_POST_RACE,
            *error_cols,
        ]
        with pd.ExcelWriter("zHandicapCalc-CrossCheck.xlsx", engine="openpyxl") as writer:
            df_races[debug_cols].to_excel(
                writer,
                sheet_name="Handicap Check",
                index=False,
            )
        return
