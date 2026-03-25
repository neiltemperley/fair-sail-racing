from __future__ import annotations

import logging
import sys
from dataclasses import dataclass

import pandas as pd

from ...columns.canonical import Col
from ..specs.yardsticks import YARDSTICKS
from ..validation.engine import run_cross_validation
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
        super().__post_init__()  # do normalisation and validation
        self.validate_extra()
        self.process()

    @classmethod
    def from_workbook(cls, wb: ExcelWorkbook) -> YardsticksSheet | None:
        df = wb.get_sheet(YARDSTICKS.name)
        if df is None:
            return None
        return cls(df, wb.name, sheet_name=YARDSTICKS.name, SPEC=YARDSTICKS)

    def validate_extra(self):
        """Use validation engine to report data problems to the user.
        :returns: 

        """
        rules = [
            ValidationRule(
                id=Col.CLASS + "_Dup",
                mask=lambda df: (df[Col.CLASS].duplicated(keep=False)),
                issue="Duplicate Class entry.",
                report_cols=[Col.CLASS, Col.YARDSTICK],
                severity=Severity.ERROR,
            ),
            ValidationRule(
                id="Missing",
                mask=lambda df: (pd.Series(df[Col.YARDSTICK].isna())),
                issue="Missing yardstick value for this Class.",
                report_cols=[Col.CLASS, Col.YARDSTICK],
                severity=Severity.ERROR,
            ),

            # Example softer rule
            # ValidationRule(
            #     id="SUSPICIOUS_HIGH_HANDICAP",
            #     mask=lambda df: df[Col.PRE_SERIES_HANDICAP] > 1.2,
            #     issue="Duplicate Class entries.",
            #     report_cols=[Col.CLASS, Col.YARDSTICK],
            #     severity=Severity.WARNING,
            # ),
        ]

        # fixes = None[
        #     FixRule(
        #         mask=lambda df: (
        #             (df[Col.PRE_SERIES_HANDICAP_CONFIDENCE] == Confidence.ZERO)
        #             & df[Col.PRE_SERIES_HANDICAP].isna()),
        #         # Trick to set a value using lambda:
        #         apply=lambda df, mask: df.loc[mask, Col.PRE_SERIES_HANDICAP
        #                                       ].__setitem__(slice(None), 1.0),
        #         message=
        #         f'{Col.PRE_SERIES_HANDICAP} set to 1.0 for ZERO confidence.',
        #     ),
        # ]
        self.validate_with_rules(rules)
        return

    def process(self):
        """Extra processing of sheet if required.
            """
        #logger.debug(f'self.df.types \t= \n{self.df.dtypes}')
        pass
