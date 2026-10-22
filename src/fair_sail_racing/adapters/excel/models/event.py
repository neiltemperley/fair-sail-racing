from __future__ import annotations

import logging
import sys
from dataclasses import dataclass

import pandas as pd
from fair_sail_racing.schema import Col

from ..specs.event import EVENT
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
# logger.setLevel(logging.DEBUG)  # DEBUG, INFO, WARNING, ERROR
# ##############################################################


@dataclass
class EventSheet(Sheet):

    def __post_init__(self):
        super().__post_init__()
        self.issues.report()
        logger.debug('self.df_validated       \t= \n%s', self.df_validated.to_string(max_rows=14, float_format=lambda x: f"{x:.3f}")) # yapf: disable
        logger.debug(f"self.df_validated.types\t=\n{self.df_validated.dtypes}")
        return

    @classmethod
    def from_workbook(cls, wb: ExcelWorkbook) -> EventSheet:
        df = wb.get_sheet(EVENT.name)  # resolved canonical name
        if df is None:
            df = pd.DataFrame()
        return cls(df, wb.name, sheet_name=EVENT.name, sheet_spec=EVENT)

    @property
    def title(self):
        """Get title as string for rendering.
        Note: None will render as an empty string.
        :returns: string or None
        """
        value = self.df_validated.iloc[0][Col.EVENT_TITLE]
        return str(value) if pd.notna(value) else None

    @property
    def sub_title(self):
        value = self.df_validated.iloc[0][Col.EVENT_SUBTITLE]
        return str(value) if pd.notna(value) else None

    @property
    def venue(self):
        value = self.df_validated.iloc[0][Col.EVENT_VENUE]
        return str(value) if pd.notna(value) else None

    @property
    def description(self):
        """Create an event description.
        Used in write-back column help.
        :returns: description string.
        """
        event_text = "\n".join(
            filter(None, (
                "From event:\n"
                f"{self.title}" if self.title else None,
                self.sub_title,
                f"{self.venue}" if self.venue else None,
            )))
        return event_text

    def validate_normalised_column_data(self,
                                        df: pd.DataFrame) -> pd.DataFrame:
        """Validate the sheet BEFORE normalisation.
        Check for missing or extra values.
        """
        # Classify the data types in each cell of a race sheet.
        df_types = df_classify_cell_types(df, self.sheet_spec)

        # df with junk rows and columns ignored:
        df = self.df_data_rows(df)
        # --------------------------------------------------------------
        rules = [
            ValidationRule(
                id=Col.EVENT_TITLE + " MISSING",
                # Test for one value in row 0.
                error_mask=lambda df: (
                    df[Col.EVENT_TITLE].isna()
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
                error_mask=lambda df: (
                    # Test no values in row 1 onwards:
                    df[Col.EVENT_TITLE].notna()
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
                error_mask=lambda df: (
                    # Test no values in row 1 onwards:
                    df[Col.EVENT_SUBTITLE].notna()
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
                error_mask=lambda df: (
                    ~df[Col.EVENT_VENUE].notna()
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
                error_mask=lambda df: (
                    # Test no values in row 1 onwards:
                    df[Col.EVENT_VENUE].notna()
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
            # --------------------------------------------------------------
        ] # yapf: disable
        return run_validation(self, df, rules, strict=False)
