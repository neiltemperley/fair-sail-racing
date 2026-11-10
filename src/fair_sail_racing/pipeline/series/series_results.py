# Copyright (c) 2025-2026 Neil Temperley
# SPDX-License-Identifier: MIT
# See the LICENSE file in the project root for full license text.
# https://github.com/neiltemperley/fair-sail-racing

"""Series scoring results including progressive scoring."""
import logging
import sys
from dataclasses import dataclass, field

import pandas as pd
from fair_sail_racing.schema import Col
from fair_sail_racing.utils import FleetType

from ..analysis.analysis_results import AnalysisResults

# ##############################################################
logger = logging.getLogger(__name__)
handler = logging.StreamHandler(sys.stdout)
formatter_str: str = '%(levelname)-8s:%(filename)-15s:%(lineno)4d: %(funcName)-12s: %(message)s'
formatter = logging.Formatter(formatter_str)
handler.setFormatter(formatter)
logger.addHandler(handler)
logger.setLevel(logging.DEBUG)  # DEBUG, INFO, WARNING, ERROR
# ##############################################################


@dataclass(frozen=True)
class ProgressiveScoreStep:
    """
    Progressive result after n races.
    """
    fleet: FleetType  # indicates scratch or handicap data
    n_races: int  # no. of races scored

    # Series points and ranks (gross and net) with tie-break data:
    df_series_scores: pd.DataFrame  # progressive aggregated for n_races

    # FIXME: 2026-09-06 09:13 The team version may be deceptive.  That is team column data only relevant to the fleet divisions!!!...
    # FIXME: 2026-09-06 09:13 Maybe put NAs in data???
    df_races_scored: pd.DataFrame

    def __str__(self):
        s = f"Class: {self.__class__.__name__} >>>>\n"
        s += f"fleet     \t= {self.fleet}\n"
        s += f"n_races   \t= {self.n_races}\n"
        s += ("df_scores \t=\n" +       self.df_series_scores.to_string(max_rows=8,  max_colwidth=None, float_format=lambda x: f"{x:.3f}") + "\n") # yapf: disable
        s += ("df_races_scored \t=\n" + self.df_races_scored.to_string(max_rows=50, max_colwidth=None, float_format=lambda x: f"{x:.3f}") + "\n") # yapf: disable
        # s += ("df_team_races_scored \t=\n" + self.df_team_races_scored.to_string(max_rows=8, float_format=lambda x: f"{x:.3f}") + "\n") # yapf: disable
        return s

@dataclass(frozen=True)
class ProgressiveDivisionScoreStep(ProgressiveScoreStep):
    """
    Progressive result after n races.
    """

@dataclass(frozen=True)
class ProgressiveTeamScoreStep(ProgressiveScoreStep):
    """
    Progressive result after n races.
    """


@dataclass
class ScoreResults:
    """
    All progressive scratch OR handicap score results including final result.
    Only use this for display data.
    """
    fleet: FleetType  # indicates scratch or handicap data
    #
    _steps: dict[int, ProgressiveScoreStep] = field(
        default_factory=dict)  # progressive score steps.

    def __repr__(self):
        s = f"Class: {self.__class__.__name__} >>>>\n"
        s += f"fleet \t= {self.fleet}\n"
        for step, value in self._steps.items():
            s += f"  {step}: {value}\n"
        return s

    @property
    def df_all_progressive_scores(self):
        """Create a long dataframe showing progress across all races.

        :returns: long version of all df_scores concatenated

        """
        if not self._steps:
            raise RuntimeError(
                "Progressive scores have not been computed yet!")

        df_all_progress_scores = pd.concat([
            pss.df_series_scores.assign(race_count=k)
            for k, pss in self._steps.items()
        ], ignore_index=True)
        df_all_progress_scores = (df_all_progress_scores.rename(
            columns={"race_count": Col.RACE_COUNT}))
        # Move column to front:
        df_all_progress_scores.insert(
            0, Col.RACE_COUNT, df_all_progress_scores.pop(Col.RACE_COUNT))
        logger.debug('df_all_progress_scores \t= \n%s', df_all_progress_scores.to_string(max_rows=14, float_format=lambda x: f"{x:.3f}")) # yapf: disable
        return df_all_progress_scores

    def add(self, step: ProgressiveScoreStep) -> None:
        if step.fleet != self.fleet:
            raise ValueError(f"Fleet mismatch: {step.fleet} != {self.fleet}!")

        if step.n_races in self._steps:
            raise ValueError(f"Step for {step.n_races} already exists")

        self._steps[step.n_races] = step

    def get(self, n_races: int) -> ProgressiveScoreStep:
        return self._steps[n_races]

    @property
    def final(self) -> ProgressiveScoreStep:
        if not self._steps:
            raise ValueError("No score steps available!")
        return self._steps[max(self._steps)]

    def all_steps(self) -> list:
        return [self._steps[n] for n in sorted(self._steps)]


@dataclass
class SeriesResults:
    """
    Contains all series results including progressive scores.
    Usage: final_scratch = seriesresults.scratch.final()
    """
    scratch: ScoreResults
    handicap: ScoreResults
    # analysis: AnalysisResults
    # df_competitor_stats_event: pd.DataFrame # type: ignore # Index level (Col.ID) x (Pandas Default)
    # df_fleet_stats_by_race: pd.DataFrame  # type: ignore # Index level (Col.RACE_NO) x (Pandas Default)

@dataclass
class SeriesDivisionResults(SeriesResults):
    """
    Contains all series results including progressive scores for divisions
    including whole of fleet.
    Also includes analytics.
    Usage: final_scratch = seriesresults.scratch.final()
    """
    # scratch: ScoreResults
    # handicap: ScoreResults
    analysis: AnalysisResults
    df_event_stats_by_competitor: pd.DataFrame # type: ignore # Index level (Col.ID) x (Pandas Default)
    df_fleet_stats_by_race: pd.DataFrame  # type: ignore # Index level (Col.RACE_NO) x (Pandas Default)


@dataclass
class SeriesTeamResults(SeriesResults):
    """
    Contains all series results including progressive scores for teams.
    """
    # End-of-series team result:
    df_scratch_eos: pd.DataFrame
    df_handicap_eos: pd.DataFrame

    # ##############################################################
    # KEEP. UNCOMMENT FOR DEBUGGING!
    # ==============================================================
    # def __setattr__(self, name, value):
    #     """Called automatically by python. Comment out when not needed.
    #     :param name: Attribute name
    #     :param value: Attribute value
    #     """
    #     ignore = {"scratch", "handicap", "analysis"} # use set{} for speed
    #     if name not in ignore:
    #         with pd.option_context("display.max_rows", 10, "display.max_columns", None, "display.width", 0, "display.max_colwidth", None, "display.precision", 4, "display.expand_frame_repr", False): # yapf: disable
    #             logger.debug(f'SETTING: {name} \t= \n{value}') # yapf: disable
    #             # logger.debug(f'{name} = {type(value)}') # yapf: disable
    #     super().__setattr__(name, value) # set it
    # ##############################################################
