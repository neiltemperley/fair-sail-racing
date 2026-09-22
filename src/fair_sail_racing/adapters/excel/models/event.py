from __future__ import annotations

import logging
import sys
from dataclasses import dataclass

import pandas as pd

from fair_sail_racing.schema import Col
from ..specs.event import EVENT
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
class EventSheet(Sheet):

    def __post_init__(self):
        df_pre_normal = self.to_canonical_column_names(self.df_raw)
        self.validate_data_pre_normalisation(df_pre_normal)
        self.normalise_and_validate_data(df_pre_normal)
        self.df_validated = self.process()

    @classmethod
    def from_workbook(cls, wb: ExcelWorkbook) -> EventSheet:
        df = wb.get_sheet(EVENT.name)  # resolved canonical name
        if df is None:
            df = pd.DataFrame()
        return cls(df, wb.name, sheet_name=EVENT.name, sheet_spec=EVENT)

    def validate_data_pre_normalisation(self, df: pd.DataFrame):
        """Validate the sheet BEFORE normalisation.
        Check for missing or extra values.
        """
        # --------------------------------------------------------------
        rules = [
            ValidationRule(
                id=Col.EVENT_TITLE + " MISSING",
                # Test for one value in row 0.
                mask=lambda df: (
                    ~df[Col.EVENT_TITLE]  #
                    .astype("string")  #
                    .replace(r"^\s*$", pd.NA, regex=True)  #
                    .notna()
                    # First row mask
                    & (df.index == df.index[0])),
                issue=f'Missing "{Col.EVENT_TITLE}" in Row 2.\n'
                'This is the title for printouts.',
                report_cols=[
                    Col.EVENT_TITLE,
                    Col.EVENT_SUBTITLE,
                    Col.EVENT_VENUE,
                ],
                severity=Severity.WARNING,
            ),
            ValidationRule(
                id=Col.EVENT_TITLE + " EXTRA VALUES",
                mask=lambda df: (
                    # Test no values in row 1 onwards:
                    df[Col.EVENT_TITLE].astype("string")  #
                    .replace(r"^\s*$", pd.NA, regex=True)  #
                    .notna()
                    # Trick to force row0 = False
                    & (df.index != df.index[0])),
                issue=
                f'Extra or misplaced value in "{Col.EVENT_TITLE}" column.\n'
                'It only needs one value in Row 2.',
                report_cols=[
                    Col.EVENT_TITLE,
                ],
                severity=Severity.WARNING,
            ),
            # --------------------------------------------------------------
            ValidationRule(
                id=Col.EVENT_SUBTITLE + " EXTRA VALUES",
                mask=lambda df: (
                    # Test no values in row 1 onwards:
                    df[Col.EVENT_SUBTITLE].astype("string")  #
                    .replace(r"^\s*$", pd.NA, regex=True)  #
                    .notna()
                    # Trick to force row0 = False
                    & (df.index != df.index[0])),
                issue=
                f'Extra or misplaced value in "{Col.EVENT_SUBTITLE}" column.\n'
                'It only needs one value in Row 2.',
                report_cols=[
                    Col.EVENT_SUBTITLE,
                ],
                severity=Severity.WARNING,
            ),
            # --------------------------------------------------------------
            ValidationRule(
                id=Col.EVENT_VENUE + " MISSING",
                # Test for one value in row 0.
                mask=lambda df: (
                    ~df[Col.EVENT_VENUE]  #
                    .astype("string")  #
                    .replace(r"^\s*$", pd.NA, regex=True)  #
                    .notna()
                    # First row mask
                    & (df.index == df.index[0])),
                issue=
                f'Missing "{Col.EVENT_VENUE}" in Row 2.  It\'s useful to have this.\n'
                'It appears in printouts.',
                report_cols=[
                    Col.EVENT_TITLE,
                    Col.EVENT_SUBTITLE,
                    Col.EVENT_VENUE,
                ],
                severity=Severity.WARNING,
            ),
            ValidationRule(
                id=Col.EVENT_VENUE + " EXTRA VALUES",
                mask=lambda df: (
                    # Test no values in row 1 onwards:
                    df[Col.EVENT_VENUE].astype("string")  #
                    .replace(r"^\s*$", pd.NA, regex=True)  #
                    .notna()
                    # Trick to force row0 = False
                    & (df.index != df.index[0])),
                issue=
                f'Extra or misplaced value in "{Col.EVENT_VENUE}" column.\n'
                'It only needs one value in Row 2.',
                report_cols=[
                    Col.EVENT_VENUE,
                ],
                severity=Severity.WARNING,
            ),
        ]
        run_validation(self, df, rules, strict=False)
        return

    def process(self) -> pd.DataFrame:
        """Extra processing of sheet if required.
            """
        #logger.debug(f'self.df.types \t= \n{self.df.dtypes}')
        return self.df_validated
