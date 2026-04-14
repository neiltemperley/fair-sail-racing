"""Schema
Doesn't know about render, e.g. openpyxl"""
from __future__ import annotations

import logging
import sys
from dataclasses import dataclass, field

import pandas as pd

from fair_sail_racing.utils import FleetType

# from typing import Callable, Optional, Pattern, Sequence, Union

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
    # Points and ranks (gross and net):
    df_scores: pd.DataFrame  # progressive aggregated for n_races
    # df_races( with divisions) with discard annotations added
    df_races_scored: pd.DataFrame  # discards added for n_races
    # df_discards: pd.DataFrame


@dataclass
class ScoreResults:
    """
    All progressive scratch OR handicap score results including final result.
    Only use this for display data.
    """
    fleet: FleetType  # indicates scratch or handicap data
    _steps: dict[int, ProgressiveScoreStep] = field(
        default_factory=dict)  # progressive score steps.

    def add(self, step: ProgressiveScoreStep) -> None:
        if step.fleet != self.fleet:
            raise ValueError(f"Fleet mismatch: {step.fleet} != {self.fleet}!")

        if step.n_races in self._steps:
            raise ValueError(f"Step for {step.n_races} already exists")

        self._steps[step.n_races] = step

    def get(self, n_races: int) -> ProgressiveScoreStep:
        return self._steps[n_races]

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
    df_event_results: pd.DataFrame  # end-of-series performance
    df_table_series: pd.DataFrame  # FIXME DEPRECATED???
