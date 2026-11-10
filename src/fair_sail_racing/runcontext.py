# Copyright (c) 2025-2026 Neil Temperley
# SPDX-License-Identifier: MIT
# See the LICENSE file in the project root for full license text.
# https://github.com/neiltemperley/fair-sail-racing

from dataclasses import dataclass
from typing import Optional


@dataclass(frozen=True)
class RunContext:
    # Super User Boolean override examples:
    # Special configuration.
    # if run_context.special_blend_factor:
    #  blend_factor = run_context.special_blend_factor
    allow_invalid_columns: bool = False

    # Numeric / functional overrides
    special_blend_factor: Optional[float] = None  # None means use default

    # Calc validation check:
    is_calc_cross_check: bool = False

    @property
    def is_override_active(self) -> bool:
        return any([
            self.allow_invalid_columns,
            self.special_blend_factor is not None,
        ])
