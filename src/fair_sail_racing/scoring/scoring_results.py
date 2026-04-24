"""Series scoring including progressive scoring."""
# from __future__ import annotations

import logging
import sys
from dataclasses import dataclass, field

import pandas as pd
from ..races.races_data import RaceResults
from ..utils import FleetType

from ..columns.canonical import Col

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
    # Points and ranks (gross and net) with tie-break data:
    df_scores: pd.DataFrame  # progressive aggregated for n_races
    # df_races( with divisions) with discard annotations added for n_races:
    df_races_scored: pd.DataFrame
    # df_discards: pd.DataFrame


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

    @property
    def df_all_progressive_scores(self):
        """Create a long dataframe showing progress across all races.

        :returns: long version of all df_scores concatenated

        """
        if not self._steps:
            raise RuntimeError(
                "Progressive scores have not been computed yet!")

        df_all_progress_scores = pd.concat([
            pss.df_scores.assign(race_count=k)
            for k, pss in self._steps.items()
        ],
                                           ignore_index=True)
        df_all_progress_scores = (df_all_progress_scores.rename(
            columns={"race_count": Col.RACE_COUNT}))
        # Move
        df_all_progress_scores.insert(
            0, Col.RACE_COUNT, df_all_progress_scores.pop(Col.RACE_COUNT))

        # with pd.option_context("display.max_rows", None, "display.max_columns", None, "display.width", 0, "display.max_colwidth", None, "display.precision", 3, "display.expand_frame_repr", False): # yapf: disable
        #     logger.debug(
        #         f'df_all_progress_scores. \t= \n{df_all_progress_scores}')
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
    Usage: final_scratch = seriesresults.scratch.final()
    """
    scratch: ScoreResults
    handicap: ScoreResults
    df_competitor_stats: pd.DataFrame # type: ignore # Index level (Col.ID) x (Pandas Default)
    df_race_stats: pd.DataFrame  # type: ignore # Index level (Col.RACE_NO) x (Pandas Default)
    df_competitor_performance: pd.DataFrame = None  # type: ignore # Index level (Col.ID) x (Pandas Default)
    df_race_analytics: pd.DataFrame = None  # type: ignore # Index level (Col.RACE_NO) x (Pandas Default)

    # df_series_statistics: pd.DataFrame
    # # df_event_results: pd.DataFrame  # end-of-series performance
    # df_table_series: pd.DataFrame  # FIXME DEPRECATED???

    def __setattr__(self, name, value):
        """Called automatically by python. Comment out when not needed. 
        :param name: Attribute name
        :param value: Attribute value
        """
        ignore = {"scratch", "handicap"} # set for speed
        if name not in ignore:
            with pd.option_context("display.max_rows", 10, "display.max_columns", None, "display.width", 0, "display.max_colwidth", None, "display.precision", 3, "display.expand_frame_repr", False): # yapf: disable
                logger.debug(f'SETTING: {name} \t= \n{value}') # yapf: disable
                # logger.debug(f'{name} = {type(value)}') # yapf: disable
        super().__setattr__(name, value) # set it
