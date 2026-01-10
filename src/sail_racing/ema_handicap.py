import logging
import sys
from typing import ClassVar
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
import pandas as pd
# from pandas.io.pytables import performance_doc
from scipy.stats import hmean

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

    def assign_blend_factors(self, df_races: pd.DataFrame):
        raise NotImplementedError(
            f'Subclasses must implement "assign_blend_factors()"')

    def calc_handicap_data(self, df_competitors: pd.DataFrame,
                           df_races: pd.DataFrame):
        raise NotImplementedError(
            f'Subclasses must implement "calc_handicap_data()"')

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
        deviations = df_race["Race Performance"] - df_race["Pre-Race Handicap"]
        mad = deviations.abs().mean()
        # Alternative [more robust in large fleets.]
        #median_residual = deviations.median()
        #mad = (deviations - median_residual).abs().median()
        return mad


@dataclass
class ProgressiveEMAHandicapA(HandicapModel):
    competitors: pd.DataFrame
    blend_factor_adjustment_choice: str  # e.g. "Recommended"
    blend_factor_adjustment: dict = field(init=False)

    BLEND_FACTOR_CONFIDENCES: ClassVar[dict] = {
        "zero": {
            "pattern": [1.0, 0.5, 0.3333, 0.3],
            "min_HERs": 2,
            "max_HERs": 3,
            "help":
            "Can't count first race.  Depending on series length, try not to count race two either.  Ideally shouldn't count third too.",
        },
        "low": {
            "pattern": [0.5, 0.3333, 0.3],
            "min_HERs": 1,
            "max_HERs": 2,
            "help":
            "Can't count first completed race; shouldn't count second either; handicaps are valid from 3rd completed race onward.",
        },
        "medium": {
            "pattern": [0.3333, 0.3],
            "min_HERs": 1,
            "max_HERs": 1,
            "help":
            "Can't count first completed race; handicaps are valid from 2nd completed race onward.",
        },
        "high": {
            "pattern": [0.3],
            "min_HERs": 0,
            "max_HERs": 0,
            "help":
            "No Handicap Establishment Races; handicaps are valid from 1st completed race onward.",
        },
    }                     # yapf: disable
    # --------------------------------------------------------------
    # Multiply blend factor by this factor before applying.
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
        is_handicap_establishment_race: np.ndarray | bool = False
    ) -> np.ndarray:
        """
        Vectorised version of blend_adjustment_factor.

        :param new_performance: array of latest race performances
        :param old_performance: array of previous race performances
        :param is_handicap_establishment_race: array of booleans or single bool
        :returns: array of blend adjustment factors
        """
        # Ensure inputs are arrays
        new_perf = np.asarray(new_performance)
        old_perf = np.asarray(old_performance)
        # Set default if is_handicap_establishment_race is a scalar:
        if isinstance(is_handicap_establishment_race, bool):
            is_her = np.full_like(new_perf,
                                  is_handicap_establishment_race,
                                  dtype=bool)
        else:
            is_her = np.asarray(is_handicap_establishment_race, dtype=bool)

        # Start with default: increasing factor
        baf = np.full_like(new_perf,
                           self.blend_factor_adjustment["Increasing"],
                           dtype=float)

        # Apply decreasing factor where new < old
        mask_decreasing = new_perf < old_perf
        baf[mask_decreasing] = self.blend_factor_adjustment["Declining"]

        # Set factor to 1.0 where handicap establishment race
        baf[is_her] = 1.0

        # logger.debug(f'baf \t= \n{baf}')
        return baf

    def blend_adjustment_factor_OLD(
            self,
            new_performance: float,
            old_performance: float,
            is_handicap_establishment_race: bool = False) -> float:
        """
        Lookup the factor to apply to the blend_factor which may be asymetric based on
        blend_factor_adjustment dictionary.
        This enables asymmetric adjustment of blend factors where a bad result is more likely
        than a good result.
        
        :param new_performance: # latest race performance
        :param old_performance:
        :param is_handicap_establishment_race: if True don't adjust returns 1.0
        :returns: adjusted blend factor = blend_factor * blend_adjustment_factor(...)
        """
        if is_handicap_establishment_race:
            return 1.0  # don't alter blend factor
        if new_performance >= old_performance:
            bf = self.blend_factor_adjustment["increasing"]
        else:
            bf = self.blend_factor_adjustment["decreasing"]
        logger.debug(f'new_performance \t= {new_performance:6.3f} [-]')
        logger.debug(f'old_performance \t= {old_performance:6.3f} [-]')
        logger.debug(f'blend_factor    \t= {bf:6.3f} [-]')
        return bf

    def confidence_help_UNUSED(self, indent: str = "    "):
        s = f"\
{indent}These values indicate your confidence in the Pre-Series Handicap for each boat.\n\
{indent}The higher the confidence the fewer 'Handicap Establishment Races' (HERs) required for a given competitor.\n\
{indent}Confidence: No of HERs\n\
{indent}High:       {self.BLEND_FACTOR_CONFIDENCES['high']['min_HERs']}..{self.BLEND_FACTOR_CONFIDENCES['high']['max_HERs']} {self.BLEND_FACTOR_CONFIDENCES['high']['help']}\n\
{indent}Medium:     {self.BLEND_FACTOR_CONFIDENCES['medium']['min_HERs']}..{self.BLEND_FACTOR_CONFIDENCES['medium']['max_HERs']} {self.BLEND_FACTOR_CONFIDENCES['medium']['help']}\n\
{indent}Low:        {self.BLEND_FACTOR_CONFIDENCES['low']['min_HERs']}..{self.BLEND_FACTOR_CONFIDENCES['low']['max_HERs']}    {self.BLEND_FACTOR_CONFIDENCES['high']['help']}\n\
{indent}Zero:       {self.BLEND_FACTOR_CONFIDENCES['zero']['min_HERs']}..{self.BLEND_FACTOR_CONFIDENCES['zero']['max_HERs']}    {self.BLEND_FACTOR_CONFIDENCES['high']['help']}\n\
        "

        return s

    def check_confidence_OLD(self,
                             df: pd.DataFrame,
                             filename: Path,
                             sheetname: str = ""):
        """Check expected headers are valid
        FIXME: Values already get parsed by reader and converted.

        :param df: 
        :param valid_headers: valid headers
        :returns: True if all OK, else False.
        """
        expected_values = self.BLEND_FACTOR_CONFIDENCES.keys()
        # Compute issues
        logger.warning(
            'FIXME: Values already get parsed by reader and converted.  Check if needed!!!!'
        )
        logger.debug(f'expected_values \t= \n{expected_values}')
        logger.debug(
            f'df["Pre-Series Handicap Confidence"] \t= \n{df["Pre-Series Handicap Confidence"]}'
        )
        missing_values = [
            h for h in expected_values
            if h not in df["Pre-Series Handicap Confidence"]
        ]
        unexpected_values = [
            h for h in df["Pre-Series Handicap Confidence"]
            if h not in expected_values
        ]
        # Report
        source = ""
        if filename:
            source += f" in file \"{filename}\""
        if sheetname:
            source += f", in sheet \"{sheetname}\""
        if missing_values or unexpected_values:
            s = "⚠️ Pre-Series Handicap Confidence issues found"
            logger.error(f'\n{s}{source}:')
            if missing_values:
                print("  Missing expected confidence values:", missing_values)
            if unexpected_values:
                print("  Unexpected or misspelt confidence values:",
                      unexpected_values)
            print("Note:\n" + self.confidence_help())
            logger.debug(f'I read this: \n{df.to_string(index=False)}')
            # raise ValueError(f'Bad or missing header!')
            exit(1)
        else:
            print(f"✅ All headers are valid{source}!")
        return bool(missing_values)

    def assign_blend_factors(self, df_races: pd.DataFrame):
        """
        Assign blend factors and HER flags to all boats in a MultiIndex df_races.
        Assumes 'ID' is in the index and 'Race No' is a column.
        Usage:
        df_races.update(df_races.groupby(level="ID", group_keys=False).apply(assign_boat_factors))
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
            boat_id = df_boat.name  # this is the ID when using groupby(level="ID")
            # self.check_confidence(df_boat, Path("~"), sheetname = "xxx")

            confidence = self.competitors.loc[boat_id,
                                              "Pre-Series Handicap Confidence"]
            if isinstance(confidence, pd.Series):
                confidence = confidence.iloc[0]
            # logger.debug(f'confidence  \t= "{confidence }"')
            confidence = confidence.strip().lower()
            if confidence == "Unknown":
                sail_no = self.competitors.loc[boat_id, "Sail No"]
                if isinstance(sail_no, pd.Series):
                    sail_no = sail_no.iloc[0]
                logger.error(
                    f'\n⚠️ Missing confidence for Sail No "{sail_no}"')
                confidence = "zero"
            # Get dictionary of blend factors matching confidence:
            blend_factors = self.BLEND_FACTOR_CONFIDENCES[confidence][
                "pattern"]

            factor_idx = 0
            used_factors: list[float] = []
            her_flags = []
            # with pd.option_context("display.max_rows", None, "display.max_columns", None, "display.width", 0, "display.max_colwidth", None, "display.precision", 3, "display.expand_frame_repr", False):
            #     logger.debug(f'df_boat \t= \n{df_boat}')
            #     df_boat.info()
            for _, row in df_boat.iterrows():
                if row.get("Valid") == True:
                    if factor_idx < len(blend_factors):
                        used_factors.append(blend_factors[factor_idx])
                        her_flags.append(True)
                        factor_idx += 1
                    else:
                        used_factors.append(blend_factors[-1])
                        her_flags.append(False)
                else:  # not a valid race
                    used_factors.append(np.nan)  # must be nan not pd.NA
                    her_flags.append(False)
                    # her_flags.append(factor_idx < len(blend_factors))
            # Update
            df_boat["Nominal Blend Factor"] = used_factors
            df_boat["HER"] = her_flags
            # logger.debug(f'df_boat \t= \n{df_boat}')
            return df_boat

        # ==============================================================
        # Apply per boat (groupby the ID index level)
        # Sort in place
        df_races.sort_values("Race No", inplace=True)
        # Add these columns for updating by assign_boat_factors()
        df_races["HER"] = False  # initialise all to False
        df_races["Nominal Blend Factor"] = np.nan
        df_races["Blend Factor"] = np.nan  # actual one used
        df_races.update(
            df_races.groupby(level="ID",
                             group_keys=False).apply(assign_boat_factors))
        # --------------------------------------------------------------
        # with pd.option_context("display.max_rows", None, "display.max_columns", None, "display.width", 0, "display.max_colwidth", None, "display.precision", 3, "display.expand_frame_repr", False): # yapf: disable
        #     logger.debug(f'df_races for export \t= \n{df_races}')
        return df_races

    def calc_handicap_data(self, df_competitors: pd.DataFrame,
                           df_races: pd.DataFrame):
        """Calcs each boat's handicap results and new handicaps.
        The Race No index must be an integer 1..NoOfRaces.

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
        df_races.loc[(race_no, ids_race1), "Pre-Race Handicap"] = (
            df_competitors.reindex(ids_race1)["Pre-Series Handicap"].values)
        # Make sure the races are in numeric order
        race_numbers = sorted(
            df_races.index.get_level_values("Race No").unique())
        # --------------------------------------------------------------
        # with pd.option_context("display.max_rows", None, "display.max_columns", None, "display.width", 0, "display.max_colwidth", None, "display.precision", 3, "display.expand_frame_repr", False):
        #     logger.debug(f'df_races \t= \n{df_races}')
        # --------------------------------------------------------------
        # For each race:
        for i in range(len(race_numbers)):
            race_n = race_numbers[i]
            # Select boats with valid finish times for this race
            valid_mask = df_races.loc[race_n, "Valid"]
            ids_valid = df_races.loc[race_n].index[valid_mask]
            ids_invalid = df_races.loc[race_n].index[~valid_mask]
            # --------------------------------------------------------------
            # Calculate corrected elapsed time
            df_races.loc[(race_n, ids_valid), "Corrected Elapsed"] = (
                df_races.loc[(race_n, ids_valid), "Elapsed"] *
                df_races.loc[(race_n, ids_valid), "Pre-Race Handicap"])
            df_races.loc[(
                race_n, ids_invalid
            ), "Corrected Elapsed"] = np.nan  # df_races.loc[(race_n, ids_invalid), pd.NA]

            # Harmonic mean of corrected times
            corrected_elapsed = df_races.loc[(race_n, ids_valid),
                                             "Corrected Elapsed"].dropna()
            if len(corrected_elapsed) > 0:
                harmonic_mean = hmean(corrected_elapsed)
            else:
                harmonic_mean = np.nan  # float("nan")
            # logger.debug(f'race: {race_n}.  N = {len(corrected_elapsed)}; harmonic_mean \t= {harmonic_mean:6.3f} [s]')
            # df_races["Corrected Elapsed Harmonic Mean"] = harmonic_mean
            df_races.loc[race_n,
                         "Corrected Elapsed Harmonic Mean"] = harmonic_mean
            # --------------------------------------------------------------
            # Performance
            elapsed = df_races.loc[(race_n, ids_valid), "Elapsed"].dropna()
            df_races.loc[(race_n, ids_valid),
                         "Race Performance"] = harmonic_mean / elapsed
            df_races.loc[
                (race_n, ids_valid),
                "Handicap Performance"] = harmonic_mean / corrected_elapsed

            # Blend update
            blend_factor = df_races.loc[(race_n, ids_valid),
                                        "Nominal Blend Factor"]
            blend_adjustment_factor = self.blend_adjustment_factor_vector(
                df_races.loc[(race_n, ids_valid), "Race Performance"],
                df_races.loc[(race_n, ids_valid), "Pre-Race Handicap"],
                df_races.loc[(race_n, ids_valid), "HER"])
            adjusted_blend_factor = blend_adjustment_factor * blend_factor
            df_races.loc[(race_n, ids_valid),
                         "Blend Factor"] = adjusted_blend_factor

            df_races.loc[(race_n, ids_valid), "Post-Race Handicap"] = (
                df_races.loc[(race_n, ids_valid), "Pre-Race Handicap"] *
                (1 - adjusted_blend_factor) +
                df_races.loc[(race_n, ids_valid), "Race Performance"] *  #
                adjusted_blend_factor)
            # For invalid races just copy the pre to the post:
            df_races.loc[(race_n, ids_invalid),
                         "Post-Race Handicap"] = df_races.loc[(
                             race_n, ids_invalid), "Pre-Race Handicap"]

            # Performance increase
            df_races.loc[(race_n, ids_valid), "Performance Increase"] = (
                df_races.loc[(race_n, ids_valid), "Post-Race Handicap"] -
                df_races.loc[(race_n, ids_valid), "Pre-Race Handicap"])
            # --------------------------------------------------------------
            # Statistics:
            self.race_statistics(df_races, race_n, ids_valid,
                                 "Race Performance", "Race Performance")
            self.race_statistics(df_races, race_n, ids_valid,
                                 "Handicap Performance", "Handicap Performance") # yapf: disable
            self.race_statistics(df_races, race_n, ids_valid,
                                 "Pre-Race Handicap", "Pre-Race Handicap")
            self.race_statistics(df_races, race_n, ids_valid,
                                 "Post-Race Handicap", "Post-Race Handicap")

            # subset = df_races.loc[(race_n, ids_valid), "Race Performance"]
            # mean = subset.mean() if not subset.empty else np.nan
            # std = subset.std() if not subset.empty else np.nan
            # df_races.loc[(race_n, ids_valid), "Performance Mean"] = mean
            # df_races.loc[(race_n, ids_valid), "Performance Std Devn"] = std
            # #
            # subset = df_races.loc[(race_n, ids_valid), "Handicap Performance"]
            # mean = subset.mean() if not subset.empty else np.nan
            # std = subset.std() if not subset.empty else np.nan
            # df_races.loc[(race_n, ids_valid),
            #              "Handicap Performance Mean"] = mean
            # df_races.loc[(race_n, ids_valid),
            #              "Handicap Performance Std Devn"] = std
            # --------------------------------------------------------------

            if i < len(race_numbers) - 1:
                # Carry forward Post → next Pre
                race_next = race_numbers[i + 1]
                df_races.loc[(race_next, slice(None)), "Pre-Race Handicap"] = \
                    df_races.loc[(race_n, slice(None)), "Post-Race Handicap"].values
        # with pd.option_context("display.max_rows", None, "display.max_columns", None, "display.width", 0, "display.max_colwidth", None, "display.precision", 2,
        #                        "display.expand_frame_repr", False):
        #     logger.debug(f'df_races \t= \n{df_races}')

        #
        # --------------------------------------------------------------
        # Create a column with the mean performance absolute deviation
        mpd_per_race = df_races.groupby(level="Race No").apply(
            self.performance_mean_abs_deviation)
        df_races["Performance Mean Abs Devn"] = (
            df_races.index.get_level_values("Race No").map(mpd_per_race))
        # logger.debug(f'df_races.types \t= {df_races.dtypes}') # or omit ["A"]
        # --------------------------------------------------------------
        last_race_no = df_races.index.get_level_values(
            'Race No').max()  # last race number
        final_handicaps = df_races.xs(last_race_no,
                                      level='Race No')['Post-Race Handicap']
        df_competitors['Post-Series Handicap'] = df_competitors.index.map(
            final_handicaps)  # pyright: ignore
        df_competitors['Handicap Change'] = df_competitors[
            'Post-Series Handicap'] - df_competitors['Pre-Series Handicap']
        # --------------------------------------------------------------
        # Fleet Performance Stats
        df_competitors['Pre-Series Handicap Mean'] = df_competitors[
            'Pre-Series Handicap'].mean()
        df_competitors['Pre-Series Handicap Std Devn'] = df_competitors[
            'Pre-Series Handicap'].std()
        df_competitors['Post-Series Handicap Mean'] = df_competitors[
            'Post-Series Handicap'].mean()
        df_competitors['Post-Series Handicap Std Devn'] = df_competitors[
            'Post-Series Handicap'].std()
        return
