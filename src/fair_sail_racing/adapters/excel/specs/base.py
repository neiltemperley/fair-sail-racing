"""Schema"""
from __future__ import annotations

import logging
import sys
from dataclasses import dataclass
from enum import Enum, auto
from itertools import zip_longest
from pprint import pformat
from typing import TYPE_CHECKING, Callable, Optional, Pattern, Sequence

import pandas as pd
from fair_sail_racing.schema import GroupType

if TYPE_CHECKING:  # prevent circular reference
    from fair_sail_racing.schema import Col, GroupType

# ##############################################################
logger = logging.getLogger(__name__)
handler = logging.StreamHandler(sys.stdout)
formatter_str: str = '%(levelname)-8s:%(filename)-15s:%(lineno)4d: %(funcName)-12s: %(message)s'
formatter = logging.Formatter(formatter_str)
handler.setFormatter(formatter)
logger.addHandler(handler)
logger.setLevel(logging.DEBUG)  # DEBUG, INFO, WARNING, ERROR
# ##############################################################

sample_sheet_one_value_help = "One value only (in sheet row 2):\n\n"
BULLET = "•"
LEFT_ARROW = "←"


# Scoring Code requires valid start and finish OR elapsed time.
class ValidTimeRequirement(Enum):
    REQUIRED = auto()
    FORBIDDEN = auto()  # must be blank/NA.
    OPTIONAL = auto()  # don't care.


# Scoring Code requires valid SCORING_PENALTY_OR_REDRESS value.
class ScoringPenaltyRequirement(Enum):
    NONE_ALLOWED = auto()  # must be NA "Blank"
    POSITIVE_REQUIRED = auto()
    NEGATIVE_REQUIRED = auto()
    OPTIONAL = auto()  # don't care.


@dataclass(frozen=True)
class CodeSpec:
    """
    RRS 2025-28 A10 Scoring Abbreviations
    Also my own codes, e.g. HER, NR
    Usage:
    CodeSpec(
        name="OCS",
        full_name="On Course Side",
        description="Over the line at start.",
    )
    """
    code: str  # canonical abbreviation
    full_name: str
    times_req: ValidTimeRequirement
    scoring_penalty_req: ScoringPenaltyRequirement
    score_code_placer_fn: Callable | None = None  # function to correct placing according to SCORE_CODE.
    description: Optional[str] = None
    help: Optional[str] = None
    is_RRS: bool = True  # Standard Racing Rules of Sailing code
    is_points_adjustment: bool = False  # True: code adjusts points, e.g. RDG or SCP, else maximum points.


EXAMPLE_COLUMN_PREFIX = "# "


@dataclass  # (frozen=True)
class ColumnSpec:
    """Usage:
    ColumnSpec(
        name="Helm",
        pattern=re.compile(r"^(Helm|Skipper|Driver)$", re.I),
        dtype=str,
        help="Full name of the person helming the boat.",
        example="June Smith",
    )
    """
    name: str  # canonical name used by my code
    pattern: Pattern  # regexp matches
    # Set this to EXAMPLE_COLUMN_PREFIX to have column ignored in template:
    template_col_prefix: str = ""
    validate_data_fn: Callable[[object], object | None] | None = None  # check missing or bad data # yapf: disable
    # Do this after validate_data_fn:
    normalise_data_fn: Callable[
        [object], object | None] | None = None  # convert to correct form.
    # Create column if not present.  e.g. usage: df = spec.create_fn(df)
    create_missing_col_fn: Callable[[pd.DataFrame], pd.DataFrame] | None = None  # e.g. = lambda df: df.assign(**{Col.RACE_NAME: pd.NA}) # yapf: disable
    value_range: tuple = None  # type: ignore range of valid values, e.g. ("Recommended", "Identical") or (0, 1.00) # yapf: disable
    help_text: Optional[str] = None
    examples: list[object] | list[list[object]] | None = None
    column_width: int | None = None  # Excel template column width.
    cell_number_format: str | None = None  # Excel template number format
    # 2026-08-23 20:03 FIXME: Must be True!!! Crash if not.  Maybe deprecate!
    is_column_required: bool = True
    validate: bool = True


@dataclass  # (frozen=True)
class GroupColumnSpec(ColumnSpec):
    """Special group column in Competitors sheet."""
    group_type: Optional[GroupType] = None
    example_name: Optional[str] = None  # column name for an example.
    # regexp pattern to rename to "canonical" version, e.g. from "Div. A" to "Division: A":
    rename_pattern: Pattern = None  # # type: ignore


@dataclass(frozen=True)
class SheetSpec:
    """Composition of an spreadsheet in a workbook."""
    name: str  # canonical sheet name
    columns: dict[Col, ColumnSpec]
    pattern: Pattern  # regexp matches sheet name
    normalise_fn: Callable[[str, str, str], str] | None = None
    group_columns: Sequence[GroupColumnSpec] = ()  # dynamic group columns
    freeze_panes_corner: str | None = None  # For Excel template.  Typical is ws.freeze_panes = "A2"
    help_text: Optional[str] = None
    #
    n_sample_sheet_repeats: int | None = None  # Sheet repeats for Races e.g. Race 1, Race 2 etc.
    # For Excel template.
    sample_rows: Sequence[Sequence[object]] | None = None
    generate_samples_from_columns: bool = False  # fill sample_rows. For Excel template.
    is_required: bool = True  # e.g. Yardsticks is optional

    def generate_sample_rows_from_columns(
            self,
            columns: dict[Col, ColumnSpec],
            race_no: int | None = None) -> list[list[object]]:
        """Use for creating examples.
        Fill SheetSpec.sample_rows with examples from ColumnSpecs

        :param columns:
        :param race_no: If a race sheet the number of the race.
        :returns: list of rows for spreadsheet

        """
        example_lists: object | list[object] | list[list[object]] = []

        for col in columns.values():
            if race_no and col.examples and isinstance(col.examples[0], list):
                # Race Sheet:
                assert race_no <= len(col.examples), f'Race No {race_no} too large for length examples:\n{pformat(col.examples)}.' # yapf: disable
                # Get examples for given race_no
                examples = col.examples[race_no - 1]
            else:
                # Other sheet type:
                examples = col.examples
            if not examples:
                logger.error(
                    f'Incomplete example row. Missing value in column "{col.name}" of "{self.name}".'
                )
                return []  # fail closed: no partial rows
            # logger.debug(f'col.examples = {col.examples}.')
            example_lists.append(examples)
        # logger.debug(f'example_lists \t= \n{example_lists}') # yapf: disable

        # zip enforces row alignment explicitly. zip_longest pada short lists.
        rows = [
            list(row) for row in zip_longest(
                *example_lists,  # type: ignore
                fillvalue=None)
        ]
        # if race_no:
        #     logger.debug(f'race_no \t= {race_no}')
        # logger.debug(f'columns \t= \n{columns}') # yapf: disable
        # logger.debug(f'example_lists \t= \n{pformat(example_lists)}')
        # logger.debug(f'rows \t= \n{pformat(rows)}')
        return rows


@dataclass(frozen=True)
class WorkbookSpec:
    sheets: list[SheetSpec]
    template_name: str = "RaceSeries-Template.xlxs"
