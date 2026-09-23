from __future__ import annotations

import logging
import sys
from dataclasses import dataclass

import pandas as pd

from fair_sail_racing.schema import Col
from fair_sail_racing.schema.canonical import UNKNOWN_CLASS, YARDSTICK_REFERENCE
from ..specs.yardsticks import YARDSTICKS
from ..validation.engine import run_validation
from ..validation.rules import Severity, ValidationRule
from ..workbook import ExcelWorkbook
from .base import Sheet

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
class YardsticksSheet(Sheet):
    """Yardsticks if the yardsticks sheet is missing.
    In this case no yardstick calculations are required."""

    def __post_init__(self):
        """Note: It won't be called if object is None.
        """
        df = self.normalise_to_canonical_column_names(self.df_raw)
        df = self.validate_column_schema(df)
        df = self.run_validatation_fns(df)
        df = self.run_data_normalisation_fns(df)
        df = self.validate_normalised_column_data(df)

        logger.warning('FIXME: Remove???')
        self.df_normalised = df
        df = self.validate_extra(df)
        self.df_validated = self.process(df)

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
        """Validate the sheet BEFORE normalisation.
        Check for missing or extra values.
        """
        logger.warning('FIXME: Work to do here? See handicap_settings.py!')
        return df

    def validate_extra(self, df: pd.DataFrame) -> pd.DataFrame:
        """Use validation engine to report data problems to the user.
        :returns: 

        """
        df_validated = df.copy()
        rules = [
            ValidationRule(
                id=Col.CLASS + " DUPLICATE",
                mask=lambda df: (df[Col.CLASS].duplicated(keep=False)),
                issue="Duplicate Class entry.",
                report_cols=[Col.CLASS, Col.YARDSTICK],
                severity=Severity.ERROR,
            ),
            ValidationRule(
                id="MISSING",
                mask=lambda df: (pd.Series(df[Col.YARDSTICK].isna())),
                issue="Missing yardstick value for this Class.",
                report_cols=[Col.CLASS, Col.YARDSTICK],
                severity=Severity.ERROR,
            ),
            ValidationRule(
                id=Col.YARDSTICK + " OUT OF RANGE",
                mask=lambda df: ~df[Col.YARDSTICK].between(700, 1400),
                issue=f'"{Col.YARDSTICK}" out of normal range.\n'
                'Expecting values between 700 and 1400.',
                report_cols=[Col.CLASS, Col.YARDSTICK],
                severity=Severity.WARNING,
            ),
        ]
        return run_validation(self, df_validated, rules)

    def normalise_yardstick(self, df: pd.DataFrame) -> pd.Series:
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
        df[Col.YARDSTICK] = self.normalise_yardstick(df)

        return df
