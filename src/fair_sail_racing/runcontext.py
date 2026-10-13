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
