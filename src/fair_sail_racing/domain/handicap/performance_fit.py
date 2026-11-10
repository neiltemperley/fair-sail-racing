# Copyright (c) 2025-2026 Neil Temperley
# SPDX-License-Identifier: MIT
# See the LICENSE file in the project root for full license text.
# https://github.com/neiltemperley/fair-sail-racing

import logging
import sys

import numpy as np
import numpy.linalg as linalg
import pandas as pd

from fair_sail_racing.schema import Col

# ##############################################################
logger = logging.getLogger(__name__)
handler = logging.StreamHandler(sys.stdout)
formatter_str: str = '%(levelname)-8s:%(filename)-15s:%(lineno)4d: %(funcName)-12s: %(message)s'
formatter = logging.Formatter(formatter_str)
handler.setFormatter(formatter)
logger.addHandler(handler)
logger.setLevel(logging.DEBUG)  # DEBUG, INFO, WARNING, ERROR
# ##############################################################


def performance_mean_abs_deviation(df_race: pd.DataFrame):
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


def residual_std_error(x, n_fit_params: int):
    """Residual Standard Error
    Equivalent to Standard Deviation for a curve fit.
    :param x: float or vector
    :param degree: no of fit parameters. Linear n_fit_params = 2.
    :returns: float or vector
    """
    n = len(x)
    return np.sqrt(
        (x**2).sum() / (n - n_fit_params)) if n > n_fit_params else np.nan


def linear_fit_race_performances(df_races: pd.DataFrame, ) -> pd.DataFrame:
    """Least Squares Linear Fit across each boat for all races with valid performance data.
    :param df_races: MultiIndex level (Col.RACE_NO, Col.ID) x (Pandas Default)
    :returns: df_races with fit results added.
    """
    df_races = df_races.copy()

    # Only consider races with valid performance
    # That's all we need. An alternative is Col.VALID and not Col.HER which is fewer races but has valid reference.
    df_valid = df_races[df_races[Col.PERFORMANCE_RACE_SCRATCH_LOG].notna(
    )].copy()  # copy() required here!
    assert not df_valid.empty, "Missing performance data."

    df_valid["_x"] = df_valid[Col.RACE_NO]
    df_valid["_y"] = df_valid[Col.PERFORMANCE_RACE_SCRATCH_LOG]

    # ++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++
    def fit(g):
        """Linear Fit"""
        x = g["_x"].to_numpy()
        y = g["_y"].to_numpy()

        if len(x) < 2:
            return pd.Series({"slope": np.nan, "intercept": np.nan})

        mx, my = x.mean(), y.mean()

        dx = x - mx
        dy = y - my

        denom = np.dot(dx, dx)
        if denom == 0:
            return pd.Series({"slope": np.nan, "intercept": np.nan})

        slope = np.dot(dx, dy) / denom
        intercept = my - slope * mx

        return pd.Series({"slope": slope, "intercept": intercept})

    # ++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++

    params = df_valid.groupby(Col.ID).apply(
        fit,
        include_groups=False,
    )

    # Write back to all Col.IDs:
    id_index = df_races[Col.ID]
    df_races[Col.PERFORMANCE_FIT_IMPROVEMENT_PER_RACE_LOG] = id_index.map(
        params["slope"])  # type: ignore
    df_races[Col.PERFORMANCE_FIT_INITIAL_CAPABILITY_LOG] = id_index.map(
        params["intercept"])  # type: ignore

    # Compute fitted y:
    race_no = df_races[Col.RACE_NO]
    y_fit = (df_races[Col.PERFORMANCE_FIT_INITIAL_CAPABILITY_LOG] +
             df_races[Col.PERFORMANCE_FIT_IMPROVEMENT_PER_RACE_LOG] * race_no)

    # Compute residuals (NaN if performance missing or not enough races):
    df_races[Col.PERFORMANCE_FIT_RESIDUAL_LOG] = (
        df_races[Col.PERFORMANCE_RACE_SCRATCH_LOG] - y_fit)

    # Variance of Linear Fit of Log data:
    df_races[Col.PERFORMANCE_FIT_RESIDUAL_LOG_VARIANCE] = (df_races.groupby(
        Col.ID)[Col.PERFORMANCE_FIT_RESIDUAL_LOG].transform("var"))

    # Residual Standard Error for Linear Fit of Log data:
    df_races[Col.PERFORMANCE_FIT_RESIDUAL_LOG_RSE] = (
        df_races  #
        .groupby(Col.ID)[Col.PERFORMANCE_FIT_RESIDUAL_LOG]  #
        .transform(residual_std_error, n_fit_params=2))

    # --------------------------------------------------------------
    # with pd.option_context("display.max_rows", None, "display.max_columns", None, "display.width", 0, "display.max_colwidth", None, "display.precision", 3, "display.expand_frame_repr", False): # yapf: disable
    #     logger.debug(f'df_races \t= \n{df_races}') # yapf: disable

    return df_races


