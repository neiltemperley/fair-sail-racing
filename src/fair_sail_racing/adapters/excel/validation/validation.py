# Copyright (c) 2025-2026 Neil Temperley
# SPDX-License-Identifier: MIT
# See the LICENSE file in the project root for full license text.
# https://github.com/neiltemperley/fair-sail-racing

"""Schema
Type checks
Missing/extra columns
Invalid values
Structural errors
"""
import logging
import re
import sys
from dataclasses import dataclass
from typing import TYPE_CHECKING

import pandas as pd
from fair_sail_racing.pipeline import scoring_codes
from fair_sail_racing.schema import Col
from fair_sail_racing.utils import SheetError

from ..validation.rules import ValidationRule
#if TYPE_CHECKING:  # prevent circular reference
from ..validation.validation_issues import Severity

if TYPE_CHECKING:  # prevent circular reference
    from ..models.sheet import Sheet

# ##############################################################
logger = logging.getLogger(__name__)
handler = logging.StreamHandler(sys.stdout)
formatter_str: str = '%(levelname)-8s:%(filename)-15s:%(lineno)4d: %(funcName)-12s: %(message)s'
formatter = logging.Formatter(formatter_str)
handler.setFormatter(formatter)
logger.addHandler(handler)
logger.setLevel(logging.DEBUG)  # DEBUG, INFO, WARNING, ERROR
# ##############################################################

FINISH_ELAPSED_TIME_RE = re.compile(
    # r"^(?:[01]\d|2[0-3]):[0-5]\d:[0-5]\d$"
    r"^\d+:[0-5]\d:[0-5]\d$"  # HHHH:MM:SS
)

help_str: str = "Note: Running the program with the option --help will show how to create a working template with correct sheet and column names."


@dataclass
class Validator:
    """ For:
    Type checks
    Missing/extra columns
    Invalid values
    Structural errors
    """

    @staticmethod
    def integer_not_string(
        value: object,
        *,  # means keyword only parameters follow.
        column_name: str = "<unknown column>",
        workbook_name: str = "<unknown workbook>",
        sheet_name: str = "<unknown sheet>",
    ):
        """Check a value is not a string.
        :param value: 
        :param workbook_name: 
        :param sheet_name: 
        :returns: 
        """
        if isinstance(value, str):
            raise SheetError(
                f'Unexpected entry {value!r} found in column "{column_name}"!\n'
                '  This should be an integer value, e.g. 0, 1, 2 etc.\n'
                '  Warning: In Excel a \' character in front of a number makes it a string instead!',
                workbook_name=workbook_name,
                sheet_name=sheet_name,
            )
        else:
            return value

    @staticmethod
    def integer_not_string_TEST(
        value: object,
        sheet: "Sheet",
        *,  # means keyword only parameters follow.
        column_name: str = "<unknown column>",
        workbook_name: str = "<unknown workbook>",
        sheet_name: str = "<unknown sheet>",
    ):
        """Check a value is not a string.
        :param value: 
        :param workbook_name: 
        :param sheet_name: 
        :returns: 
        """
        if isinstance(value, str):
            raise SheetError(
                f'Unexpected entry {value!r} found in column "{column_name}"!\n'
                '  This should be an integer value, e.g. 0, 1, 2 etc.\n'
                '  Warning: In Excel a \' character in front of a number makes it a string instead!',
                workbook_name=workbook_name,
                sheet_name=sheet_name,
            )
        else:
            return value

    @staticmethod
    def finish_or_elapsed_time_value(
        value: object,
        *,  # means keyword only parameters follow.
        column_name: str = "<unknown column>",
        workbook_name: str = "<unknown workbook>",
        sheet_name: str = "<unknown sheet>",
    ):
        """
        Check for some obvious bad data cases.
        :param value: raw value read by pandas from Excel sheet.
        :param workbook_name: source
        :param sheet_name: source
        :returns: string or timedelta
         """
        logger.warning('FIXME: Testing this code. Do we need it?')
        return value  # FIXME Delete

        # Ignore empty or " " blank string cells:
        if isinstance(value, str) and value.strip():
            if bool(FINISH_ELAPSED_TIME_RE.match(value)):
                logger.debug(f'String value \t= "{value}"')
                return value
            # if not pd.isna(value) and isinstance(value, str):
            #if pd.notna(elapsed_str) and elapsed_str not in {"", "NAN"}:
            if value in scoring_codes(is_RRS_only=False):
                logger.debug(f'VALIDATOR: String value \t= "{value}"')
                raise SheetError(
                    f'Scoring (finish) code {value!r} found in "{column_name}"!\n'
                    f'  Please create a special column "{Col.SCORING_CODE.value}".\n'
                    f'  Or better create a template input file to use as an example for correct columns.\n',
                    workbook_name=workbook_name,
                    sheet_name=sheet_name,
                )
            else:
                raise SheetError(
                    f'Unexpected entry {value!r} found in "{column_name}"!\n'
                    f'  This should be a time value in the form HH:MM:SS, e.g. 1:02:03 or blank.\n',
                    workbook_name=workbook_name,
                    sheet_name=sheet_name,
                )
        return value


# def validate_ID_rules():
#     """Get rules to validate the ID which should be unique per boat.
#     :returns:

#     """
#     # with pd.option_context("display.max_rows", 10, "display.max_columns", None, "display.width", 0, "display.max_colwidth", None, "display.precision", 3, "display.expand_frame_repr", False): # yapf: disable
#     #     logger.debug(f'self.df \t= \n{self.df}')
#     logger.warning('FIXME: Redundant code??', stack_info=True)
#     rules = [
#         ValidationRule(
#             id=Col.ID + " DUPLICATE",
#             error_mask=lambda df: df.duplicated(subset=Col.ID, keep=False),
#             # mask=lambda df:
#             # (df.index.duplicated(keep=False)),  # type: ignore
#             issue=f'Duplicate "{Col.ID}".',
#             report_cols=[Col.ID, Col.DISPLAY_NO, Col.BOAT_NAME, Col.HELM, Col.CREW],
#             severity=Severity.ERROR,
#         ),
#         ValidationRule(
#             id=Col.ID + " MISSING",
#             # mask=lambda df: (df.index.isna()),  # type: ignore
#             error_mask=lambda df: df[Col.ID].isna(), # type: ignore
#             issue=f'Internal Issue! Missing "{Col.ID}".',
#             report_cols=[Col.ID, Col.DISPLAY_NO, Col.BOAT_NAME, Col.HELM, Col.CREW],
#             severity=Severity.ERROR,
#         ),
#     ]
#     return rules
