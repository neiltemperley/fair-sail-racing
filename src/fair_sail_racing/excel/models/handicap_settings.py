from __future__ import annotations

import logging
import sys
from dataclasses import dataclass

import pandas as pd

from ..specs.settings import HANDICAP_SETTINGS
from ..workbook import ExcelWorkbook
from .base import Sheet
from ...utils import SheetError, SheetWarning
from ...columns.canonical import Col, HandicapBlendingBalance
from ...columns.semantic import canonical
from ...columns.canonical import Col
from ..validation.engine import run_validation
from ..validation.rules import Severity, ValidationRule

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
class HandicapSettingsSheet(Sheet):

    def __post_init__(self):
        self.validate_pre_normalisation()
        super().__post_init__()  # do normalisation and validation
        self.validate_extra()
        self.process()
        if logger.level == logging.DEBUG:
            self.print_discards()

    @classmethod
    def from_workbook(cls, wb: ExcelWorkbook) -> HandicapSettingsSheet | None:
        df = wb.get_sheet(HANDICAP_SETTINGS.name)  # resolved canonical name
        if df is None:
            return None
        return cls(df,
                   wb.name,
                   sheet_name=HANDICAP_SETTINGS.name,
                   SPEC=HANDICAP_SETTINGS)

    def validate_pre_normalisation(self):
        """Validate the sheet BEFORE normalisation.
        Check for missing or extra values.
        """
        # --------------------------------------------------------------
        rules = [
            ValidationRule(
                id=Col.HANDICAP_BLENDING_BALANCE + " MISSING",
                # Test for one value in row 0.
                mask=lambda df: (
                    ~df[Col.HANDICAP_BLENDING_BALANCE]  #
                    .astype("string")  #
                    .replace(r"^\s*$", pd.NA, regex=True)  #
                    .notna()
                    # .isin(["VAL1", "VAL2"])
                    & (df.index == df.index[0])),
                issue=f'Missing "{Col.HANDICAP_BLENDING_BALANCE}" in Row 2.\n'
                f'Value should be "{HandicapBlendingBalance.RECOMMENDED}" or "{HandicapBlendingBalance.INDENTICAL}".',
                report_cols=[
                    Col.HANDICAP_BLENDING_BALANCE,
                ],
                severity=Severity.ERROR,
            ),
            ValidationRule(
                id=Col.HANDICAP_BLENDING_BALANCE + " EXTRA VALUES",
                mask=lambda df: (
                    # Test no values in row 1 onwards:
                    df[Col.HANDICAP_BLENDING_BALANCE].astype("string")  #
                    .replace(r"^\s*$", pd.NA, regex=True)  #
                    .notna()
                    # Trick to force row0 = False
                    & (df.index != df.index[0])),
                issue=
                f'Extra or misplaced value in "{Col.HANDICAP_BLENDING_BALANCE}" column.\n'
                'It only needs one value in Row 2.\n'
                f'Value should be "{HandicapBlendingBalance.RECOMMENDED}" or "{HandicapBlendingBalance.INDENTICAL}".',
                report_cols=[
                    Col.HANDICAP_BLENDING_BALANCE,
                ],
                severity=Severity.WARNING,
            ),
        ]
        run_validation(self, rules, strict=False)
        return

    def validate_extra(self):
        required_numeric = [
            Col.UP_TO_INCLUDING_RACE,
            Col.DISCARDS,
            Col.HANDICAP_ESTABLISHMENT_RACES,
        ]
        # Drop rows missing required numeric data
        self.df = self.df.dropna(subset=required_numeric)
        for col in required_numeric:
            self.df[col] = pd.to_numeric(self.df[col], errors="coerce")
        # Convert only numeric columns
        self.df[required_numeric] = self.df[required_numeric].astype(int)
        # Sort by race number
        self.df = self.df.sort_values("Up to and including Race")

    def process(self) -> pd.DataFrame:
        """After validation create extra data column.
            """
        # New column:
        self.df[Col.RACE_HANDICAP_DISCARD] = self.df[Col.DISCARDS] + self.df[
            Col.HANDICAP_ESTABLISHMENT_RACES]

        # with pd.option_context("display.max_rows", None, "display.max_columns", None, "display.width", 0, "display.max_colwidth", None, "display.precision", 3, "display.expand_frame_repr", False): # yapf: disable
        #     logger.debug(f'self.df \t= \n{self.df}')
        #     logger.debug(f'df.types \t= \n{self.df.dtypes}')
        return self.df



    def get_discards_allowed(self, race_count: int,
                           #is_handicap: bool = False
                             )-> tuple[int, int]:

        """Lookup number of discards permitted matching race_count.

        :param race_count: Number of races
        :param is_handicap: True if looking for handicap data
        :returns: tuple: total_discards, handicap establishment race discards

        """
        # logger.debug(f'race_count \t= {race_count}')
        up_to = Col.UP_TO_INCLUDING_RACE
        df_sorted = self.df.sort_values(up_to)
        if not df_sorted.empty and race_count > df_sorted[up_to].iloc[-1]:
            logger.debug(f"Requested number of races = {race_count}. This exceeds values in column \"Discards\".", stack_info=True)
            non_her_discards = df_sorted[canonical(Col.DISCARDS)].iloc[-1]
            her_discards = df_sorted[canonical(Col.HANDICAP_ESTABLISHMENT_RACES)].iloc[-1]
        else:
            mask = df_sorted[up_to] >= race_count # only those >= race_count
            # with pd.option_context("display.max_rows", None, "display.max_columns", None, "display.width", 0, "display.max_colwidth", None, "display.precision", 3, "display.expand_frame_repr", False): # yapf: disable
            #     logger.debug(f'race_count \t= {race_count} [-]')
            #     logger.debug(f'df_sorted \t= \n{df_sorted}')
            #     logger.debug(f'mask \t=\n{mask}')
            if not mask.any():
                raise SheetError(
                    f"Problem looking up matching number of discards in column \"Discards\"\n"
                    f"when number of races is {race_count} in column \"Up to and including Race\".",
                    workbook_name=self.workbook_name,
                    sheet_name=self.sheet_name,
                )
            non_her_discards = df_sorted.loc[mask, canonical(Col.DISCARDS)].iloc[0] # first on list
            her_discards = df_sorted.loc[mask, canonical(Col.HANDICAP_ESTABLISHMENT_RACES)].iloc[0] # first on list

        total_discards = non_her_discards + her_discards
        logger.debug(f'Handicap: race_count = {race_count}, her_discards = {her_discards}; discards = {non_her_discards}.')
        return total_discards, her_discards

    def print_discards(self):
        """Print the discards as a simple table for checking.

        :param is_handicap: if True show handicap discards else scratch.
        :returns: None

        """
        #
        lines: list[str] = []
        lines.append(f'{"N Races":>12}\t{"N HERs":>10}\t{"N Total Discards":>16}')
        for n in range(1,10+1):
            n_total_discards, n_her_required = self.get_discards_allowed(n)
            line = f'{n:12d}\t{n_her_required:10d}\t{n_total_discards:16d}'
            lines.append(line)
        s = "\n".join(lines)
        logger.debug(f'\nHandicap Races: HER and Discard Pattern\n{s}')
