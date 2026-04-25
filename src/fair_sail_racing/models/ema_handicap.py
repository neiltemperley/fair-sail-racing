import logging
import sys
from dataclasses import dataclass, field
from typing import ClassVar

import numpy as np
import pandas as pd
from scipy.stats import cumfreq, hmean

from ..columns.canonical import Col, HandicapBlendingBalance, BlendFactorConfidenceKey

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

    # def linear_fit_race_performances(
    #     self,
    #     df: pd.DataFrame,
    # ) -> pd.DataFrame:
    #     """Least Squares Linear Fit across each boat for all races with valid performance data.
    #     Results are stored in place in df.

    #     :param df: MultiIndex level (Col.RACE_NO, Col.ID) x (Pandas Default)
    #     :returns: df_races with fit data added.

    #     """
    #     # Only consider races with valid performance
    #     # That's all we need. An alternative is Col.VALID and not Col.HER which is fewer races but has valid reference.
    #     mask_valid = df[Col.PERFORMANCE_RACE_SCRATCH_LOG].notna()
    #     df_valid = df.loc[mask_valid]

    #     # Only fit to valid data:
    #     xs = pd.Series(
    #         df_valid.index.get_level_values(Col.RACE_NO),
    #         index=df_valid.index,
    #     )
    #     ys = df_valid[Col.PERFORMANCE_RACE_SCRATCH_LOG]

    #     g = ys.groupby(level=Col.ID)
    #     gx = xs.groupby(level=Col.ID)

    #     n_races = g.transform("count")
    #     enough_races = n_races >= 2

    #     mx = gx.transform("mean")
    #     my = g.transform("mean")

    #     dx = xs - mx
    #     dy = ys - my

    #     num = (dx * dy).groupby(level=Col.ID).transform("sum")
    #     den = (dx * dx).groupby(level=Col.ID).transform("sum")

    #     valid_fit = (den != 0) & enough_races

    #     slope = (num / den).where(valid_fit)
    #     # Intercept at "Race 0"
    #     intercept = (my - slope * mx).where(valid_fit)

    #     # Assign to original df_races (NaNs go to unmasked/invalid cols.)
    #     df.loc[intercept.index,
    #            Col.PERFORMANCE_FIT_INITIAL_CAPABILITY_LOG] = intercept
    #     df.loc[slope.index,
    #            Col.PERFORMANCE_FIT_IMPROVEMENT_PER_RACE_LOG] = slope

    #     # --------------------------------------------------------------
    #     # Calc Variance:
    #     # Reindex slope and intercept to match original df_races
    #     xs_full = pd.Series(
    #         df.index.get_level_values(Col.RACE_NO),
    #         index=df.index,
    #     )

    #     slope_full = slope.reindex(df.index)
    #     intercept_full = intercept.reindex(df.index)

    #     # Compute fitted y:
    #     y_fit = intercept_full + slope_full * xs_full

    #     # Compute residuals (NaN if performance missing or not enough races):
    #     df[Col.PERFORMANCE_FIT_LOG_RESIDUAL] = (
    #         df[Col.PERFORMANCE_RACE_SCRATCH_LOG] - y_fit)
    #     # Log variance:
    #     df[Col.PERFORMANCE_FIT_LOG_RESIDUAL_VARIANCE] = (df.groupby(
    #         level=Col.ID)[Col.PERFORMANCE_FIT_LOG_RESIDUAL].transform("var"))

    #     with pd.option_context("display.max_rows", 10, "display.max_columns", None, "display.width", 0, "display.max_colwidth", None, "display.precision", 3, "display.expand_frame_repr", False): # yapf: disable
    #         logger.debug(f'df \t= \n{df}') # yapf: disable
    #     return df

    def log_performance_to_performance(self, log_performance):
        """Convert log value back to peformance
        :param log_performance: float or vector
        :returns: 
        """
        return (np.exp(log_performance) - 1)

    # def calc_performance_data_OLD(self, df_competitors: pd.DataFrame,
    #                               df_races: pd.DataFrame):

    #     df_races = df_races.copy()
    #     df_races = df_races.sort_index(level=Col.RACE_NO)

    #     # --------------------------------------------------------------
    #     # Fleet-relative log performance
    #     df_races[Col.PERFORMANCE_RACE_SCRATCH_LOG] = np.log(
    #         df_races[Col.PERFORMANCE_RACE_SCRATCH])
    #     # mask_valid_performance = ~df_races[Col.NOMINAL_HER]
    #     # df_P = df_races.loc[mask_valid_performance, Col.LOG_RACE_PERFORMANCE]

    #     # --------------------------------------------------------------
    #     df = df_races.copy()

    #     # Only consider races with valid performance
    #     # That's all we need. An alternative is Col.VALID and not Col.HER which is fewer races but has valid reference.
    #     mask_valid = df[Col.PERFORMANCE_RACE_SCRATCH_LOG].notna()
    #     df_valid = df[mask_valid].copy()

    #     # Extract x (race number) and y (performance)
    #     xs = df_valid.index.get_level_values(Col.RACE_NO)
    #     ys = df_valid[Col.PERFORMANCE_RACE_SCRATCH_LOG]

    #     df_valid["_x"] = xs
    #     df_valid["_y"] = ys

    #     # Count races per boat
    #     n_races = df_valid.groupby(level=Col.ID)["_y"].transform("count")

    #     # Only fit if at least 2 races
    #     enough_races = n_races >= 2

    #     # Compute means
    #     mx = df_valid.groupby(level=Col.ID)["_x"].transform("mean")
    #     my = df_valid.groupby(level=Col.ID)["_y"].transform("mean")

    #     dx = df_valid["_x"] - mx
    #     dy = df_valid["_y"] - my

    #     # Compute slope and intercept (vectorized)
    #     slope = ((dx * dy).groupby(level=Col.ID).transform("sum") / #  pyright: ignore
    #              (dx * dx).groupby(level=Col.ID).transform("sum")) #  pyright: ignore yapf: disable
    #     intercept = my - slope * mx

    #     # Mask boats with too few races
    #     slope = slope.where(enough_races, other=float("nan"))
    #     intercept = intercept.where(enough_races, other=float("nan"))

    #     # Assign to original df_races (NaNs go to unmasked/invalid cols.)
    #     df_racesPERFORMANCE_FIT_INITIAL_CAPABILITY_LOG
    #         Col.PERFORMANCE_FIT_LOG_INITIAL_CAPABILITY] = intercept.reindex(
    #             df_raPERFORMANCE_FIT_IMPROVEMENT_PER_RACE_LOG
    #     df_races[Col.PERFORMANCE_FIT_LOG_IMPROVEMENT_PER_RACE] = slope.reindex(
    #         df_races.index)

    #     # Compute single series-wide std dev of improvement (on original scale)
    #     fleet_improvementPERFORMANCE_FIT_IMPROVEMENT_PER_RACE_LOG
    #         df_races[Col.PERFORMANCE_FIT_LOG_IMPROVEMENT_PER_RACE]).std()
    #     # Assign the scalar to all rows
    #     # df_races[Col.IMPROVEMENT_PER_RACE_STD_DEVN] = improvement_std

    #     # Reindex slope and intercept to match original df_races
    #     slope_full = slope.reindex(df_races.index)
    #     intercept_full = intercept.reindex(df_races.index)

    #     # Compute fitted y
    #     y_fit = intercept_full + slope_full * df_races.index.get_level_values(
    #         Col.RACE_NO)

    #     # Compute residuals (NaN if performance missing or not enough races)
    #     df_races[Col.PERFORMANCE_FIT_LOG_RESIDUAL] = df_races[
    #         Col.PERFORMANCE_RACE_SCRATCH_LOG] - y_fit

    #     # --------------------------------------------------------------
    #     # Boat residual variance

    #     boat_residual_var = (df_races.groupby(
    #         level=Col.ID)[Col.PERFORMANCE_FIT_LOG_RESIDUAL].var(ddof=1))

    #     # Assume luck variance is common to all.
    #     # So the best estimate is the lowest variance.
    #     # Fleet luck floor.
    #     # luck_var = boat_residual_var.min()

    #     # # Tactical risk taking
    #     # risk = np.sqrt(np.clip(boat_residual_var - luck_var, 0, None))

    #     # # Attach to race dataframe
    #     # df_races[Col.RISK] = df_races.index.get_level_values(Col.ID).map(risk)

    #     # --------------------------------------------------------------
    #     # Race randomness (scatter of boats)

    #     race_variance = (df_races.groupby(
    #         level=Col.RACE_NO)[Col.PERFORMANCE_FIT_LOG_RESIDUAL].var(ddof=1))

    #     race_randomness = np.sqrt(race_variance)

    #     df_races[Col.RACE_RANDOMNESS] = (df_races.index.get_level_values(
    #         Col.RACE_NO).map(race_randomness))

    #     # --------------------------------------------------------------
    #     # Skill vs luck fraction (explanatory power)

    #     # total_var = df_P.var()
    #     # residual_mean_var = boat_residual_var.mean()

    #     # skill_fraction = 1 - residual_mean_var / total_var

    #     # ==============================================================
    #     # Build residual matrix (boats × races)
    #     # Note: Col.RESIDUAL is after capability is removed so it is a handicap residual.
    #     Residuals = df_races[Col.PERFORMANCE_FIT_LOG_RESIDUAL].unstack(
    #         Col.RACE_NO)

    #     # Count valid residuals per boat
    #     boat_counts = df_races.groupby(
    #         level=Col.ID)[Col.PERFORMANCE_FIT_LOG_RESIDUAL].count()
    #     # Minimum number of races to compute risk
    #     MIN_RACES_FOR_RISK = 2
    #     valid_boats_mask = boat_counts >= MIN_RACES_FOR_RISK

    #     # --------------------------------------------------------------
    #     # Scale so every race has: mean = 0, std dev = 1
    #     # Make more immune to fleet composition where missing boats can distort the stats:
    #     # center races using available boats
    #     #
    #     # Since we assumed a straight line capability change per race
    #     # we have an expected fleet performance for each race.
    #     # Fleet-average performance per race compared to expected.
    #     fleet_performance = Residuals.mean(
    #         axis=0, skipna=True)  # Series: index=races, values=D_j
    #     # Center by race
    #     Residuals_centered = Residuals - fleet_performance  # E.mean(axis=0)

    #     # Note: This normalisation step (deliberately) hides the differences in spreads between races
    #     # Race variability (ignoring missing boats) of each race
    #     race_std = Residuals_centered.std(axis=0)
    #     # Scale by race
    #     Residuals_centered = Residuals_centered.div(race_std.replace(0, 1),
    #                                                 axis=1)
    #     # Now fill missing boats with 'safe/probable' mean value of zero
    #     Residuals_centered = Residuals_centered.fillna(0)
    #     # --------------------------------------------------------------

    #     U, S, Vt = np.linalg.svd(Residuals_centered.values,
    #                              full_matrices=False)

    #     race_chaos = pd.Series(Vt[0],
    #                            index=Residuals.columns,
    #                            name="race_chaos")
    #     boat_risk_appetite = pd.Series(U[:, 0] * S[0],
    #                                    index=Residuals.index,
    #                                    name="boat_risk")
    #     # Fix sign
    #     if race_chaos.mean() < 0:
    #         race_chaos *= -1
    #         boat_risk_appetite *= -1
    #     # --------------------------------------------------------------

    #     # Assign NaN to boats with too few races
    #     boat_risk_appetite.loc[~valid_boats_mask] = np.nan

    #     # Ensure chaos and risk results can be compared across series:
    #     # This gives chaos in the same units of log performance as the residuals
    #     race_chaos_absolute = race_chaos * race_std
    #     boat_risk_appetite_absolute = boat_risk_appetite * race_std.mean()

    #     # Map race metrics to df_races by RACE_NO:
    #     df_races[Col.PERFORMANCE_FLEET_RACE] = df_races.index.get_level_values(
    #         Col.RACE_NO).map(fleet_performance)
    #     df_races[Col.RACE_CHAOS] = df_races.index.get_level_values(
    #         Col.RACE_NO).map(race_chaos_absolute)

    #     # Map boat metrics to df_races by boat ID:
    #     df_races[Col.RISK_APPETITE] = df_races.index.get_level_values(
    #         Col.ID).map(boat_risk_appetite_absolute)

    #     # ==============================================================
    #     df_races[Col.PERFORMANCE_FLEET_RACE_PCT] = (
    #         np.exp(df_races[Col.PERFORMANCE_FLEET_RACE]) - 1) * 100
    #     df_races[Col.RACE_CHAOS_PCT] = (np.exp(df_races[Col.RACE_CHAOS]) -
    #                                     1) * 100
    #     df_races[Col.RISK_APPETITE_PCT] = (
    #         np.exp(df_races[Col.RISK_APPETITE]) - 1) * 100

    #     # --------------------------------------------------------------
    #     # Boat sPERFORMANCE_FIT_INITIAL_CAPABILITY_LOG
    #     df_results = pd.DataFrame({
    #         Col.PERFPERFORMANCE_FIT_INITIAL_CAPABILITY_LOG
    #         df_rPERFORMANCE_FIT_IMPROVEMENT_PER_RACE_LOG
    #             Col.PERFORMANCE_FIT_LOG_INITIAL_CAPABILITY].first(),
    #         Col.PERFPERFORMANCE_FIT_IMPROVEMENT_PER_RACE_LOG
    #         df_rPERFORMANCE_FIT_LOG_RESIDUAL_VARIANCE
    #             Col.PERFORMANCE_FIT_LOG_IMPROVEMENT_PER_RACE].first(),
    #         Col.PERFORMANCE_FIT_LOG_VARIANCE:
    #         boat_residual_var,
    #         Col.RISK_APPETITE:
    #         df_races.groupby(level=Col.ID)[Col.RISK_APPETITE].first(),
    #     })

    #     # with pd.option_context("display.max_rows", 10, "display.max_columns", None, "display.width", 0, "display.max_colwidth", None, "display.precision", 3, "display.expand_frame_repr", False): # yapf: disable
    #     #     logger.debug(f'df_results \t= \n{df_results}')
    #     # --------------------------------------------------------------
    #     # Any left over residuals are luck!
    #     total_var = df_races[Col.PERFORMANCE_RACE_SCRATCH_LOG].var()
    #     residual_var = df_races[Col.PERFORMANCE_FIT_LOG_RESIDUAL].var()
    #     skill_fraction = 1 - residual_var / total_var
    #     luck_std = np.sqrt(residual_var)

    #     logger.debug(f"Fleet improvement std = {fleet_improvement_std:.4f}")
    #     logger.debug(f"Fleet luck std      = {luck_std:.4f}")
    #     logger.debug(f"Skill fraction      = {skill_fraction:.3f}")
    #     logger.debug(f"Mean race randomness= {race_randomness.mean():.4f}")


    #     return df_races, df_results

    # # def calc_performance_data(self, df_competitors: pd.DataFrame,
    # #                           df_races: pd.DataFrame):
    # #     raise NotImplementedError(
    # #         f'Subclasses must implement "calc_performance_data()"')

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
        df_work[Col.FIRST_VALID_PRE_RACE_HANDICAP] = False
        df_work[Col.FIRST_VALID_PRE_RACE_HANDICAP] = (df_work[Col.VALID_COUNT] == n_her_required+1)

        her_counts: pd.Series = pd.Series(df_work.groupby(level=Col.ID)[Col.NOMINAL_HER].sum())
        assert her_counts.le(
            n_her_required).all(), "A boat has more HERs scored than allowed"

        # df_placings = pd.DataFrame(index=df_work.index)
        # df_placings[Col.NOMINAL_HER] = df_work[Col.NOMINAL_HER]

        # self.df_placings = self.df_placings.assign(xHER=df_work[Col.NOMINAL_HER]) # write back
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
        deviations = df_race[Col.PERFORMANCE_RACE_SCRATCH] - df_race[Col.HANDICAP_PRE_RACE]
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
            confidence = self.competitors.loc[boat_id, Col.HANDICAP_CONFIDENCE_PRE_SERIES]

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
                           df_races: pd.DataFrame) -> pd.DataFrame:
        """Calcs each boat's handicap results and new handicaps.
        The Col.RACE_NO index must be an integer 1..NoOfRaces.

        :param df_competitors: Index level (Col.ID) x (Pandas Default).
        :param df_races: Index level (Col.RACE_NO, Col.ID) x (Pandas Default).
        :returns: Modified df_competitors, df_races, df_series_summary
        """
        # --------------------------------------------------------------
        df_races = df_races.copy()
        # Set Col.HANDICAP_PRE_RACE for Race 1, with NAs if no match:
        # Competitors has index level (Col.ID) x (Pandas Default)
        mask_race1 = (df_races.index.get_level_values(Col.RACE_NO) == 1)
        df_races.loc[mask_race1, Col.HANDICAP_PRE_RACE] = (
            df_races.loc[mask_race1].index.get_level_values(Col.ID)
            .map(df_competitors[Col.HANDICAP_PRE_SERIES])
        )
        # Make sure the races are in numeric order
        race_numbers = sorted(
            df_races.index.get_level_values(Col.RACE_NO).unique())
        # --------------------------------------------------------------
        # We have to analyse race by race due to Pre/Post Race Handicap dependence!
        for i, race_n in enumerate(race_numbers):

            # --- Slice once ---
            df_race = df_races.loc[race_n]
            valid = df_race[Col.VALID]
            invalid = ~valid
            # --- Pre-extract columns ---
            elapsed = df_race[Col.TIME_ELAPSED]
            pre_race_handicap = df_race[Col.HANDICAP_PRE_RACE]

            # -----------------------------
            # Corrected elapsed
            time_handicap = (elapsed * pre_race_handicap).where(valid)
            #logger.debug(f'race_n = {race_n}. corrected_elapsed\t= \n{corrected_elapsed}')

            # Harmonic mean
            # Note:dropna() not needed because valid covers it....
            time_handicap_valid = time_handicap[valid].dropna()
            #logger.debug(f'corrected_valid \t= \n{corrected_valid}')
            time_harmonic_mean = hmean(time_handicap_valid) if not time_handicap_valid.empty else np.nan
            time_harmonic_mean_series = pd.Series(time_harmonic_mean, index=df_race.index)

            # Performance
            race_performance = (time_harmonic_mean / elapsed).where(valid)
            handicap_performance = (time_harmonic_mean / time_handicap).where(valid)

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
            df_races.loc[race_n, Col.TIME_HANDICAP] = time_handicap.values
            df_races.loc[race_n, Col.TIME_HANDICAP_HARMONIC_MEAN] = time_harmonic_mean_series.values
            df_races.loc[race_n, Col.PERFORMANCE_RACE_SCRATCH] = race_performance.values
            df_races.loc[race_n, Col.PERFORMANCE_RACE_HANDICAP] = handicap_performance.values
            df_races.loc[race_n, Col.BLEND_FACTOR] = blend_factor.values
            df_races.loc[race_n, Col.HANDICAP_POST_RACE] = post_race_handicap.values
            df_races.loc[race_n, Col.PERFORMANCE_INCREASE] = perf_increase.values

            #logger.debug(f'corrected_elapsed \t= \n{corrected_elapsed}')
            #logger.debug(f'time_harmonic_mean \t= \n{time_harmonic_mean}')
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
                                         src_col=Col.HANDICAP_POST_RACE,
                                         dst_col=Col.HANDICAP_PRE_RACE)

        # -----------------------------
        # Useful for analysis, e.g. curve fitting.
        # df_races[Col.PERFORMANCE_RACE_SCRATCH_LOG] = np.log(df_races[Col.PERFORMANCE_RACE_SCRATCH])
        # ==============================================================
        # logger.warning('FIXME: Keep competitor stats.. They get written back to self.df_competitors')
        # --------------------------------------------------------------
        # last_race_no = df_races.index.get_level_values(
        #     Col.RACE_NO).max()  # last race number
        # final_handicaps = df_races.xs(last_race_no,
        #                               level=Col.RACE_NO)[Col.HANDICAP_POST_RACE]

        # df_competitors[Col.HANDICAP_POST_SERIES] = df_competitors.index.map(
        #     final_handicaps)  # pyright: ignore
        # df_competitors[Col.HANDICAP_CHANGE] = df_competitors[
        #     Col.HANDICAP_POST_SERIES] - df_competitors[Col.HANDICAP_PRE_SERIES]

        # df_registered = df_competitors.loc[df_competitors[Col.REGISTERED]]
        # df_series_handicap_summary = pd.DataFrame(df_registered[[Col.HANDICAP_PRE_SERIES, Col.HANDICAP_POST_SERIES, Col.HANDICAP_CHANGE]])
        # --------------------------------------------------------------
        # Fleet Performance Stats
        # df_competitors[Col.HANDICAP_PRE_SERIES_MEAN] = df_competitors[
        #     Col.HANDICAP_PRE_SERIES].mean()
        # df_competitors[Col.HANDICAP_PRE_SERIES_STD_DEVN] = df_competitors[
        #     Col.HANDICAP_PRE_SERIES].std()
        # df_competitors[Col.HANDICAP_POST_SERIES_MEAN] = df_competitors[
        #     Col.HANDICAP_POST_SERIES].mean()
        # df_competitors[Col.HANDICAP_POST_SERIES_STD_DEVN] = df_competitors[
        #     Col.HANDICAP_POST_SERIES].std()
        # logger.warning('FIXME: Remove PDB!')
        # import pdb; pdb.set_trace()  #### FIXME PDB #### yapf: disable

        return df_races

    def calc_performance_data_DEVELOPMENTA(self, df_competitors: pd.DataFrame,
                           df_races: pd.DataFrame):
        """Calcs each boat's handicap results and new handicaps.
        The Col.RACE_NO index must be an integer 1..NoOfRaces.
        :param df_competitors: 
        :param df_races: Multi-index [ RACE_NO, ID]

        """
        # --------------------------------------------------------------

        df_races = df_races.copy()
        df_races[Col.PERFORMANCE_RACE_SCRATCH_LOG] = np.log(df_races[Col.PERFORMANCE_RACE_SCRATCH])

        # --- Capability regression (vectorized) ---
        P = df_races[Col.PERFORMANCE_RACE_SCRATCH_LOG]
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
