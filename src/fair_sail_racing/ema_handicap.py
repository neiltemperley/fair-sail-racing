import logging
import sys
from dataclasses import dataclass, field
from typing import ClassVar

import numpy as np
import pandas as pd
from scipy.stats import cumfreq, hmean

from .columns.canonical import Col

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
class HandicapModel:

    def assign_blend_factors(self, df_races: pd.DataFrame,
                             n_her_required: int) -> pd.DataFrame:
        raise NotImplementedError(
            f'Subclasses must implement "assign_blend_factors()"')

    def calc_handicap_data(self, df_competitors: pd.DataFrame,
                           df_races: pd.DataFrame):
        raise NotImplementedError(
            f'Subclasses must implement "calc_handicap_data()"')

    def calc_performance_data(self, df_competitors: pd.DataFrame,
                              df_races: pd.DataFrame):

        df_races = df_races.copy()
        df_races = df_races.sort_index(level=Col.RACE_NO)

        # --------------------------------------------------------------
        # Fleet-relative log performance
        df_races[Col.LOG_RACE_PERFORMANCE] = np.log(
            df_races[Col.RACE_PERFORMANCE])
        # mask_valid_performance = ~df_races[Col.NOMINAL_HER]
        # df_P = df_races.loc[mask_valid_performance, Col.LOG_RACE_PERFORMANCE]

        # --------------------------------------------------------------
        df = df_races.copy()

        # Only consider races with valid performance
        valid_mask = df[Col.LOG_RACE_PERFORMANCE].notna()
        df_valid = df[valid_mask].copy()

        # Extract x (race number) and y (performance)
        xs = df_valid.index.get_level_values(Col.RACE_NO)
        ys = df_valid[Col.LOG_RACE_PERFORMANCE]

        df_valid["_x"] = xs
        df_valid["_y"] = ys

        # Count races per boat
        n_races = df_valid.groupby(level=Col.ID)["_y"].transform("count")

        # Only fit if at least 2 races
        enough_races = n_races >= 2

        # Compute means
        mx = df_valid.groupby(level=Col.ID)["_x"].transform("mean")
        my = df_valid.groupby(level=Col.ID)["_y"].transform("mean")

        dx = df_valid["_x"] - mx
        dy = df_valid["_y"] - my

        # Compute slope and intercept (vectorized)
        slope = (dx * dy).groupby(level=Col.ID).transform("sum") / (
            dx * dx).groupby(level=Col.ID).transform("sum")
        intercept = my - slope * mx

        # Mask boats with too few races
        slope = slope.where(enough_races, other=float("nan"))
        intercept = intercept.where(enough_races, other=float("nan"))

        # Assign to original df_races
        df_races[Col.CAPABILITY] = intercept.reindex(df_races.index)
        df_races[Col.IMPROVEMENT_PER_RACE] = slope.reindex(df_races.index)

        # Reindex slope and intercept to match original df_races
        slope_full = slope.reindex(df_races.index)
        intercept_full = intercept.reindex(df_races.index)

        # Compute fitted y
        y_fit = intercept_full + slope_full * df_races.index.get_level_values(
            Col.RACE_NO)

        # Compute residuals (NaN if performance missing or not enough races)
        df_races[Col.RESIDUAL] = df_races[Col.LOG_RACE_PERFORMANCE] - y_fit

        # --------------------------------------------------------------
        # Boat residual variance

        boat_residual_var = (df_races.groupby(level=Col.ID)[Col.RESIDUAL].var(
            ddof=1))

        # Assume luck variance is common to all.
        # So the best estimate is the lowest variance.
        # Fleet luck floor.
        # luck_var = boat_residual_var.min()

        # # Tactical risk taking
        # risk = np.sqrt(np.clip(boat_residual_var - luck_var, 0, None))

        # # Attach to race dataframe
        # df_races[Col.RISK] = df_races.index.get_level_values(Col.ID).map(risk)

        # --------------------------------------------------------------
        # Race randomness (scatter of boats)

        race_variance = (df_races.groupby(level=Col.RACE_NO)[Col.RESIDUAL].var(
            ddof=1))

        race_randomness = np.sqrt(race_variance)

        df_races[Col.RACE_RANDOMNESS] = (df_races.index.get_level_values(
            Col.RACE_NO).map(race_randomness))

        # --------------------------------------------------------------
        # Skill vs luck fraction (explanatory power)

        # total_var = df_P.var()
        # residual_mean_var = boat_residual_var.mean()

        # skill_fraction = 1 - residual_mean_var / total_var

        # ==============================================================
        # Build residual matrix (boats × races)
        E = df_races[Col.RESIDUAL].unstack(Col.RACE_NO)

        # Count valid residuals per boat
        boat_counts = df_races.groupby(level=Col.ID)[Col.RESIDUAL].count()

        # Minimum number of races to compute risk
        MIN_RACES_FOR_RISK = 2
        valid_boats_mask = boat_counts >= MIN_RACES_FOR_RISK

        # Fill missing residuals with 0 temporarily for SVD
        E_filled = E.fillna(0)
        # Center by race
        E_centered = E_filled - E_filled.mean(axis=0)
        # SVD
        U, S, Vt = np.linalg.svd(E_centered.values, full_matrices=False)

        race_difficulty = pd.Series(Vt[0],
                                    index=E.columns,
                                    name="race_difficulty")
        boat_risk = pd.Series(U[:, 0] * S[0],
                              index=E.index,
                              name="risk_loading")

        # Fix sign
        if race_difficulty.mean() < 0:
            race_difficulty *= -1
            boat_risk *= -1

        # Assign NaN to boats with too few races
        boat_risk.loc[~valid_boats_mask] = np.nan
        # Map race difficulty to df_races by race number
        df_races[Col.RACE_DIFFICULTY] = df_races.index.get_level_values(
            Col.RACE_NO).map(race_difficulty)
        # Map boat risk to df_races by boat ID
        df_races[Col.RISK] = df_races.index.get_level_values(
            Col.ID).map(boat_risk)

        # ==============================================================
        df_races[Col.RACE_DIFFICULTY +
                 " PCT"] = (np.exp(df_races[Col.RACE_DIFFICULTY]) - 1) * 100
        df_races[Col.RISK + " PCT"] = (np.exp(df_races[Col.RISK]) - 1) * 100

        # --------------------------------------------------------------
        # Boat summary table
        df_results = pd.DataFrame({
            Col.CAPABILITY:
            df_races.groupby(level=Col.ID)[Col.CAPABILITY].first(),
            Col.IMPROVEMENT_PER_RACE:
            df_races.groupby(level=Col.ID)[Col.IMPROVEMENT_PER_RACE].first(),
            Col.VARIANCE:
            boat_residual_var,
            Col.RISK:
            df_races.groupby(level=Col.ID)[Col.RISK].first(),
        })

        with pd.option_context("display.max_rows", 10, "display.max_columns", None, "display.width", 0, "display.max_colwidth", None, "display.precision", 3, "display.expand_frame_repr", False): # yapf: disable
            logger.debug(f'df_results \t= \n{df_results}')
        # --------------------------------------------------------------
        # logger.debug(f"Fleet luck std      = {np.sqrt(luck_var):.4f}")
        # logger.debug(f"Skill fraction      = {skill_fraction:.3f}")
        logger.debug(f"Mean race randomness= {race_randomness.mean():.4f}")

        return df_races, df_results

    # def calc_performance_data(self, df_competitors: pd.DataFrame,
    #                           df_races: pd.DataFrame):
    #     raise NotImplementedError(
    #         f'Subclasses must implement "calc_performance_data()"')

    def calculate_her(self, df_races: pd.DataFrame,
                      n_her_required: int) -> pd.DataFrame:
        """
        Calculate which races will be Handicap Establishment Races.
        For each boat, these are the first n_her_required races that have valid finishes.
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
        # with pd.option_context("display.max_rows", 10, "display.max_columns", None, "display.width", 0, "display.max_colwidth", None, "display.precision", 3, "display.expand_frame_repr", False): # yapf: disable
        #     logger.debug(f'df_work \t= \n{df_work}')
        # logger.debug(f'df_work[Col.VALID).dtype    \t= \n{df_work[Col.VALID].dtype}')
        # logger.debug(f'df_work[Col.VALID].head(10) \t= \n{df_work[Col.VALID].head(10)}')
        # Numpy sum won't work on pandas dtype:
        df_work[Col.VALID] = df_work[Col.VALID].astype(bool)
        df_work[Col.VALID_COUNT] = df_work.groupby(level=Col.ID)[Col.VALID].cumsum() # yapf: disable
        df_work[Col.NOMINAL_HER] = (df_work[Col.VALID] & (df_work[Col.VALID_COUNT] <= n_her_required))

        her_counts: pd.Series = pd.Series(df_work.groupby(level=Col.ID)[Col.NOMINAL_HER].sum())
        assert her_counts.le(
            n_her_required).all(), "A boat has more HERs scored than allowed"

        # df_placings = pd.DataFrame(index=df_work.index)
        # df_placings[canonical(Col.NOMINAL_HER)] = df_work[canonical(Col.NOMINAL_HER)]

        # self.df_placings = self.df_placings.assign(xHER=df_work[canonical(Col.NOMINAL_HER)]) # write back
        # with pd.option_context("display.max_rows", 10, "display.max_columns", None, "display.width", 0, "display.max_colwidth", None, "display.precision", 3, "display.expand_frame_repr", False): # yapf: disable
        #     logger.debug(f'df_work \t= \n{df_work}')
        #     logger.debug(f'df_placings \t= \n{df_placings}')
        return df_work

    def race_statistics(self, df_races, race_n, ids_valid, read_name: str,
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

    def performance_mean_abs_deviation(self, df_race: pd.DataFrame):
        """Mean Absolute Deviation.
        Shows how well handicapping is working.
        Absolute Deviation is less liable to be affected by outliers than a variance-style residual.
        

        :param df_race: 
        :returns: 

        """
        # Expected vs Predicted
        deviations = df_race[Col.RACE_PERFORMANCE] - df_race[Col.PRE_RACE_HANDICAP]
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
        dst_ids = df.loc[idx[race_to, :]].index.get_level_values(Col.ID)
        src_ids = src.index.get_level_values(Col.ID)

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


@dataclass
class ProgressiveEMAHandicap(HandicapModel):
    competitors: pd.DataFrame
    blend_factor_adjustment_choice: str  # e.g. "Recommended"
    blend_factor_adjustment: dict = field(init=False) # Multiply blend factor by this factor before applying.

    BLEND_FACTOR_CONFIDENCES: ClassVar[dict] = {
        "zero": {
            "pattern": [1.0, 0.5, 0.3333, 0.3],
            "help":
            "Can't count first race.  Depending on series length, try not to count race two either.  Ideally shouldn't count third too.",
        },
        "low": {
            "pattern": [0.5, 0.3333, 0.3],
            "help":
            "Can't count first completed race; shouldn't count second either; handicaps are valid from 3rd completed race onward.",
        },
        "medium": {
            "pattern": [0.3333, 0.3],
            "help":
            "Can't count first completed race; handicaps are valid from 2nd completed race onward.",
        },
        "high": {
            "pattern": [0.3],
            "help":
            "No Handicap Establishment Races; handicaps are valid from 1st completed race onward.",
        },
    }                     # yapf: disable
    # --------------------------------------------------------------

    # We apply once HERs are complete.
    BLEND_FACTOR_ADJUSTMENTS: ClassVar[dict] = { #
        "Recommended": {"Increasing": 1.0, "Declining": 0.5}, # RYA 2025 values
        "Identical":  {"Increasing": 1.0, "Declining": 1.0}, # ECHO values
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

    def blend_adjustment_factor_vector(
        self,
        new_performance: np.ndarray,
        old_performance: np.ndarray,
        averaging_races: np.ndarray | bool = False
    ) -> np.ndarray:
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
        df_races.update(df_races.groupby(level=Col.ID, group_keys=False).apply(assign_boat_factors))
        """

        # with pd.option_context("display.max_rows", None, "display.max_columns",
        #                        None, "display.width", 0, "display.max_colwidth", None,
        #                        "display.precision", 3, "display.expand_frame_repr", False): # yapf: disable
        #     logger.debug(f'self.competitors \t= \n{self.competitors}')

        # ==============================================================
        # Embedded helper method:
        def assign_boat_factors(df_boat):
            """Given a list of a boats race results work out blend factors to apply and
            which races are Handicap Establishment Races (HERs)
            Note: Any new columns must exist in calling DataFrame
            :param df_boat: all races for one boat
            :returns: df_boat with added HER and Blend Factor columns
            """
            # df_boat is all races for one boat
            boat_id = df_boat.name  # this is the ID when using groupby(level=Col.ID)
            sail_no = self.competitors.loc[boat_id, Col.SAIL_NO]
            confidence = self.competitors.loc[boat_id, Col.PRE_SERIES_HANDICAP_CONFIDENCE]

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
                confidence = "zero"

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
            blend_factor_indices = np.clip(df_boat[Col.VALID_COUNT] - 1, 0, len(blend_factors) - 1)
            # Assign values from list:
            # NOte: until Col.VALID_COUNT ==1, index = 0...
            df_boat[Col.NOMINAL_BLEND_FACTOR] = np.array(blend_factors)[blend_factor_indices]
            # True when applying a PROGRESSIVE_BLEND_FACTOR to create an average handicap.
            df_boat[Col.AVERAGING] = ((df_boat[Col.VALID_COUNT] > 0) &
                                      (df_boat[Col.VALID_COUNT] < len(blend_factors)))
            # with pd.option_context("display.max_rows", 10, "display.max_columns", None, "display.width", 0, "display.max_colwidth", None, "display.precision", 3, "display.expand_frame_repr", False): # yapf: disable
            #     logger.debug(f'df_boat \t= \n{df_boat}')
            return df_boat

        # ==============================================================
        # Creates Col.VALID_COUNT and Col.NOMINAL_HER:
        df_races = self.calculate_her(df_races, n_her_required=n_her_required)
        # Apply per boat (groupby the ID index level)
        # Sort in place
        df_races.sort_values(Col.RACE_NO, inplace=True)
        # Add these columns for updating by assign_boat_factors()
        df_races[Col.NOMINAL_BLEND_FACTOR] = np.nan
        df_races[Col.BLEND_FACTOR] = np.nan  # actual one used
        df_races[Col.AVERAGING] = False
        df_races.update(
            df_races.groupby(level=Col.ID,
                             group_keys=False).apply(assign_boat_factors))
        # --------------------------------------------------------------
        # with pd.option_context("display.max_rows", None, "display.max_columns", None, "display.width", 0, "display.max_colwidth", None, "display.precision", 3, "display.expand_frame_repr", False): # yapf: disable
        #     logger.debug(f'df_races for export \t= \n{df_races}')
        return df_races

    def calc_handicap_data(self, df_competitors: pd.DataFrame,
                           df_races: pd.DataFrame):
        """Calcs each boat's handicap results and new handicaps.
        The Col.RACE_NO index must be an integer 1..NoOfRaces.

        :param df_competitors: 
        :param df_races: flat dataframe of all races.

        """
        # --------------------------------------------------------------
        race_no = 1
        # Get all IDs from race 1
        # logger.debug(f'df_races \t= \n{df_races.loc[race_no].index}')
        # import pdb
        # pdb.set_trace()  #### FIXME PDB ####
        ids_race1 = df_races.loc[race_no].index
        # Reindex will put NaNs if indexes are missing.
        df_races.loc[(race_no, ids_race1), Col.PRE_RACE_HANDICAP] = (
            df_competitors.reindex(ids_race1)[Col.PRE_SERIES_HANDICAP].values)
        # Make sure the races are in numeric order
        race_numbers = sorted(
            df_races.index.get_level_values(Col.RACE_NO).unique())
        # --------------------------------------------------------------
        # with pd.option_context("display.max_rows", None, "display.max_columns", None, "display.width", 0, "display.max_colwidth", None, "display.precision", 3, "display.expand_frame_repr", False):
        #     logger.debug(f'df_races \t= \n{df_races}')
        # --------------------------------------------------------------

        # Assume df_races has a MultiIndex: (race_no, boat_id)
        # And Col.VALID, Col.ELAPSED, Col.PRE_RACE_HANDICAP, Col.CORRECTED_ELAPSED are column names

        # --------------------------------------------------------------
        # We have to analyse race by race due to Pre/Post Race Handicap dependence!
        for i, race_n in enumerate(race_numbers):

            # --- Slice once ---
            df_race = df_races.loc[race_n]
            valid = df_race[Col.VALID]
            invalid = ~valid
            # --- Pre-extract columns ---
            elapsed = df_race[Col.ELAPSED]
            pre_race_handicap = df_race[Col.PRE_RACE_HANDICAP]

            # -----------------------------
            # Corrected elapsed
            corrected_elapsed = (elapsed * pre_race_handicap).where(valid)
            #logger.debug(f'race_n = {race_n}. corrected_elapsed\t= \n{corrected_elapsed}')

            # Harmonic mean
            # Note:dropna() not needed because valid covers it....
            corrected_valid = corrected_elapsed[valid].dropna()
            #logger.debug(f'corrected_valid \t= \n{corrected_valid}')
            harmonic_mean = hmean(corrected_valid) if not corrected_valid.empty else np.nan
            harmonic_mean_series = pd.Series(harmonic_mean, index=df_race.index)

            # Performance
            race_performance = (harmonic_mean / elapsed).where(valid)
            handicap_performance = (harmonic_mean / corrected_elapsed).where(valid)

            # -----------------------------
            # Blend
            nominal_blend_factor = df_race[Col.NOMINAL_BLEND_FACTOR]
            averaging = df_race[Col.AVERAGING]

            blend_adjustment = self.blend_adjustment_factor_vector(
                race_performance[valid],
                pre_race_handicap[valid],
                averaging[valid]
            )

            blend_factor = pd.Series(np.nan, index=df_race.index)
            blend_factor.loc[valid] = nominal_blend_factor[valid] * blend_adjustment

            #logger.debug(f'blend_factor \t= \n{blend_factor}')
            # -----------------------------
            # Post handicap
            post_race_handicap = pd.Series(index=df_race.index, dtype=float)

            post_race_handicap.loc[valid] = (
                pre_race_handicap[valid] * (1 - blend_factor.loc[valid]) +
                race_performance[valid] * blend_factor.loc[valid]
            )

            # invalid → copy through
            post_race_handicap.loc[invalid] = pre_race_handicap[invalid]

            # -----------------------------
            # Performance increase
            perf_increase = (post_race_handicap - pre_race_handicap).where(valid)

            # -----------------------------
            # Assign back (single write per column)
            df_races.loc[race_n, Col.CORRECTED_ELAPSED] = corrected_elapsed.values
            df_races.loc[race_n, Col.CORRECTED_ELAPSED_HARMONIC_MEAN] = harmonic_mean_series.values
            df_races.loc[race_n, Col.RACE_PERFORMANCE] = race_performance.values
            df_races.loc[race_n, Col.HANDICAP_RACE_PERFORMANCE] = handicap_performance.values
            df_races.loc[race_n, Col.BLEND_FACTOR] = blend_factor.values
            df_races.loc[race_n, Col.POST_RACE_HANDICAP] = post_race_handicap.values
            df_races.loc[race_n, Col.PERFORMANCE_INCREASE] = perf_increase.values

            #logger.debug(f'corrected_elapsed \t= \n{corrected_elapsed}')
            #logger.debug(f'harmonic_mean \t= \n{harmonic_mean}')
            # with pd.option_context("display.max_rows", 10, "display.max_columns", None, "display.width", 0, "display.max_colwidth", None, "display.precision", 3, "display.expand_frame_repr", False): # yapf: disable
            #     logger.debug(f'race n = {race_n}. \n df_races \t= \n{df_races}')
            # logger.warning('FIXME: Remove PDB!')
            # import pdb; pdb.set_trace()  #### FIXME PDB #### yapf: disable

            # -----------------------------
            # Carry forward (sequential dependency)
            if i < len(race_numbers) - 1:
                race_next = race_numbers[i + 1]
                self.carry_forward_by_id(df_races,
                                         race_from=race_n,
                                         race_to=race_next,
                                         src_col=Col.POST_RACE_HANDICAP,
                                         dst_col=Col.PRE_RACE_HANDICAP)

        # -----------------------------
        stats_cols = [
            Col.RACE_PERFORMANCE,
            Col.HANDICAP_RACE_PERFORMANCE,
            Col.PRE_RACE_HANDICAP,
            Col.POST_RACE_HANDICAP
        ]

        # Only valid rows contribute to stats
        df_valid = df_races.loc[df_races[Col.VALID], stats_cols]

        stats = df_valid.groupby(level=0).agg(['mean', 'std'])

        # Rename aggregation level
        stats = stats.rename(columns={'mean': 'Mean', 'std': 'Std Devn'}, level=1)
        # Flatten columns
        stats.columns = [f"{col} {stat}" for col, stat in stats.columns]

        # # Compute stats per race (level=0)
        # stats = df_valid.groupby(level=0).agg(['mean', 'std'])

        # # Flatten column names
        # stats.columns = [f"{col}_{stat}" for col, stat in stats.columns]

        # Map stats back to full dataframe
        race_index = df_races.index.get_level_values(0)
        for col in stats.columns:
            df_races[col] = race_index.map(stats[col])

        # # Statistics per race
        # for col in [
        #     Col.RACE_PERFORMANCE,
        #     Col.HANDICAP_RACE_PERFORMANCE,
        #     Col.PRE_RACE_HANDICAP,
        #     Col.POST_RACE_HANDICAP
        # ]:
        #     # Group by race
        #     for race_n, group_idx in df_races[valid_mask].groupby(level=0).groups.items():
        #         self.race_statistics(df_races, race_n, group_idx, col, col)


        # # For each race:
        # for i in range(len(race_numbers)):
        #     race_n = race_numbers[i]
        #     # Select boats with valid finish times for this race
        #     valid_mask = df_races.loc[race_n, Col.VALID]
        #     ids_valid = df_races.loc[race_n].index[valid_mask]
        #     ids_invalid = df_races.loc[race_n].index[~valid_mask]
        #     # df_races.loc[(race_n, ids_valid), "#"+Col.PRE_RACE_HANDICAP] = df_races.loc[(race_n, ids_valid), Col.PRE_RACE_HANDICAP]

        #     # --------------------------------------------------------------
        #     # Calculate corrected elapsed time
        #     df_races.loc[(race_n, ids_valid), "#"+Col.CORRECTED_ELAPSED] = (
        #         df_races.loc[(race_n, ids_valid), Col.ELAPSED] *
        #         df_races.loc[(race_n, ids_valid), "#"+Col.PRE_RACE_HANDICAP])

        #     df_races.loc[(race_n, ids_invalid), "#"+Col.CORRECTED_ELAPSED] = np.nan

        #     # Harmonic mean of corrected times
        #     corrected_elapsed = df_races.loc[(race_n, ids_valid),
        #                                      "#"+Col.CORRECTED_ELAPSED] # .dropna()
        #     if len(corrected_elapsed) > 0:
        #         harmonic_mean = hmean(corrected_elapsed)
        #     else:
        #         harmonic_mean = np.nan  # float("nan")
        #     logger.debug(f'race: {race_n}.  N = {len(corrected_elapsed)}; harmonic_mean \t= {harmonic_mean:6.3f} [s]')
        #     logger.debug(f'corrected_elapsed \t= \n{corrected_elapsed}')
        #     logger.debug(f'ids_valid \t= \n{ids_valid}')
        #     logger.debug(f'df_races.loc[(race_n, ids_valid), "#"+Col.CORRECTED_ELAPSED] \t= \n{df_races.loc[(race_n, ids_valid), "#"+Col.CORRECTED_ELAPSED]}')
        #     logger.warning('FIXME: Remove PDB!')
        #     import pdb; pdb.set_trace()  #### FIXME PDB #### yapf: disable

        #     # df_races[Col.CORRECTED_ELAPSED_HARMONIC_MEAN] = harmonic_mean
        #     df_races.loc[race_n,
        #                  "#"+Col.CORRECTED_ELAPSED_HARMONIC_MEAN] = harmonic_mean
        #     #     # --------------------------------------------------------------
        #     # Performance
        #     elapsed = df_races.loc[(race_n, ids_valid), Col.ELAPSED].dropna()
        #     df_races.loc[(race_n, ids_valid),
        #                  "#"+Col.RACE_PERFORMANCE] = harmonic_mean / elapsed
        #     df_races.loc[
        #         (race_n, ids_valid),
        #         "#"+Col.HANDICAP_RACE_PERFORMANCE] = harmonic_mean / corrected_elapsed

        #     # Blend update
        #     nominal_blend_factors = df_races.loc[(race_n, ids_valid),
        #                                 Col.NOMINAL_BLEND_FACTOR]

        #     blend_adjustment_factors = self.blend_adjustment_factor_vector(
        #         df_races.loc[(race_n, ids_valid), "#"+Col.RACE_PERFORMANCE],
        #         df_races.loc[(race_n, ids_valid), "#"+Col.PRE_RACE_HANDICAP],
        #         df_races.loc[(race_n, ids_valid), Col.AVERAGING])
        #     adjusted_blend_factor = blend_adjustment_factors * nominal_blend_factors
        #     df_races.loc[(race_n, ids_valid),
        #                  "#"+Col.BLEND_FACTOR] = adjusted_blend_factor

        #     df_races.loc[(race_n, ids_valid), "#"+Col.POST_RACE_HANDICAP] = (
        #         df_races.loc[(race_n, ids_valid), "#"+Col.PRE_RACE_HANDICAP] *
        #         (1 - adjusted_blend_factor) +
        #         df_races.loc[(race_n, ids_valid), "#"+Col.RACE_PERFORMANCE] *  #
        #         adjusted_blend_factor)
        #     # For invalid races just copy the pre to the post:
        #     df_races.loc[(race_n, ids_invalid),
        #                  "#"+Col.POST_RACE_HANDICAP] = df_races.loc[(
        #                      race_n, ids_invalid), "#"+Col.PRE_RACE_HANDICAP]

        #     # Performance increase
        #     df_races.loc[(race_n, ids_valid), "#"+Col.PERFORMANCE_INCREASE] = (
        #         df_races.loc[(race_n, ids_valid), "#"+Col.POST_RACE_HANDICAP] -
        #         df_races.loc[(race_n, ids_valid), "#"+Col.PRE_RACE_HANDICAP])
        #     #     # --------------------------------------------------------------
        #     #     # Statistics:
        #     #     self.race_statistics(df_races, race_n, ids_valid,
        #     #                          Col.RACE_PERFORMANCE, Col.RACE_PERFORMANCE)
        #     #     self.race_statistics(df_races, race_n, ids_valid,
        #     #                          Col.HANDICAP_RACE_PERFORMANCE, Col.HANDICAP_RACE_PERFORMANCE) # yapf: disable
        #     #     self.race_statistics(df_races, race_n, ids_valid,
        #     #                          Col.PRE_RACE_HANDICAP, Col.PRE_RACE_HANDICAP)
        #     #     self.race_statistics(df_races, race_n, ids_valid,
        #     #                          Col.POST_RACE_HANDICAP, Col.POST_RACE_HANDICAP)

        #     #     # subset = df_races.loc[(race_n, ids_valid), Col.RACE_PERFORMANCE]
        #     #     # mean = subset.mean() if not subset.empty else np.nan
        #     #     # std = subset.std() if not subset.empty else np.nan
        #     #     # df_races.loc[(race_n, ids_valid), "Performance Mean"] = mean
        #     #     # df_races.loc[(race_n, ids_valid), "Performance Std Devn"] = std
        #     #     # #
        #     #     # subset = df_races.loc[(race_n, ids_valid), Col.HANDICAP_RACE_PERFORMANCE]
        #     #     # mean = subset.mean() if not subset.empty else np.nan
        #     #     # std = subset.std() if not subset.empty else np.nan
        #     #     # df_races.loc[(race_n, ids_valid),
        #     #     #              "Handicap Performance Mean"] = mean
        #     #     # df_races.loc[(race_n, ids_valid),
        #     #     #              "Handicap Performance Std Devn"] = std
        #     #     # --------------------------------------------------------------

        #     if i < len(race_numbers) - 1:
        #         # Carry forward Post → next Pre
        #         race_next = race_numbers[i + 1]

        #         self.carry_forward_by_id(df_races,
        #                                  race_from=race_n,
        #                                  race_to=race_next,
        #                                  src_col="#"+Col.POST_RACE_HANDICAP,
        #                                  dst_col="#"+Col.PRE_RACE_HANDICAP)


        # --------------------------------------------------------------
        # Create a column with the mean performance absolute deviation
        mpd_per_race = df_races.groupby(level=Col.RACE_NO).apply(
            self.performance_mean_abs_deviation)
        df_races[Col.PERFORMANCE_MEAN_ABS_DEVN] = (
            df_races.index.get_level_values(Col.RACE_NO).map(mpd_per_race))
        # logger.debug(f'df_races.types \t= {df_races.dtypes}') # or omit ["A"]
        # --------------------------------------------------------------
        last_race_no = df_races.index.get_level_values(
            Col.RACE_NO).max()  # last race number
        final_handicaps = df_races.xs(last_race_no,
                                      level=Col.RACE_NO)[Col.POST_RACE_HANDICAP]
        df_competitors[Col.POST_SERIES_HANDICAP] = df_competitors.index.map(
            final_handicaps)  # pyright: ignore
        df_competitors[Col.HANDICAP_CHANGE] = df_competitors[
            Col.POST_SERIES_HANDICAP] - df_competitors[Col.PRE_SERIES_HANDICAP]
        # --------------------------------------------------------------
        # Fleet Performance Stats
        df_competitors[Col.PRE_SERIES_HANDICAP_MEAN] = df_competitors[
            Col.PRE_SERIES_HANDICAP].mean()
        df_competitors[Col.PRE_SERIES_HANDICAP_STD_DEVN] = df_competitors[
            Col.PRE_SERIES_HANDICAP].std()
        df_competitors[Col.POST_SERIES_HANDICAP_MEAN] = df_competitors[
            Col.POST_SERIES_HANDICAP].mean()
        df_competitors[Col.POST_SERIES_HANDICAP_STD_DEVN] = df_competitors[
            Col.POST_SERIES_HANDICAP].std()
        logger.warning('FIXME: Remove PDB!')
        import pdb; pdb.set_trace()  #### FIXME PDB #### yapf: disable

        return df_competitors, df_races

    def calc_performance_data_DEVELOPMENTA(self, df_competitors: pd.DataFrame,
                           df_races: pd.DataFrame):
        """Calcs each boat's handicap results and new handicaps.
        The Col.RACE_NO index must be an integer 1..NoOfRaces.
        :param df_competitors: 
        :param df_races: Multi-index [ RACE_NO, ID]

        """
        # --------------------------------------------------------------

        df_races = df_races.copy()
        df_races[Col.LOG_RACE_PERFORMANCE] = np.log(df_races[Col.RACE_PERFORMANCE])

        # --- Capability regression (vectorized) ---
        P = df_races[Col.LOG_RACE_PERFORMANCE]
        n = P.shape[0]
        x = np.arange(n)
        X = np.vstack([np.ones(n), x]).T

        beta, *_ = np.linalg.lstsq(X, P, rcond=None)
        intercept = beta[0]        # baseline capability a_j
        slope = beta[1]            # improvement rate b_j

        # --- Residuals (variation about capability line) ---
        P_fit = X @ beta
        residuals = P - P_fit

        # --- Variance decomposition ---
        residual_var = residuals.var(axis=0)

        luck_var = residual_var.min()         # fleet luck σ_L²
        risk_var = residual_var - luck_var    # tactical variance
        risk_var = np.clip(risk_var, 0, None)

        risk = np.sqrt(risk_var)
        # --- Results ---
        df_results = pd.DataFrame({
            "capability": intercept,
            "improvement": slope,
            "variance": residual_var,
            "risk": risk
        }, index=df_races.columns)

        logger.debug(f'Fleet luck std: \t= \n{np.sqrt(luck_var)}')
        with pd.option_context("display.max_rows", None, "display.max_columns", None, "display.width", 0, "display.max_colwidth", None, "display.precision", 3, "display.expand_frame_repr", False): # yapf: disable
            logger.debug(f'df_results \t= \n{df_results}')
        return
