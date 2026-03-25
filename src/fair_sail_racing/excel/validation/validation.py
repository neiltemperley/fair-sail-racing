"""Schema
Type checks
Missing/extra columns
Invalid values
Structural errors
"""
import logging
import re
import sys
import warnings
from dataclasses import dataclass
from datetime import datetime
from pprint import pformat

import pandas as pd

from ...placing.code_specs import scoring_codes
from ...columns.canonical import Col
from ...utils import SheetError, SheetWarning, format_time
from ..specs.base import ColumnSpec
from ..validation.rules import ValidationRule, FixRule, Severity, CrossRule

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
    def validate_group_column_names(
        df: pd.DataFrame,
        specs: dict[Col, ColumnSpec],
        workbook_name: str,
        sheet_name: str,
    ):
        """
        Find column names that match groupings.
        """
        rename_map = {}
        used_columns = set()

        logger.warning('FIXME: ToDo!')

        # for specification in specs.values():
        #     matches = [
        #         col for col in df.columns if isinstance(col, str)
        #         and specification.pattern.fullmatch(col)
        #     ]

        #     if not matches and specification.is_required:
        #         with pd.option_context("display.max_rows", None, "display.max_columns", None, "display.width", 0, "display.max_colwidth", None, "display.precision", 3, "display.expand_frame_repr", False): # yapf: disable
        #             logger.debug(f'df \t= \n{df}')
        #         logger.debug(
        #             f"Missing column name matching /{specification.pattern.pattern}/.  See exception for details."
        #         )
        #         raise SheetError(
        #             f"Missing column name \"{specification.name}\"!\n"
        #             f"  Note: Column names must be in first (top) row of the spreadsheet.\n"
        #             f'  {help_str}',
        #             workbook_name=workbook_name,
        #             sheet_name=sheet_name)

        #     if len(matches) > 1:
        #         with pd.option_context("display.max_rows", None, "display.max_columns", None, "display.width", 0, "display.max_colwidth", None, "display.precision", 3, "display.expand_frame_repr", False): # yapf: disable
        #             logger.debug(f'df \t= \n{df}')
        #         raise SheetError(
        #             f"Ambiguous column names {matches} match "
        #             f"/{specification.pattern.pattern}/ for '{specification.name}'",
        #             workbook_name=workbook_name,
        #             sheet_name=sheet_name)

        #     if matches:
        #         src = matches[0]
        #         if src in used_columns:
        #             with pd.option_context("display.max_rows", None, "display.max_columns", None, "display.width", 0, "display.max_colwidth", None, "display.precision", 3, "display.expand_frame_repr", False): # yapf: disable
        #                 logger.debug(f'df \t= \n{df}')

        #             raise SheetError(
        #                 f"Column '{src}' matched multiple specifications",
        #                 workbook_name=workbook_name,
        #                 sheet_name=sheet_name,
        #             )
        #         # rename_map[src] = specification.name
        #         used_columns.add(src)

        # df = df.rename(columns=rename_map)

        # --------------------------------------------------------------
        # Columns that exist but didn't match any spec
        # If they consist of a datetime convert back to string.
        # unmatched_columns = [
        #     format_time(col) for col in df.columns if col not in used_columns
        # ]
        # # Don't report those starting with '#'
        # unmatched_columns = [
        #     c for c in unmatched_columns if not c.startswith("#")
        # ]
        # if unmatched_columns:
        #     logger.debug(f'Extra column(s) found that are ignored.')
        #     warnings.warn(
        #         SheetWarning(
        #             f'Extra column(s) found that are ignored are: {pformat(list(unmatched_columns))}',
        #             workbook_name=workbook_name,
        #             sheet_name=sheet_name,
        #         ),
        #         stacklevel=2,
        #     )
        return

    @staticmethod
    def validate_column_names(
        df: pd.DataFrame,
        specs: dict[Col, ColumnSpec],
        workbook_name: str,
        sheet_name: str,
    ):
        """Validate column name.
        :param df: 
        :param specs: 
        :param workbook_name: 
        :param sheet_name: 
        :returns: 

        """
        if df.empty:  # No sheet to check.
            return df

        rename_map = {}
        used_columns = set()

        for specification in specs.values():
            matches = [
                col for col in df.columns if isinstance(col, str)
                and specification.pattern.fullmatch(col)
            ]

            if not matches and specification.is_column_required:
                with pd.option_context("display.max_rows", None, "display.max_columns", None, "display.width", 0, "display.max_colwidth", None, "display.precision", 3, "display.expand_frame_repr", False): # yapf: disable
                    logger.debug(f'df \t= \n{df}')
                logger.debug(
                    f"Missing column name matching /{specification.pattern.pattern}/.  See exception for details."
                )
                raise SheetError(
                    f"Missing column name \"{specification.name}\"!\n"
                    f"  Note: Column names must be in first (top) row of the spreadsheet.\n"
                    f'  {help_str}',
                    workbook_name=workbook_name,
                    sheet_name=sheet_name)

            if len(matches) > 1:
                with pd.option_context("display.max_rows", None, "display.max_columns", None, "display.width", 0, "display.max_colwidth", None, "display.precision", 3, "display.expand_frame_repr", False): # yapf: disable
                    logger.debug(f'df \t= \n{df}')
                raise SheetError(
                    f"Ambiguous column names {matches} match "
                    f"/{specification.pattern.pattern}/ for '{specification.name}'",
                    workbook_name=workbook_name,
                    sheet_name=sheet_name)

            if matches:
                src = matches[0]
                if src in used_columns:
                    with pd.option_context("display.max_rows", None, "display.max_columns", None, "display.width", 0, "display.max_colwidth", None, "display.precision", 3, "display.expand_frame_repr", False): # yapf: disable
                        logger.debug(f'df \t= \n{df}')

                    raise SheetError(
                        f"Column '{src}' matched multiple specifications",
                        workbook_name=workbook_name,
                        sheet_name=sheet_name,
                    )
                # rename_map[src] = specification.name
                used_columns.add(src)

        df = df.rename(columns=rename_map)

        # --------------------------------------------------------------
        # Columns that exist but didn't match any spec
        # If they consist of a datetime convert back to string.
        unmatched_columns = [
            format_time(col) for col in df.columns if col not in used_columns
        ]
        # Don't report those starting with '#'
        unmatched_columns = [
            c for c in unmatched_columns if not c.startswith("#")
        ]
        if unmatched_columns:
            logger.debug(f'Extra column(s) found that are ignored.')
            warnings.warn(
                SheetWarning(
                    f'Extra column(s) found that are ignored are: {pformat(list(unmatched_columns))}',
                    workbook_name=workbook_name,
                    sheet_name=sheet_name,
                ),
                stacklevel=2,
            )
        return

    @staticmethod
    def finish_or_elapsed_time_value(
        value: object,
        *,  # means keyword only parameters follow.
        column_name: str = "<unknown column>",
        workbook_name: str = "<unknown workbook>",
        sheet_name: str = "<unknown sheet>",
    ):
        """TODO describe function
        :param value: raw value read by pandas from Excel sheet.
        :param workbook_name: source
        :param sheet_name: source
        :returns: string or timedelta
         """
        # Ignore empty or " " blank string cells:
        if isinstance(value, str) and value.strip():
            if bool(FINISH_ELAPSED_TIME_RE.match(value)):
                logger.debug(f'String value \t= "{value}"')
                return value
            # if not pd.isna(value) and isinstance(value, str):
            #if pd.notna(elapsed_str) and elapsed_str not in {"", "NAN"}:
            if value in scoring_codes(is_RRS_only=False):
                logger.debug(f'String value \t= "{value}"')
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

    # @staticmethod
    # def scoring_code(
    #     value: object,
    #     *,  # means keyword only parameters follow.
    #     column_name: str = "<unknown column>",
    #     workbook_name: str = "<unknown workbook>",
    #     sheet_name: str = "<unknown sheet>",
    # ):
    #     """Check if scoring code is valid.
    #     Assume values are normalised: i.e. capitalised or None
    #     :param value: normalised value read by pandas from Excel sheet.
    #     :param workbook_name: source
    #     :param sheet_name: source
    #     :returns: string or timedelta
    #      """
    #     # Ignore empty or " " blank string cells:
    #     if value is not pd.NA and value not in scoring_codes(
    #             is_RRS_only=False):
    #         logger.debug(f'String value \t= "{value}"')
    #         raise SheetError(
    #             f'Unknown scoring (finish) code {value!r} in "{column_name}"!\n'
    #             f"  Note: Acceptable scoring codes are: {scoring_codes(is_RRS_only=False)}.",
    #             workbook_name=workbook_name,
    #             sheet_name=sheet_name,
    #         )
    #     return value


