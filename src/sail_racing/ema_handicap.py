import logging
import sys
from dataclasses import dataclass, field
from typing import ClassVar

import numpy as np
import pandas as pd
# from pandas.io.pytables import performance_doc
from scipy.stats import hmean

from .columns.canonical import Col
from .columns.semantic import canonical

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

    def calculate_her(self, df_races: pd.DataFrame, n_her_required: int):
        """
        Calculate which races will be Handicap Establishment Races.
        For each boat, these are the first n_her_required races that have valid finishes.
        Updates df_races with extra columns indicating HER status.
        _, n_her_required = self.series.handicap_settings.get_discards_allowed(race_count=len(self.series.df_races))
     
        :param df_races: 
        :param n_her_required: 
        :returns: modified df_races with HERs marked.

        """
        # if self.fleet is not FleetType.HANDICAP:
        #     logger.warning(f'Call to calculate_her() without handicap.')
        #     return
        # _, n_her_required = self.series.handicap_settings.get_discards_allowed(race_count=len(self.series.df_races))
        # logger.debug(f'n_her_required \t= {n_her_required}')

        df_work = df_races.copy()
        # with pd.option_context("display.max_rows", 10, "display.max_columns", None, "display.width", 0, "display.max_colwidth", None, "display.precision", 3, "display.expand_frame_repr", False): # yapf: disable
        #     logger.debug(f'df_work \t= \n{df_work}')
        # logger.debug(f'df_work[Col.VALID).dtype    \t= \n{df_work[canonical(Col.VALID)].dtype}')
        # logger.debug(f'df_work[Col.VALID].head(10) \t= \n{df_work[Col.VALID].head(10)}')
        # Numpy sum won't work on pandas dtype:
        df_work[canonical(Col.VALID)] = df_work[canonical(Col.VALID)].astype(bool)
        df_work["HER_Count"] = df_work.groupby(level=Col.ID)[canonical(Col.VALID)].cumsum() # yapf: disable
        df_work[canonical(
            Col.NOMINAL_HER)] = (df_work[canonical(Col.VALID)] &
                                 (df_work["HER_Count"] <= n_her_required))

        her_counts: pd.Series = pd.Series(
            df_work.groupby(level=Col.ID)[canonical(Col.NOMINAL_HER)].sum())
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
    blend_factor_adjustment: dict = field(init=False)

    BLEND_FACTOR_CONFIDENCES: ClassVar[dict] = {
        "zero": {
            "pattern": [1.0, 0.5, 0.3333, 0.3],
            # "min_HERs": 2,      # FIXME DEPRECATED!! 2026-01-19 08:05
            # "max_HERs": 3, # FIXME DEPRECATED!!2026-01-19 08:05
            "help":
            "Can't count first race.  Depending on series length, try not to count race two either.  Ideally shouldn't count third too.",
        },
        "low": {
            "pattern": [0.5, 0.3333, 0.3],
            # "min_HERs": 1,
            # "max_HERs": 2,
            "help":
            "Can't count first completed race; shouldn't count second either; handicaps are valid from 3rd completed race onward.",
        },
        "medium": {
            "pattern": [0.3333, 0.3],
            # "min_HERs": 1,
            # "max_HERs": 1,
            "help":
            "Can't count first completed race; handicaps are valid from 2nd completed race onward.",
        },
        "high": {
            "pattern": [0.3],
            # "min_HERs": 0,
            # "max_HERs": 0,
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
        We alter the nominal blend factor by this adjustment factor
        except during Handicap Establishment Races.
        The adjustment will differ by this factor if performance has decreased
        vs increasing performance.
        
        If it's a Handicap Establishment Race we enforce this value = 1.0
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
            # Make an is_her array matching new_perf shape:
            is_her = np.full_like(new_perf,
                                  is_handicap_establishment_race,
                                  dtype=bool)
        else:
            is_her = np.asarray(is_handicap_establishment_race, dtype=bool)

        # Start blend adjustment factor with the default: increasing factor
        baf = np.full_like(new_perf,
                           self.blend_factor_adjustment["Increasing"],
                           dtype=float)

        # Apply decreasing factor where new < old
        mask_decreasing = new_perf < old_perf
        baf[mask_decreasing] = self.blend_factor_adjustment["Declining"]

        # If it is a handicap establishment race we don't alter the nominal
        # Blend Factor by multiplying by baf < 1.0.
        baf[is_her] = 1.0  # Overwrite values above.

        # logger.debug(f'baf \t= \n{baf}')
        return baf


#     def confidence_help_UNUSED(self, indent: str = "    "):
#         s = (
#             f"\
# {indent}These values indicate your confidence in the Pre-Series Handicap for each boat.\n\
# {indent}The higher the confidence the fewer 'Handicap Establishment Races' (HERs) required for a given competitor.\n\
# {indent}Confidence: No of HERs\n\
# {indent}High:       {self.BLEND_FACTOR_CONFIDENCES['high']['min_HERs']}..{self.BLEND_FACTOR_CONFIDENCES['high']['max_HERs']} {self.BLEND_FACTOR_CONFIDENCES['high']['help']}\n\
# {indent}Medium:     {self.BLEND_FACTOR_CONFIDENCES['medium']['min_HERs']}..{self.BLEND_FACTOR_CONFIDENCES['medium']['max_HERs']} {self.BLEND_FACTOR_CONFIDENCES['medium']['help']}\n\
# {indent}Low:        {self.BLEND_FACTOR_CONFIDENCES['low']['min_HERs']}..{self.BLEND_FACTOR_CONFIDENCES['low']['max_HERs']}    {self.BLEND_FACTOR_CONFIDENCES['high']['help']}\n\
# {indent}Zero:       {self.BLEND_FACTOR_CONFIDENCES['zero']['min_HERs']}..{self.BLEND_FACTOR_CONFIDENCES['zero']['max_HERs']}    {self.BLEND_FACTOR_CONFIDENCES['high']['help']}\n\
#         "
#         )

#         return s

    def assign_blend_factors(self, df_races: pd.DataFrame):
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
            # self.check_confidence(df_boat, Path("~"), sheetname = "xxx")
            sail_no = self.competitors.loc[boat_id, Col.SAIL_NO]

            # confidence = self.competitors.loc[boat_id, "Pre-Series Handicap Confidence"]
            confidence = self.competitors.loc[
                boat_id,
                canonical(Col.PRE_SERIES_HANDICAP_CONFIDENCE)]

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
                    f"for Sail No \"{sail_no}\", boat_id=\"{boat_id}\""
                ) from exc

            factor_idx = 0
            used_factors: list[float] = []
            nominal_her_flags = []
            # with pd.option_context("display.max_rows", None, "display.max_columns", None, "display.width", 0, "display.max_colwidth", None, "display.precision", 3, "display.expand_frame_repr", False):
            #     logger.debug(f'df_boat \t= \n{df_boat}')
            #     df_boat.info()
            for _, row in df_boat.iterrows():
                if row.get(Col.VALID) == True:
                    if factor_idx < len(blend_factors):
                        used_factors.append(blend_factors[factor_idx])
                        nominal_her_flags.append(
                            True)  # Old technique this is DEPRECATED
                        factor_idx += 1
                    else:
                        used_factors.append(blend_factors[-1])
                        nominal_her_flags.append(
                            False)  # Old technique this is DEPRECATED
                else:  # not a valid race
                    used_factors.append(np.nan)  # must be nan not pd.NA
                    nominal_her_flags.append(False)
                    # her_flags.append(factor_idx < len(blend_factors))
            # --------------------------------------------------------------
            # Update
            df_boat[canonical(Col.NOMINAL_BLEND_FACTOR)] = used_factors
            # Old technique this is DEPRECATED
            # df_boat[canonical(Col.NOMINAL_HER)] = nominal_her_flags
            # logger.debug(f'df_boat \t= \n{df_boat}')
            return df_boat

        # ==============================================================
        # Apply per boat (groupby the ID index level)
        # Sort in place
        df_races.sort_values(Col.RACE_NO, inplace=True)
        # Add these columns for updating by assign_boat_factors()
        # df_races["HER"] = False  # initialise all to False
        df_races["Nominal Blend Factor"] = np.nan
        df_races["Blend Factor"] = np.nan  # actual one used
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
        # For each race:
        for i in range(len(race_numbers)):
            race_n = race_numbers[i]
            # Select boats with valid finish times for this race
            valid_mask = df_races.loc[race_n, Col.VALID]
            ids_valid = df_races.loc[race_n].index[valid_mask]
            ids_invalid = df_races.loc[race_n].index[~valid_mask]
            # --------------------------------------------------------------
            # Calculate corrected elapsed time
            df_races.loc[(race_n, ids_valid), Col.CORRECTED_ELAPSED] = (
                df_races.loc[(race_n, ids_valid), Col.ELAPSED] *
                df_races.loc[(race_n, ids_valid), Col.PRE_RACE_HANDICAP])
            df_races.loc[(
                race_n, ids_invalid
            ), Col.CORRECTED_ELAPSED] = np.nan  # df_races.loc[(race_n, ids_invalid), pd.NA]

            # Harmonic mean of corrected times
            corrected_elapsed = df_races.loc[(race_n, ids_valid),
                                             Col.CORRECTED_ELAPSED].dropna()
            if len(corrected_elapsed) > 0:
                harmonic_mean = hmean(corrected_elapsed)
            else:
                harmonic_mean = np.nan  # float("nan")
            # logger.debug(f'race: {race_n}.  N = {len(corrected_elapsed)}; harmonic_mean \t= {harmonic_mean:6.3f} [s]')
            # df_races[Col.CORRECTED_ELAPSED_HARMONIC_MEAN] = harmonic_mean
            df_races.loc[race_n,
                         Col.CORRECTED_ELAPSED_HARMONIC_MEAN] = harmonic_mean
            # --------------------------------------------------------------
            # Performance
            elapsed = df_races.loc[(race_n, ids_valid), Col.ELAPSED].dropna()
            df_races.loc[(race_n, ids_valid),
                         Col.RACE_PERFORMANCE] = harmonic_mean / elapsed
            df_races.loc[
                (race_n, ids_valid),
                Col.HANDICAP_RACE_PERFORMANCE] = harmonic_mean / corrected_elapsed

            # Blend update
            blend_factor = df_races.loc[(race_n, ids_valid),
                                        canonical(Col.NOMINAL_BLEND_FACTOR)]

            blend_adjustment_factor = self.blend_adjustment_factor_vector(
                df_races.loc[(race_n, ids_valid), Col.RACE_PERFORMANCE],
                df_races.loc[(race_n, ids_valid), Col.PRE_RACE_HANDICAP],
                df_races.loc[(race_n, ids_valid),
                             canonical(Col.NOMINAL_HER)])
            adjusted_blend_factor = blend_adjustment_factor * blend_factor
            df_races.loc[(race_n, ids_valid),
                         "Blend Factor"] = adjusted_blend_factor

            df_races.loc[(race_n, ids_valid), Col.POST_RACE_HANDICAP] = (
                df_races.loc[(race_n, ids_valid), Col.PRE_RACE_HANDICAP] *
                (1 - adjusted_blend_factor) +
                df_races.loc[(race_n, ids_valid), Col.RACE_PERFORMANCE] *  #
                adjusted_blend_factor)
            # For invalid races just copy the pre to the post:
            df_races.loc[(race_n, ids_invalid),
                         Col.POST_RACE_HANDICAP] = df_races.loc[(
                             race_n, ids_invalid), Col.PRE_RACE_HANDICAP]

            # Performance increase
            df_races.loc[(race_n, ids_valid), Col.PERFORMANCE_INCREASE] = (
                df_races.loc[(race_n, ids_valid), Col.POST_RACE_HANDICAP] -
                df_races.loc[(race_n, ids_valid), Col.PRE_RACE_HANDICAP])
            # --------------------------------------------------------------
            # Statistics:
            self.race_statistics(df_races, race_n, ids_valid,
                                 Col.RACE_PERFORMANCE, Col.RACE_PERFORMANCE)
            self.race_statistics(df_races, race_n, ids_valid,
                                 Col.HANDICAP_RACE_PERFORMANCE, Col.HANDICAP_RACE_PERFORMANCE) # yapf: disable
            self.race_statistics(df_races, race_n, ids_valid,
                                 Col.PRE_RACE_HANDICAP, Col.PRE_RACE_HANDICAP)
            self.race_statistics(df_races, race_n, ids_valid,
                                 Col.POST_RACE_HANDICAP, Col.POST_RACE_HANDICAP)

            # subset = df_races.loc[(race_n, ids_valid), Col.RACE_PERFORMANCE]
            # mean = subset.mean() if not subset.empty else np.nan
            # std = subset.std() if not subset.empty else np.nan
            # df_races.loc[(race_n, ids_valid), "Performance Mean"] = mean
            # df_races.loc[(race_n, ids_valid), "Performance Std Devn"] = std
            # #
            # subset = df_races.loc[(race_n, ids_valid), Col.HANDICAP_RACE_PERFORMANCE]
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

                self.carry_forward_by_id(df_races,
                                         race_from=race_n,
                                         race_to=race_next,
                                         src_col=Col.POST_RACE_HANDICAP,
                                         dst_col=Col.PRE_RACE_HANDICAP)

        #
        # --------------------------------------------------------------
        # Create a column with the mean performance absolute deviation
        mpd_per_race = df_races.groupby(level=Col.RACE_NO).apply(
            self.performance_mean_abs_deviation)
        df_races["Performance Mean Abs Devn"] = (
            df_races.index.get_level_values(Col.RACE_NO).map(mpd_per_race))
        # logger.debug(f'df_races.types \t= {df_races.dtypes}') # or omit ["A"]
        # --------------------------------------------------------------
        last_race_no = df_races.index.get_level_values(
            Col.RACE_NO).max()  # last race number
        final_handicaps = df_races.xs(last_race_no,
                                      level=Col.RACE_NO)[Col.POST_RACE_HANDICAP]
        df_competitors[Col.POST_SERIES_HANDICAP] = df_competitors.index.map(
            final_handicaps)  # pyright: ignore
        df_competitors['Handicap Change'] = df_competitors[
            Col.POST_SERIES_HANDICAP] - df_competitors[Col.PRE_SERIES_HANDICAP]
        # --------------------------------------------------------------
        # Fleet Performance Stats
        df_competitors['Pre-Series Handicap Mean'] = df_competitors[
            Col.PRE_SERIES_HANDICAP].mean()
        df_competitors['Pre-Series Handicap Std Devn'] = df_competitors[
            Col.PRE_SERIES_HANDICAP].std()
        df_competitors['Post-Series Handicap Mean'] = df_competitors[
            Col.POST_SERIES_HANDICAP].mean()
        df_competitors['Post-Series Handicap Std Devn'] = df_competitors[
            Col.POST_SERIES_HANDICAP].std()
        return