def calc_race_competitor_characteristics(df_races: pd.DataFrame, ):
    """Calc characteristics such as competitor risk appetite, race chaos levels

    :param df: Altered in place! MultiIndex level (Col.RACE_NO, Col.ID) x (Pandas Default)
    :returns: df_races with extra columns added.

    """
    # with pd.option_context("display.max_rows", None, "display.max_columns", None, "display.width", 0, "display.max_colwidth", None, "display.precision", 3, "display.expand_frame_repr", False): # yapf: disable
    #     logger.debug(f'df_races \t= \n{df_races}', stack_info=True) # yapf: disable

    # --------------------------------------------------------------
    # OLDER IDEA:
    # Boat residual variance

    # boat_residual_var = (df_races.groupby(
    #     level=Col.ID)[Col.PERFORMANCE_FIT_RESIDUAL_LOG].var(ddof=1))
    # Assume luck variance is common to all.
    # So the best estimate is the lowest variance.
    # Fleet luck floor.
    # luck_var = boat_residual_var.min()

    # # Tactical risk taking
    # risk = np.sqrt(np.clip(boat_residual_var - luck_var, 0, None))

    # # Attach to race dataframe
    # df_races[Col.RISK] = df_races.index.get_level_values(Col.ID).map(risk)

    # --------------------------------------------------------------
    # # Race randomness (scatter of boats)

    # race_variance = (df_races.groupby(
    #     level=Col.RACE_NO)[Col.HANDICAP_LOG_RESIDUAL].var(ddof=1))

    # race_randomness = np.sqrt(race_variance)

    # df_races[Col.RACE_RANDOMNESS] = (df_races.index.get_level_values(
    #     Col.RACE_NO).map(race_randomness))

    # --------------------------------------------------------------
    # Skill vs luck fraction (explanatory power)

    # total_var = df_P.var()
    # residual_mean_var = boat_residual_var.mean()

    # skill_fraction = 1 - residual_mean_var / total_var

    # ==============================================================
    # Build residual matrix (boats × races)
    # Note: Col.RESIDUAL is after capability is removed so it is a handicap residual.
    df_residuals = df_races.pivot(
        index=Col.ID,
        columns=Col.RACE_NO,
        values=Col.PERFORMANCE_FIT_RESIDUAL_LOG,
    )
    # logger.debug('df_races \t= \n%s', df_races.to_string(max_rows=60, float_format=lambda x: f"{x:.3f}")) # yapf: disable

    # Count valid residuals per boat
    boat_counts = df_races.groupby(Col.ID)[Col.PERFORMANCE_FIT_RESIDUAL_LOG].count()
    # Minimum number of races to compute risk
    MIN_RACES_FOR_RISK = 2
    valid_boats_mask = boat_counts >= MIN_RACES_FOR_RISK

    # --------------------------------------------------------------
    # Scale so every race has: mean = 0, std dev = 1
    # Make calc more immune to fleet composition where missing boats can distort the stats:
    #
    # Centre races using available boats
    #
    # Since we assumed a straight line capability change per race
    # we have an expected fleet performance for each race.
    # Fleet-average performance per race compared to expected.
    s_fleet_performance: pd.Series = df_residuals.mean(
        axis=0, skipna=True)  # type: ignore Series: index=races, values=D_j

    # Center by race
    df_residuals_centred = df_residuals - s_fleet_performance  # E.mean(axis=0)

    # Note: This normalisation step (deliberately) hides the differences in spreads between races
    # Race variability (ignoring missing boats) of each race
    race_std = df_residuals_centred.std(axis=0)

    # Scale by race
    df_residuals_centred_normalised = df_residuals_centred.div(race_std.replace(0, 1), axis=1)
    # Now fill missing boats with 'safe/probable' mean value of zero
    df_residuals_centred_normalised = df_residuals_centred_normalised.fillna(0)

    # logger.debug('s_fleet_performance \t= \n%s', s_fleet_performance.to_string(max_rows=60, float_format=lambda x: f"{x:.4f}")) # yapf: disable
    # logger.debug('df_residuals          \t= \n%s', df_residuals.to_string(max_rows=14, float_format=lambda x: f"{x:.3f}")) # yapf: disable
    # logger.debug('df_residuals_centered \t= \n%s', df_residuals_centred.to_string(max_rows=30, float_format=lambda x: f"{x:.3f}")) # yapf: disable
    # logger.debug('df_residuals_centred_normalised \t= \n%s', df_residuals_centred_normalised.to_string(max_rows=30, float_format=lambda x: f"{x:.3f}")) # yapf: disable
    # --------------------------------------------------------------
    # Singular Value Decomposition:
    U, S, Vt = linalg.svd(df_residuals_centred_normalised.values, full_matrices=False)
    race_chaos = pd.Series(Vt[0], index=df_residuals.columns, name="race_chaos")
    boat_risk_appetite = pd.Series(U[:, 0] * S[0],
                                   index=df_residuals.index,
                                   name="boat_risk")
    # Fix sign
    if race_chaos.mean() < 0:
        race_chaos *= -1
        boat_risk_appetite *= -1
    # --------------------------------------------------------------
    # Assign NaN to boats with too few races
    boat_risk_appetite.loc[~valid_boats_mask] = np.nan

    # Ensure chaos and risk results can be compared across series:
    # This gives chaos in the same units of log performance as the residuals
    race_chaos_absolute = race_chaos * race_std
    boat_risk_appetite_absolute = boat_risk_appetite * race_std.mean()
    # --------------------------------------------------------------
    # Map race metrics to df_races by RACE_NO:
    df_races[Col.PERFORMANCE_FLEET_RACE] = df_races[Col.RACE_NO].map(s_fleet_performance) # type: ignore
    df_races[Col.RACE_CHAOS] = df_races[Col.RACE_NO].map(race_chaos_absolute)
    # --------------------------------------------------------------
    # Map boat metrics to df_races by boat ID:
    df_races[Col.RISK_APPETITE] = df_races[Col.ID].map(boat_risk_appetite_absolute)
    # --------------------------------------------------------------

    # logger.debug('df_races \t= \n%s', df_races.to_string(max_rows=14, float_format=lambda x: f"{x:.3f}")) # yapf: disable

    return df_races
