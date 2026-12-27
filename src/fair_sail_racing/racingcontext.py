# Copyright (c) 2025-2026 Neil Temperley
# SPDX-License-Identifier: MIT
# See the LICENSE file in the project root for full license text.
# https://github.com/neiltemperley/fair-sail-racing

from dataclasses import dataclass
from pathlib import Path
from typing import Optional

from enum import StrEnum, auto

# Results are written here, relative to the current folder:
OUTPUT_DIR = Path("exports")
# Subfolder for debugging files.  Safe to delete at any time:
DEBUG_DIR_NAME = "debug"


class PenaltyBasis(StrEnum):
    """Basis for calculating maximum penalty, e.g. DSQ, NSC.
    Typical penalty is FLEET_SIZE + 1."""
    N_STARTERS = auto()  # number of starters
    FLEET_SIZE = auto()  # number registered
    DIVISION_SIZE = auto()  # number in each division group


@dataclass(frozen=True)
class RacingContext:
    # Super User Boolean override examples:
    # Special configuration.
    # if run_context.special_blend_factor:
    #  blend_factor = run_context.special_blend_factor
    allow_invalid_columns: bool = False

    # Numeric / functional overrides
    special_blend_factor: Optional[float] = None  # None means use default

    # Calc validation check:
    is_calc_cross_check: bool = False

    # Save Excel copies of the HTML tables for debugging:
    is_debug_tables: bool = False

    # Max. Penalty Rule, e.g. for DSQ:
    penalty_basis: PenaltyBasis = PenaltyBasis.FLEET_SIZE

    @property
    def is_override_active(self) -> bool:
        return any([
            self.allow_invalid_columns,
            self.special_blend_factor is not None,
        ])
