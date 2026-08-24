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
        df_pre_normal = self.to_canonical_column_names(self.df_raw)
        self.normalise_and_validate_data(df_pre_normal)
        self.df_validated = self.validate_extra()
        self.df_validated = self.process()

    @classmethod
    def from_workbook(cls, wb: ExcelWorkbook) -> YardsticksSheet | None:
        df = wb.get_sheet(YARDSTICKS.name)
        if df is None:
            return None  # flag no yardsticks provided.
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
            ValidationRule(
                id=Col.YARDSTICK + " OUT OF RANGE",
                mask=lambda df: ~df[Col.YARDSTICK].between(700, 1400),
                issue=f'"{Col.YARDSTICK}" out of normal range.\n'
                'Expecting values between 700 and 1400.',
                report_cols=[Col.CLASS, Col.YARDSTICK],
                severity=Severity.WARNING,
            ),
        ]
        run_validation(self, df_validated, rules)
        return df_validated

    def normalise_yardstick(self, df: pd.DataFrame) -> pd.Series:
        """Yardsticks may be scaled relative to 100 or 1000.
        Normalise all to a reference 1000.
        :param df: 
        :returns: yardstick > 200
        """
        yardsticks = pd.to_numeric(df[Col.YARDSTICK], errors="coerce")
        return yardsticks.where(yardsticks > 200, yardsticks * 10) # type: ignore yapf: disable

    def process(self) -> pd.DataFrame:
        """Extra processing of sheet if required.
            """
        # Ensure yardstick scaling is normalised to reference 1000:
        self.df_validated[Col.YARDSTICK] = self.normalise_yardstick(
            self.df_validated)

        # Not Needed! This is added directly into competitor info when an unknown boat is found...
        # self.df_validated = pd.concat(
        #     [
        #         self.df_validated,
        #         pd.DataFrame([[
        #             UNKNOWN_CLASS, YARDSTICK_REFERENCE,
        #             "Dummy value for any unknown boat found in one or more races."
        #         ]],
        #                      columns=self.df_validated.columns)
        #     ],
        #     ignore_index=True,
        # )
        return self.df_validated
