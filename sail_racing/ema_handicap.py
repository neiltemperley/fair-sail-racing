import logging
import sys
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
import pandas as pd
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
class ProgressiveEMAHandicapA:
    competitors: pd.DataFrame
    blend_factor_confidence: dict = field(init=False)

    def __post_init__(self):
        # Confidence patterns
        self.blend_factor_confidence = {
            "zero": {
                "pattern": [1.0, 0.5, 0.3333, 0.3],
                "min_HERs": 2,
                "max_HERs": 3,
                "help": "Can't count first race.  Depending on series length, try not to count race two either.  Ideally shouldn't count third too.",
            },
            "medium": {
                "pattern": [0.5, 0.3333, 0.3],
                "min_HERs": 1,
                "max_HERs": 2,
                "help": "Can't count first, shouldn't count second too; handicaps are valid for race 3 onward.",
            },
            "high": {
                "pattern": [0.3333, 0.3],
                "min_HERs": 1,
                "max_HERs": 1,
                "help": "Can't count first race; handicaps are valid for race 2 onward.",
            },
            "very": {
                "pattern": [0.3],
                "min_HERs": 0,
                "max_HERs": 0,
                "help": "No Handicap Establishment Races; handicaps are valid from race one onward.",
            },
        }

    def confidence_help(self, indent: str = "    "):
        s = f"\
{indent}These values indicate your confidence in the Pre-Series Handicap for each boat.\n\
{indent}The higher the confidence the fewer 'Handicap Establishment Races' (HERs) required for a given competitor.\n\
{indent}Confidence: No of HERs\n\
{indent}Very:       {self.blend_factor_confidence['very']['min_HERs']}    {self.blend_factor_confidence['very']['help']}\n\
{indent}High:       {self.blend_factor_confidence['high']['min_HERs']}    {self.blend_factor_confidence['high']['help']}\n\
{indent}Medium:     {self.blend_factor_confidence['medium']['min_HERs']}..{self.blend_factor_confidence['medium']['max_HERs']}    {self.blend_factor_confidence['high']['help']}\n\
{indent}Low:        {self.blend_factor_confidence['low']['min_HERs']}..{self.blend_factor_confidence['low']['max_HERs']}    {self.blend_factor_confidence['high']['help']}\n\
{indent}Zero:       {self.blend_factor_confidence['zero']['min_HERs']}..{self.blend_factor_confidence['zero']['max_HERs']}    {self.blend_factor_confidence['high']['help']}\n\
        "

        return s

    def check_confidence(self, df: pd.DataFrame, filename: Path, sheetname: str = ""):
        """Check expected headers are valid

        :param df: 
        :param valid_headers: valid headers
        :returns: True if all OK, else False.
        """
        expected_values = self.blend_factor_confidence.keys()
        # Compute issues
        missing_values = [h for h in expected_values if h not in df["Handicap Confidence"]]
        unexpected_values = [h for h in df["Handicap Confidence"] if h not in expected_values]
        # Report
        source = ""
        if filename:
            source += f" in file '{filename}'"
        if sheetname:
            source += f", in sheet '{sheetname}'"
        if missing_values or unexpected_values:
            s = "⚠️ Handicap Confidence issues found"
            logger.error(f'\n{s}{source}:')
            if missing_values:
                print("  Missing expected confidence values:", missing_values)
            if unexpected_values:
                print("  Unexpected or misspelt confidence values:", unexpected_values)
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
        """

        def assign_boat_factors(df_boat):
            # df_boat is all rows for one boat
            boat_id = df_boat.name  # this is the ID when using groupby(level="ID")

            confidence = self.competitors.loc[boat_id, "Handicap Confidence"]
            if isinstance(confidence, pd.Series):
                confidence = confidence.iloc[0]
            confidence = confidence.strip().lower()
            if confidence == "unknown":
                sail_no = self.competitors.loc[boat_id, "Sail No"]
                if isinstance(sail_no, pd.Series):
                    sail_no = sail_no.iloc[0]
                logger.error(f'Missing confidence for Sail No "{sail_no}"')
                confidence = "zero"

            blend_factors = self.blend_factor_confidence[confidence]["pattern"]

            factor_idx = 0
            used_factors = []
            her_flags = []

            for _, row in df_boat.iterrows():
                if row.get("Valid") == True:
                    if factor_idx < len(blend_factors):
                        used_factors.append(blend_factors[factor_idx])
                        her_flags.append(True)
                        factor_idx += 1
                    else:
                        used_factors.append(blend_factors[-1])
                        her_flags.append(False)
                else:
                    used_factors.append(np.nan)
                    her_flags.append(False)

            df_boat["Blend Factor"] = used_factors
            df_boat["HER"] = her_flags
            # logger.debug(f'df_boat \t= \n{df_boat}')
            return df_boat

        # Apply per boat (groupby the ID index level)
        # df_races = df_races.sort_values("Race No")
        # df_races = df_races.groupby(level="ID", group_keys=False).apply(assign_boat_factors)
        # Sort in place
        df_races.sort_values("Race No", inplace=True)
        # Apply per boat and assign directly to the same df_races
        df_races.update(df_races.groupby(level="ID", group_keys=False).apply(assign_boat_factors))
        return df_races

    def assign_blend_factorsOLD(self, df_races: pd.DataFrame):
        """
        #combined = combined.groupby("ID").apply(assign_blend_factors).reset_index(drop=True)

        """
        df_races = df_races.sort_values("Race No")  # .copy()
        # Get the first boat_id from the index
        boat_id = df_races.index.get_level_values("ID")[0]
        # boat_id = df_races.iloc[0]["ID"]
        # Access the "Handicap Confidence" for this boat_id directly via the index
        confidence = self.competitors.loc[boat_id, "Handicap Confidence"]
        # confidence = self.competitors.loc[self.competitors["ID"] == boat_id, "Handicap Confidence"].iloc[0]
        confidence = confidence.strip().lower()
        if confidence == "unknown":
            logger.error(f'Missing confidence for Sail No "{self.competitors.loc[self.competitors["ID"] == boat_id, "Sail No"].iloc[0]}"')
            confidence = "zero"
        blend_factors = self.blend_factor_confidence[confidence]["pattern"]
        # factors = factors_dict.get(boat_id, [])

        factor_idx = 0
        used_factors = []
        her_flags = []
        for _, row in df_races.iterrows():
            if row.get("Valid") == True:
                if factor_idx < len(blend_factors):
                    used_factors.append(blend_factors[factor_idx])
                    her_flags.append(True)  # still in HER period
                    factor_idx += 1
                else:
                    used_factors.append(blend_factors[-1])  # last factor
                    her_flags.append(False)  # blend list exhausted
            else:
                # No valid time, keep NaN
                used_factors.append(np.nan)
                her_flags.append(False)  # blend list exhausted

        df_races["Blend Factor"] = used_factors
        df_races["HER"] = her_flags
        # logger.debug(f'df_boat \t= \n{df_boat}')
        return df_races

    # def select_blend_factors(self, df_boat: pd.DataFrame, confidence: str = "zero"):
    #     """Modifies a single boat's dataframe in place with blend factors to its races."""
    #     # Define non-finish codes
    #     # non_finish = {"DNS", "DNF", "OCS", "RET", "BFD", "UFD", "DSQ"}
    #     # Replace non-finishes with NaN and drop them for handicap calc
    #     df_boat["ValidElapsed"] = pd.to_numeric(df_boat["ElapsedTime"], errors="coerce")
    #     df_valid = df_boat.dropna(subset=["ValidElapsed"]).reset_index(drop=True)
    #     blend_pattern = self.blend_factor_confidence[confidence]
    #     logger.debug(f'df_valid \t= \n{df_valid}')

    #     # Apply progressive EMA
    #     ema_values = []
    #     blend_values = []
    #     is_valid_handicap: list[bool] = []
    #     ema = None
    #     for i, r in enumerate(df_valid["ValidElapsed"]):
    #         if i < len(blend_pattern):
    #             alpha = blend_pattern[i]
    #             is_valid_handicap.append(False)
    #         else:
    #             alpha = blend_pattern[-1]  # stick with last blend value
    #             is_valid_handicap.append(True)

    #         if ema is None:
    #             ema = r
    #         else:
    #             ema = alpha * r + (1 - alpha) * ema

    #         ema_values.append(ema)
    #         blend_values.append(alpha)

    #     df_valid["BlendFactor"] = blend_values
    #     df_valid["EMA_Handicap"] = ema_values
    #     df_valid["ValidHandicap"] = is_valid_handicap

    #     # Merge back with original
    #     df_boat = df_boat.merge(df_valid[["Race No", "BlendFactor", "ValidHandicap"]], on="Race", how="left")
    #     return

    def calc_handicap_data(self, df_competitors: pd.DataFrame, df_races: pd.DataFrame):
        """Calcs each boat's handicap results and new handicaps.

        :param df_competitors: 
        :param df_races: flat dataframe of all races.

        """
        # --------------------------------------------------------------

        race_no = 1
        # Get all IDs from race 1
        ids_race1 = df_races.loc[race_no].index
        # Reindex will put NaNs if indexes are missing.
        df_races.loc[(race_no, ids_race1), "Pre-Race Handicap"] = (df_competitors.reindex(ids_race1)["Pre-Series Handicap"].values)
        # Make sure the races are in numeric order
        race_numbers = sorted(df_races.index.get_level_values("Race No").unique())
        # logger.debug(f'df_races \t= \n{df_races}')
        for i in range(len(race_numbers)):
            race_n = race_numbers[i]
            # Select valid boats for this race
            valid_mask = df_races.loc[race_n, "Valid"]
            ids_valid = df_races.loc[race_n].index[valid_mask]
            ids_invalid = df_races.loc[race_n].index[~valid_mask]

            # Calculate corrected elapsed time
            df_races.loc[(race_n, ids_valid),
                         "Corrected Elapsed"] = (df_races.loc[(race_n, ids_valid), "Elapsed"] * df_races.loc[(race_n, ids_valid), "Pre-Race Handicap"])
            df_races.loc[(race_n, ids_invalid), "Corrected Elapsed"] = df_races.loc[(race_n, ids_invalid), "Status"]

            # Harmonic mean of corrected times
            values = df_races.loc[(race_n, ids_valid), "Corrected Elapsed"].dropna()
            if len(values) > 0:
                harmonic_mean = hmean(values)
            else:
                harmonic_mean = float("nan")
            logger.debug(f'harmonic_mean \t= {harmonic_mean:6.3f} [s]')

            # Performance
            df_races.loc[(race_n, ids_valid), "Race Performance"] = (harmonic_mean / df_races.loc[(race_n, ids_valid), "Elapsed"])

            # Blend update
            # logger.warning('FIXME: Hardwire!')
            # df_races.loc[(race_n, slice(None)), "Blend Factor"] = 0.3
            blend_factor = df_races.loc[(race_n, ids_valid), "Blend Factor"]
            df_races.loc[(race_n, ids_valid), "Post-Race Handicap"] = (df_races.loc[(race_n, ids_valid), "Pre-Race Handicap"] * (1 - blend_factor) +
                                                                       df_races.loc[(race_n, ids_valid), "Race Performance"] * blend_factor)
            # For invalid races just copy the pre to the post:
            df_races.loc[(race_n, ids_invalid), "Post-Race Handicap"] = df_races.loc[(race_n, ids_invalid), "Pre-Race Handicap"]

            # Performance increase
            df_races.loc[(race_n, ids_valid), "Performance Increase"] = (df_races.loc[(race_n, ids_valid), "Post-Race Handicap"] -
                                                                         df_races.loc[(race_n, ids_valid), "Pre-Race Handicap"])
            if i < len(race_numbers) - 1:
                # Carry forward Post → next Pre
                race_next = race_numbers[i + 1]
                df_races.loc[(race_next, slice(None)), "Pre-Race Handicap"] = \
                    df_races.loc[(race_n, slice(None)), "Post-Race Handicap"].values
        # with pd.option_context("display.max_rows", None, "display.max_columns", None, "display.width", 0, "display.max_colwidth", None, "display.precision", 2,
        #                        "display.expand_frame_repr", False):
        #     logger.debug(f'df_races \t= \n{df_races}')
        return

    # def calc_handicap_dataRACESBASED(self, df_competitors: pd.DataFrame, races: dict = {}):
    #     """Calcs each boat's handicap results and new handicaps.
    #     """

    #     # --------------------------------------------------------------
    #     # Copy Pre-Series Handicap into Race 1 Pre-Race Handicap:
    #     race1_no = min(races.keys())  # first race
    #     races[race1_no] = races[race1_no].merge(df_competitors[["Sail No Norm", "Pre-Series Handicap"]], on="Sail No Norm", how="left")
    #     races[race1_no].rename(columns={"Pre-Series Handicap": "Pre-Race Handicap"}, inplace=True)
    #     # --------------------------------------------------------------

    #     for race_no, df in races.items():
    #         valid_mask = df["Status"].isin({"OK", "Finished"})
    #         df.loc[valid_mask, "Corrected Elapsed Time"] = df.loc[valid_mask, "Elapsed"] * df.loc[valid_mask, "Pre-Race Handicap"]
    #         blend_factor = df.loc[valid_mask, "Blend Factor"]
    #         df.loc[valid_mask, "Post-Race Handicap"] = (df.loc[valid_mask, "Pre-Race Handicap"] * (1 - blend_factor) +
    #                                                     df.loc[valid_mask, "Race Performance"] * blend_factor)
    #         df.loc[valid_mask, "Performance Increase"] = (df.loc[valid_mask, "Post-Race Handicap"] - df.loc[valid_mask, "Pre-Race Handicap"])

    #         df.loc[~valid_mask, "Post-Race Handicap"] = df.loc[~valid_mask, "Pre-Race Handicap"]  # no change on invalid values.
