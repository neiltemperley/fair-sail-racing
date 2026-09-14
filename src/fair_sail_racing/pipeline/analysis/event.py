import logging
import sys
from dataclasses import dataclass  # , field

import numpy as np
import pandas as pd
from fair_sail_racing.schema import Col
from fair_sail_racing.domain.handicap.performance_fit import (
    calc_race_competitor_characteristics, linear_fit_race_performances)

from .analysis_results import AnalysisResults

# ##############################################################
logger = logging.getLogger(__name__)
handler = logging.StreamHandler(sys.stdout)
formatter_str: str = '%(levelname)-8s:%(pathname)-15s:%(lineno)4d: %(funcName)-12s: %(message)s'
formatter = logging.Formatter(formatter_str)
handler.setFormatter(formatter)
logger.addHandler(handler)
logger.setLevel(logging.DEBUG)  # DEBUG, INFO, WARNING, ERROR
# ##############################################################


@dataclass
class EventAnalysis:

    def compute_competitor_statistics_event(
        self,
        df_races_analysis: pd.DataFrame,
    ) -> pd.DataFrame:
        """
        Summary statistics for all valid boat times over series.
        :param series: 
        :param df_races_analysis: Handicap races (Col.RACE_NO, Col.ID) x (Field)
        :param fleet: 
        :returns: MultiIndex columns (Col.ID) x (Field, Statistic)
        """
        # with pd.option_context("display.max_rows", 10, "display.max_columns", None, "display.width", 0, "display.max_colwidth", None, "display.precision", 3, "display.expand_frame_repr", False): # yapf: disable
        #     logger.debug(f'df_races \t= \n{df_races}') # yapf: disable

        # I'd think I want this (non-valid should safely be NAs)
        #df_races = df_races_analysis.loc[df_races_analysis[Col.VALID]].copy()
        df_races = df_races_analysis.copy()

        df_stats = (
            df_races # 
            .groupby(Col.ID)
            .agg(
                **{
                Col.PERFORMANCE_RACE_SCRATCH_MEAN: (Col.PERFORMANCE_RACE_SCRATCH, "mean"),
                Col.PERFORMANCE_RACE_SCRATCH_STD_DEV: (Col.PERFORMANCE_RACE_SCRATCH, "std"),
                # Col.PERFORMANCE_RACE_SCRATCH_MEAN_ABS_DEVN: ("_deviation", lambda s: s.abs().mean()),
                Col.PERFORMANCE_RACE_HANDICAP_MEAN: (Col.PERFORMANCE_RACE_HANDICAP, "mean"),
                Col.PERFORMANCE_RACE_HANDICAP_STD_DEV: (Col.PERFORMANCE_RACE_HANDICAP, "std"),
            })
        ) # yapf: disable

        # df_series_stats.columns = [f"{col}_{stat}" for col, stat in df_series_stats.columns]

        # with pd.option_context("display.max_rows", 10, "display.max_columns", None, "display.width", 0, "display.max_colwidth", None, "display.precision", 3, "display.expand_frame_repr", False): # yapf: disable
        #     logger.debug(f'df _stats\t= \n{df_stats}') # yapf: disable
        return df_stats # type: ignore

    def compute_series_statistics(
        self,
        df_races_analysis: pd.DataFrame,
    ) -> pd.DataFrame:
        """
        Summary statistics for all boats over series when elpased times are valid.
        :param series: 
        :param df_races_analysis: Handicap races. Levels named (Col.RACE_NO, Col.ID) x (Pandas default)
        :param fleet: 
        :returns: MultiIndex levels: named (Col.RACE_NO) x unnamed (Field, Statistic)
        """
        # with pd.option_context("display.max_rows", 10, "display.max_columns", None, "display.width", 0, "display.max_colwidth", None, "display.precision", 3, "display.expand_frame_repr", False): # yapf: disable
        #     logger.debug(f'df_races_analysis \t= \n{df_races_analysis}') # yapf: disable

        # I'd think I want this (non-valid should safely be NAs)
        #df_races = df_races_analysis.loc[df_races_analysis[Col.VALID]].copy()
        df_races = df_races_analysis.copy()
        df_races["_deviation"] = (df_races[Col.PERFORMANCE_RACE_SCRATCH] - df_races[Col.HANDICAP_PRE_RACE])

        logger.warning('FIXME: This is probably better!')
        df_series_stats = (
            df_races
            .groupby(Col.RACE_NO)
            .agg(
                **{
                    Col.PERFORMANCE_RACE_SCRATCH_MEAN: (Col.PERFORMANCE_RACE_SCRATCH, "mean"),
                    Col.PERFORMANCE_RACE_SCRATCH_STD_DEV: (Col.PERFORMANCE_RACE_SCRATCH, "std"),
                    Col.PERFORMANCE_RACE_SCRATCH_MEAN_ABS_DEVN: ("_deviation", lambda s: s.abs().mean()),
                    Col.PERFORMANCE_RACE_HANDICAP_MEAN: (Col.PERFORMANCE_RACE_HANDICAP, "mean"),
                    Col.PERFORMANCE_RACE_HANDICAP_STD_DEV: (Col.PERFORMANCE_RACE_HANDICAP, "std"),
                    Col.HANDICAP_PRE_RACE_MEAN: (Col.HANDICAP_PRE_RACE, "mean"),
                    Col.HANDICAP_PRE_RACE_STD_DEV: (Col.HANDICAP_PRE_RACE, "std"),
                    Col.HANDICAP_POST_RACE_MEAN: (Col.HANDICAP_POST_RACE, "mean"),
                    Col.HANDICAP_POST_RACE_STD_DEV: (Col.HANDICAP_POST_RACE, "std"),
                 }
            )
        )

        # with pd.option_context("display.max_rows", 10, "display.max_columns", None, "display.width", 0, "display.max_colwidth", None, "display.precision", 3, "display.expand_frame_repr", False): # yapf: disable
        #     logger.debug(f'df_series_stats \t= \n{df_series_stats}') # yapf: disable
        return df_series_stats # type: ignore


    def log_performance_to_performance(self, log_performance):
        """Convert log value back to peformance
        :param log_performance: float or vector
        :returns: 
        """
        return (np.exp(log_performance) - 1)

    def calc_performance_data(
        self,
        df_races_analytics: pd.DataFrame,
    ):
        """Calc competitor performance data based on residuals
        after fitting a straight line to performance.

        :param df_races_analytics: 
        :returns: 

        """
        # logger.debug('df_races_analytics \t= \n%s', df_races_analytics.to_string(max_rows=40, float_format=lambda x: f"{x:.3f}")) # yapf: disable

        df_races_analytics = df_races_analytics.copy()
        df_races_analytics[Col.PERFORMANCE_RACE_SCRATCH_LOG] = np.log(
            df_races_analytics[Col.PERFORMANCE_RACE_SCRATCH])

        cols = [Col.RACE_NO, Col.ID, Col.PERFORMANCE_RACE_SCRATCH_LOG]
        # Performance results go here:
        df_races = pd.DataFrame(df_races_analytics[cols])
        logger.warning('FIXME: INDEX REMOVAL')
        #df_races = df_races.sort_index(level=Col.RACE_NO)
        df_races = df_races.sort_values(Col.RACE_NO)

        # --------------------------------------------------------------
        # Fleet-relative log performance
        # df_races[Col.PERFORMANCE_RACE_SCRATCH_LOG] = np.log(
        #     df_races[Col.PERFORMANCE_RACE_SCRATCH])
        # mask_valid_performance = ~df_races[Col.NOMINAL_HER]
        # df_P = df_races.loc[mask_valid_performance, Col.LOG_RACE_PERFORMANCE]

        # --------------------------------------------------------------
        # Fit each boat's performance. Results are in extended dataframe
        # with fit parameters and residuals.
        df_races = linear_fit_race_performances(df_races)

        # Compute single series-wide std dev of improvement (on original scale)
        fleet_improvement_std = np.exp(
            df_races[Col.PERFORMANCE_FIT_IMPROVEMENT_PER_RACE_LOG]).std()
        logger.warning('FIXME: Check Log??')
        df_races[Col.PERFORMANCE_FLEET_FIT_IMPROVEMENT_LOG_STD_DEV] = np.exp(
            df_races[Col.PERFORMANCE_FIT_IMPROVEMENT_PER_RACE_LOG]).std()
        # Assign the scalar to all rows
        # df_races[Col.IMPROVEMENT_PER_RACE_STD_DEVN] = improvement_std

        # --------------------------------------------------------------
        # Boat residual variance

        logger.warning('FIXME: INDEX REMOVAL')
        #boat_residual_var = (df_races.groupby(level=Col.ID)[Col.PERFORMANCE_FIT_RESIDUAL_LOG].var(ddof=1))
        boat_residual_var = (df_races.groupby(Col.ID)[Col.PERFORMANCE_FIT_RESIDUAL_LOG].var(ddof=1))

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
        logger.warning('FIXME: INDEX REMOVAL')
        #race_variance = (df_races.groupby(level=Col.RACE_NO)[Col.PERFORMANCE_FIT_RESIDUAL_LOG].var(ddof=1))
        race_variance = (df_races.groupby(Col.RACE_NO)[Col.PERFORMANCE_FIT_RESIDUAL_LOG].var(ddof=1))
        race_randomness = np.sqrt(race_variance)

        logger.warning('FIXME: INDEX REMOVAL')
        #df_races[Col.RACE_RANDOMNESS] = (df_races.index.get_level_values(Col.RACE_NO).map(race_randomness))
        df_races[Col.RACE_RANDOMNESS] = (df_races[Col.RACE_NO].map(race_randomness))
        # --------------------------------------------------------------

        df_races = calc_race_competitor_characteristics(df_races)

        # ==============================================================

        # with pd.option_context("display.max_rows", 10, "display.max_columns", None, "display.width", 0, "display.max_colwidth", None, "display.precision", 3, "display.expand_frame_repr", False): # yapf: disable
        #     logger.debug(f'df_results \t= \n{df_results}')
        # --------------------------------------------------------------
        # Any left over residuals are luck!
        total_var = df_races[Col.PERFORMANCE_RACE_SCRATCH_LOG].var()
        residual_var = df_races[Col.PERFORMANCE_FIT_RESIDUAL_LOG].var()
        skill_fraction = 1 - residual_var / total_var
        logger.warning('FIXME: Implement skill fraction?')
        logger.debug(f'skill_fraction \t= {skill_fraction}') # yapf: disable
        luck_std = np.sqrt(residual_var)

        event_data = {
            Col.PERFORMANCE_FLEET_FIT_IMPROVEMENT_LOG_STD_DEV: fleet_improvement_std,
            Col.PERFORMANCE_FLEET_FIT_LUCK_LOG_STD_DEV: luck_std,
            "skill_fraction": skill_fraction,
            "Mean_race_randomness": race_randomness.mean(),
        } # yapf: disable
        # Long table format levels (Metric) x (Pandas Default, Column="Value"):
        df_fleet_metrics_event = pd.DataFrame.from_dict(
            event_data,
            orient="index",
            columns=["Value"]  # type: ignore 
        )
        df_fleet_metrics_event.index.name = "Metric"
        # --------------------------------------------------------------

        # logger.debug(f"Fleet improvement std = {fleet_improvement_std:.4f}")
        # logger.debug(f"Fleet luck std      = {luck_std:.4f}")
        # logger.debug(f"Skill fraction      = {skill_fraction:.3f}")
        # logger.debug(f"Mean race randomness= {race_randomness.mean():.4f}")

        # ==============================================================
        # Extra data from df_races:
        #
        competitor_cols = [
            Col.RACE_NO,
            Col.ID,
            Col.PERFORMANCE_FIT_INITIAL_CAPABILITY_LOG,
            Col.PERFORMANCE_FIT_IMPROVEMENT_PER_RACE_LOG,
            Col.PERFORMANCE_FIT_RESIDUAL_LOG,
            Col.PERFORMANCE_FIT_RESIDUAL_LOG_RSE,
            Col.PERFORMANCE_FIT_RESIDUAL_LOG_VARIANCE,
            Col.RISK_APPETITE,
        ]
        logger.debug('df _races\t= \n%s', df_races.to_string(max_rows=14, float_format=lambda x: f"{x:.3f}")) # yapf: disable

        logger.warning('FIXME: INDEX REMOVAL')
        #df_competitor_metrics_event = pd.DataFrame(df_races[competitor_cols].groupby(level=Col.ID).first())
        df_competitor_metrics_event = pd.DataFrame(df_races[competitor_cols].groupby(Col.ID).first())
        # Copy these across:
        logger.warning('FIXME: INDEX REMOVAL')
        # df_handicaps = pd.DataFrame(df_races_analytics[[Col.HANDICAP_PRE_SERIES, Col.HANDICAP_POST_SERIES]] #
        #                                                .groupby(level=Col.ID).first())
        df_handicaps = pd.DataFrame(df_races_analytics[[Col.ID, Col.HANDICAP_PRE_SERIES, Col.HANDICAP_POST_SERIES]] #
                                                       .groupby(Col.ID).first())
        logger.warning('FIXME: INDEX REMOVAL FIX JOIN ##########################')
        df_competitor_metrics_event = df_competitor_metrics_event.join(df_handicaps)
        # --------------------------------------------------------------
        race_cols = [
            Col.RACE_NO,
            Col.ID,
            Col.RACE_RANDOMNESS,
            Col.RACE_CHAOS,
            Col.PERFORMANCE_FLEET_RACE,
            # Col.PERFORMANCE_FLEET_SKILL_FACTION,
            # Col.PERFORMANCE_FLEET_FIT_LUCK_LOG_STD_DEV,
        ]
        logger.warning('FIXME: INDEX REMOVAL')

        #df_fleet_metrics_by_race = pd.DataFrame(df_races[race_cols].groupby(level=Col.RACE_NO).first())
        df_fleet_metrics_by_race = pd.DataFrame(df_races[race_cols].groupby(Col.RACE_NO).first())
        # --------------------------------------------------------------
        # with pd.option_context("display.max_rows", 30, "display.max_columns", None, "display.width", 0, "display.max_colwidth", None, "display.precision", 5, "display.expand_frame_repr", False): # yapf: disable
        #     logger.debug(f'df_races \t= \n{df_races}') # yapf: disable
        #     logger.debug(f'df_competitor_metrics_event  \t= \n{df_competitor_metrics_event}') # yapf: disable
        #     logger.debug(f'df_fleet_metrics_event \t= \n{df_fleet_metrics_event}') # yapf: disable
        #     logger.debug(f'df_fleet_metrics_by_race \t= \n{df_fleet_metrics_by_race}') # yapf: disable
        return AnalysisResults(df_fleet_metrics_event=df_fleet_metrics_event, #
                               df_competitor_metrics_event=df_competitor_metrics_event,
                               df_fleet_metrics_by_race=df_fleet_metrics_by_race,)



    def performance_mean_abs_deviation(self, df_race: pd.DataFrame):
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
