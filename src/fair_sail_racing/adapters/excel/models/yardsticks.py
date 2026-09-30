from __future__ import annotations

import logging
import sys
from dataclasses import dataclass

import pandas as pd
from fair_sail_racing.schema import Col
from fair_sail_racing.schema.canonical import (UNKNOWN_CLASS,
                                               YARDSTICK_REFERENCE)

from ..specs.yardsticks import YARDSTICKS
from ..validation.engine import run_validation
from ..validation.rules import Severity, ValidationRule
from ..validation.type_classifier import CellType, df_classify_cell_types
from ..workbook import ExcelWorkbook
from .sheet import Sheet

# ##############################################################
logger = logging.getLogger(__name__)
handler = logging.StreamHandler(sys.stdout)
formatter_str: str = '%(levelname)-8s:%(filename)-15s:%(lineno)4d: %(funcName)-12s: %(message)s'
formatter = logging.Formatter(formatter_str)
handler.setFormatter(formatter)
logger.addHandler(handler)
logger.setLevel(logging.INFO)  # DEBUG, INFO, WARNING, ERROR
# ##############################################################


@dataclass
class YardsticksSheet(Sheet):
    """Yardsticks.
    If the yardsticks sheet is missing.
    In this case no yardstick calculations are required."""

    def __post_init__(self):
        super().__post_init__()
        self.issues.report()
        self.df_validated = self.process(self.df_validated)
        logger.debug('self.df_validated       \t= \n%s', self.df_validated.to_string(max_rows=14, float_format=lambda x: f"{x:.3f}")) # yapf: disable
        logger.debug(f"self.df_validated.types\t=\n{self.df_validated.dtypes}")
        return

    @classmethod
    def from_workbook(cls, wb: ExcelWorkbook) -> YardsticksSheet | None:
        df = wb.get_sheet(YARDSTICKS.name)
        if df is None:
            return None  # flag no yardsticks provided.
        return cls(df,
                   wb.name,
                   sheet_name=YARDSTICKS.name,
                   sheet_spec=YARDSTICKS)

    def validate_normalised_column_data(self,
                                        df: pd.DataFrame) -> pd.DataFrame:
        """Validate the column data.
        Check for missing or extra values.
        """
        # Classify the data types in each cell of a race sheet.
        df_types = df_classify_cell_types(df, self.sheet_spec)

        # df with junk rows and columns ignored:
        df = self.df_data_rows(df)

        # ==============================================================
        rules = [
            # --------------------------------------------------------------
            # Miscellaneous:
            ValidationRule(
                id=Col.CLASS + " DUPLICATE",
                error_mask=lambda df: (df[Col.CLASS].duplicated(keep=False)),
                issue="Duplicate Class entry.",
                report_cols=[Col.CLASS, Col.YARDSTICK],
                severity=Severity.ERROR,
            ),
            ValidationRule(
                id=Col.YARDSTICK + " OUT OF RANGE",
                error_mask=lambda df: ~df[Col.YARDSTICK].between(700, 1400),
                issue=f'"{Col.YARDSTICK}" out of normal range.\n'
                'Expecting values between 700 and 1400.',
                report_cols=[Col.CLASS, Col.YARDSTICK],
                severity=Severity.WARNING,
            ),
            # --------------------------------------------------------------
            # Identify strings or floating point, real numbers:
            ValidationRule(
                id=Col.YARDSTICK + " WHOLE NUMBER",
                error_mask=lambda df: (
                    self.mask_to_last_value(df[Col.YARDSTICK]) &
                    pd.to_numeric(df[Col.YARDSTICK], errors="coerce").mod(1).ne(0)  # type: ignore 
                ),
                issue=f'"{Col.YARDSTICK}" must be an integer.',
                report_cols=[
                    Col.YARDSTICK,
                ],
                severity=Severity.ERROR,
            ),
            # --------------------------------------------------------------
            # Must have matching entries for these columns.
            ValidationRule(
                id=Col.CLASS + " MISSING",
                error_mask=lambda df:
                (df[Col.CLASS].isna() &
                 df[Col.YARDSTICK].notna()),
                issue=f'"{Col.CLASS}" value missing.',
                report_cols=[
                    Col.CLASS,
                    Col.YARDSTICK,
                ],
                severity=Severity.ERROR,
            ),
            ValidationRule(
                id=Col.YARDSTICK + " MISSING",
                error_mask=lambda df:
                (df[Col.YARDSTICK].isna() &
                 df[Col.CLASS].notna()),
                issue=f'"{Col.YARDSTICK}" value missing.',
                report_cols=[
                    Col.CLASS,
                    Col.YARDSTICK,
                ],
                severity=Severity.ERROR,
            ),
            # --------------------------------------------------------------
        ] # yapf: disable
        return run_validation(self, df, rules)

    def _normalise_yardstick(self, df: pd.DataFrame) -> pd.Series:
        """Yardsticks may be scaled relative to 100 or 1000.
        Normalise all to a reference 1000.
        :param df: 
        :returns: yardstick > 200
        """
        yardsticks = pd.to_numeric(df[Col.YARDSTICK], errors="coerce")
        return yardsticks.where(yardsticks > 200, yardsticks * 10) # type: ignore yapf: disable

    def process(self, df: pd.DataFrame) -> pd.DataFrame:
        """Extra processing of sheet if required.
            """
        # Ensure yardstick scaling is normalised to reference 1000:
        df[Col.YARDSTICK] = self._normalise_yardstick(df)

        return df
