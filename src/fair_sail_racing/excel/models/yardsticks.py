from __future__ import annotations

import logging
import sys
from dataclasses import dataclass

import pandas as pd

from ...columns.canonical import Col
from ..specs.yardsticks import YARDSTICKS
from ..validation.engine import run_cross_validation, run_validation
from ..validation.rules import CrossRule, FixRule, Severity, ValidationRule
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
        # Do basic normalisation and validation
        super().__post_init__()
        self.df_validated = self.validate_extra()
        self.df_validated = self.process()

    @classmethod
    def from_workbook(cls, wb: ExcelWorkbook) -> YardsticksSheet | None:
        df = wb.get_sheet(YARDSTICKS.name)
        if df is None:
            return None
        return cls(df, wb.name, sheet_name=YARDSTICKS.name, SPEC=YARDSTICKS)

    def validate_extra(self) -> pd.DataFrame:
        """Use validation engine to report data problems to the user.
        :returns: 

        """
        df_validated = self.df_validated.copy()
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
        ]
        run_validation(self, df_validated, rules)
        return df_validated

    def process(self) -> pd.DataFrame:
        """Extra processing of sheet if required.
            """
        #logger.debug(f'self.df.types \t= \n{self.df.dtypes}')
        return self.df_validated