def validate_ID_rules():
    """Get rules to validate the ID which should be unique per boat.
    If Col.SAIL_NO is valid these shouldn't be necessary; they should be a redundant cross-check.
    :returns: 

    """
    # logger.warning('FIXME: Temporary test.')
    # # self.df = self.df.dropna(subset=[Col.SAIL_NO])
    # self.df[Col.ID] = self.df[Col.SAIL_NO]  # apply(sail_no_to_ID)
    # self.df = self.df.set_index(Col.ID)

    # with pd.option_context("display.max_rows", 10, "display.max_columns", None, "display.width", 0, "display.max_colwidth", None, "display.precision", 3, "display.expand_frame_repr", False): # yapf: disable
    #     logger.debug(f'self.df \t= \n{self.df}')
    rules = [
        ValidationRule(
            id=Col.ID + "_Duplicate",
            mask=lambda df:
            (df.index.duplicated(keep=False)),  # type: ignore 
            issue=f'Duplicate "{Col.ID}".',
            report_cols=[Col.SAIL_NO, Col.BOAT_NAME, Col.HELM, Col.CREW],
            severity=Severity.ERROR,
        ),
        ValidationRule(
            id=Col.ID + "_Missing",
            mask=lambda df: (df.index.isna()),  # type: ignore 
            issue=f'Internal Issue! Missing "{Col.ID}".',
            report_cols=[Col.SAIL_NO, Col.BOAT_NAME, Col.HELM, Col.CREW],
            severity=Severity.ERROR,
        ),
    ]
    return rules
