"""Schema
Type checks
Missing/extra columns
Invalid values
Structural errors
"""
import logging
import sys
import warnings
from dataclasses import dataclass

import pandas as pd

from ..utils import SheetError, SheetWarning, non_finish_codes
from .specs.base import ColumnSpec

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
class Validator:
    """ For:
    Type checks
    Missing/extra columns
    Invalid values
    Structural errors
    """

    @staticmethod
    def validate_columns(
        df: pd.DataFrame,
        specs: list[ColumnSpec],
        workbook_name: str,
        sheet_name: str,
    ):
        rename_map = {}
        used_columns = set()

        for specification in specs:
            matches = [
                col for col in df.columns
                if specification.pattern.fullmatch(col)
            ]

            if not matches and specification.is_required:
                with pd.option_context("display.max_rows", None,
                                       "display.max_columns", None,
                                       "display.width", 0,
                                       "display.max_colwidth", None,
                                       "display.precision", 3,
                                       "display.expand_frame_repr", False):
                    logger.debug(f'df \t= \n{df}')
                raise SheetError(
                    f"Missing column name matching /{specification.pattern.pattern}/ "
                    f"for '{specification.name}'.\n"
                    f"Note: Column names must be in first row of the spreadsheet.",
                    workbook_name=workbook_name,
                    sheet_name=sheet_name,
                )

            if len(matches) > 1:
                with pd.option_context("display.max_rows", None,
                                       "display.max_columns", None,
                                       "display.width", 0,
                                       "display.max_colwidth", None,
                                       "display.precision", 3,
                                       "display.expand_frame_repr", False):
                    logger.debug(f'df \t= \n{df}')
                raise SheetError(
                    f"Ambiguous column names {matches} match "
                    f"/{specification.pattern.pattern}/ for '{specification.name}'",
                    workbook_name=workbook_name,
                    sheet_name=sheet_name,
                )

            if matches:
                src = matches[0]
                if src in used_columns:
                    with pd.option_context("display.max_rows", None,
                                           "display.max_columns", None,
                                           "display.width", 0,
                                           "display.max_colwidth", None,
                                           "display.precision", 3,
                                           "display.expand_frame_repr", False):
                        logger.debug(f'df \t= \n{df}')

                    raise SheetError(
                        f"Column '{src}' matched multiple specifications",
                        workbook_name=workbook_name,
                        sheet_name=sheet_name,
                    )
                # rename_map[src] = specification.name
                used_columns.add(src)

        df = df.rename(columns=rename_map)
        # Columns that exist but didn't match any spec
        unmatched_columns = [
            col for col in df.columns if col not in used_columns
        ]
        if unmatched_columns:
            warnings.warn(
                SheetWarning(
                    f'Extra column(s) found that are ignored are: {unmatched_columns}',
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
        if isinstance(value, str):
            #if pd.notna(elapsed_str) and elapsed_str not in {"", "NAN"}:
            if value not in non_finish_codes:
                raise SheetError(
                    f'Unknown finish code in "{column_name}"!'
                    f"Acceptable codes are: {non_finish_codes}.",
                    workbook_name=workbook_name,
                    sheet_name=sheet_name,
                )
        return value
