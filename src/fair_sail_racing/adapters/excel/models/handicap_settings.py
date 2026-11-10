# Copyright (c) 2025-2026 Neil Temperley
# SPDX-License-Identifier: MIT
# See the LICENSE file in the project root for full license text.
# https://github.com/neiltemperley/fair-sail-racing

from __future__ import annotations

import logging
import sys
from dataclasses import dataclass

import pandas as pd
from fair_sail_racing.schema import Col, HandicapBlendingBalance, canonical
from fair_sail_racing.utils import SheetError

from ..specs.handicap_settings import HANDICAP_SETTINGS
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
class HandicapSettingsSheet(Sheet):

    def __post_init__(self):
        super().__post_init__()
        self.issues.report()
        self.df_validated = self.process(self.df_validated)
        logger.debug('self.df_validated       \t= \n%s', self.df_validated.to_string(max_rows=14, float_format=lambda x: f"{x:.3f}")) # yapf: disable
        logger.debug(f"self.df_validated.types\t=\n{self.df_validated.dtypes}")
        if logger.level == logging.DEBUG:
            self.print_discards()

    @classmethod
    def from_workbook(cls, wb: ExcelWorkbook) -> HandicapSettingsSheet:
        df = wb.get_sheet(HANDICAP_SETTINGS.name)  # resolved canonical name
        if df is None:
            df = pd.DataFrame()
        return cls(df,
                   wb.name,
                   sheet_name=HANDICAP_SETTINGS.name,
                   sheet_spec=HANDICAP_SETTINGS)

    def validate_raw_data(self, df: pd.DataFrame):
        """Validate the sheet BEFORE normalisation.
        Check for missing or extra values.
        """
        # Classify the data types in each cell of a race sheet.
        # df_types = df_classify_cell_types(df, self.sheet_spec)

        # df with junk rows and columns ignored:
        df = self.df_data_rows(df)

        # ==============================================================
        rules = [
            ValidationRule(
                id=Col.HANDICAP_BLENDING_BALANCE + " MISSING",
                # Test for one value in row 0.
                error_mask=lambda df: (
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
                error_mask=lambda df: (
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
            ValidationRule(
                id=Col.HANDICAP_BLENDING_BALANCE + " UNRECOGNISED",
                # Test for one value in row 0.
                error_mask=lambda df: (  #
                    (df.index == df.index[0])
                    & ~df[Col.HANDICAP_BLENDING_BALANCE]  #
                    .astype("string")  #
                    .isin([
                        HandicapBlendingBalance.RECOMMENDED.value,
                        HandicapBlendingBalance.INDENTICAL.value
                    ])),
                issue=
                f'Unrecognised "{Col.HANDICAP_BLENDING_BALANCE}" in Row 2.\n'
                f'Value should be "{HandicapBlendingBalance.RECOMMENDED}" or "{HandicapBlendingBalance.INDENTICAL}".',
                report_cols=[
                    Col.HANDICAP_BLENDING_BALANCE,
                ],
                severity=Severity.ERROR,
            ),
            # --------------------------------------------------------------
            # Identify strings or floating point, real numbers:
            ValidationRule(
                id=Col.UP_TO_INCLUDING_RACE + " WHOLE NUMBER",
                error_mask=lambda df: (
                    self.mask_to_last_value(df[Col.UP_TO_INCLUDING_RACE]) &
                    pd.to_numeric(df[Col.UP_TO_INCLUDING_RACE], errors="coerce").mod(1).ne(0)  # type: ignore 
                ),
                issue=f'"{Col.UP_TO_INCLUDING_RACE}" must be an integer.',
                report_cols=[
                    Col.UP_TO_INCLUDING_RACE,
                ],
                severity=Severity.ERROR,
            ),
            ValidationRule(
                id=Col.HANDICAP_ESTABLISHMENT_RACES + " WHOLE NUMBER",
                error_mask=lambda df: (
                    self.mask_to_last_value(df[Col.HANDICAP_ESTABLISHMENT_RACES]) &
                    pd.to_numeric(df[Col.HANDICAP_ESTABLISHMENT_RACES], errors="coerce").mod(1).ne(0)  # type: ignore 
                ),
                issue=f'"{Col.HANDICAP_ESTABLISHMENT_RACES}" must be an integer.',
                report_cols=[
                    Col.HANDICAP_ESTABLISHMENT_RACES,
                ],
                severity=Severity.ERROR,
            ),
            ValidationRule(
                id=Col.ADDITIONAL_DISCARDS + " WHOLE NUMBER",
                error_mask=lambda df: (
                    self.mask_to_last_value(df[Col.ADDITIONAL_DISCARDS]) &
                    pd.to_numeric(df[Col.ADDITIONAL_DISCARDS], errors="coerce").mod(1).ne(0)  # type: ignore 
                ),
                issue=f'"{Col.ADDITIONAL_DISCARDS}" must be an integer.',
                report_cols=[
                    Col.ADDITIONAL_DISCARDS,
                ],
                severity=Severity.ERROR,
            ),
            # --------------------------------------------------------------
            # Must have matching entries for these columns.
            ValidationRule(
                id=Col.UP_TO_INCLUDING_RACE + " MISSING",
                error_mask=lambda df: (
                    df[Col.UP_TO_INCLUDING_RACE].isna() &
                    (df[Col.HANDICAP_ESTABLISHMENT_RACES].notna() |
                     df[Col.ADDITIONAL_DISCARDS].notna())
                ),
                issue=f'"{Col.UP_TO_INCLUDING_RACE}" value missing.',
                report_cols=[
                    Col.UP_TO_INCLUDING_RACE,
                    Col.HANDICAP_ESTABLISHMENT_RACES,
                    Col.ADDITIONAL_DISCARDS,
                ],
                severity=Severity.ERROR,
            ),
            ValidationRule(
                id=Col.HANDICAP_ESTABLISHMENT_RACES + " MISSING",
                error_mask=lambda df: (
                    df[Col.HANDICAP_ESTABLISHMENT_RACES].isna() &
                    (df[Col.UP_TO_INCLUDING_RACE].notna() |
                     df[Col.ADDITIONAL_DISCARDS].notna())
                ),
                issue=f'"{Col.HANDICAP_ESTABLISHMENT_RACES}" value missing.',
                report_cols=[
                    Col.UP_TO_INCLUDING_RACE,
                    Col.HANDICAP_ESTABLISHMENT_RACES,
                    Col.ADDITIONAL_DISCARDS,
                ],
                severity=Severity.ERROR,
            ),
            ValidationRule(
                id=Col.ADDITIONAL_DISCARDS + " MISSING",
                error_mask=lambda df: (
                    df[Col.ADDITIONAL_DISCARDS].isna() &
                    (df[Col.UP_TO_INCLUDING_RACE].notna() |
                     df[Col.HANDICAP_ESTABLISHMENT_RACES].notna())
                ),
                issue=f'"{Col.ADDITIONAL_DISCARDS}" value missing.',
                report_cols=[
                    Col.UP_TO_INCLUDING_RACE,
                    Col.HANDICAP_ESTABLISHMENT_RACES,
                    Col.ADDITIONAL_DISCARDS,
                ],
                severity=Severity.ERROR,
            ),
            # --------------------------------------------------------------
        ] # yapf: disable
        return run_validation(self, df, rules, strict=False)

    def process(self, df: pd.DataFrame) -> pd.DataFrame:
        """After validation, force column types."""
        df = df.copy()
        int_columns = [
            Col.UP_TO_INCLUDING_RACE,
            Col.HANDICAP_ESTABLISHMENT_RACES,
            Col.ADDITIONAL_DISCARDS,
        ]
        df[int_columns] = df[int_columns].astype("Int64")
        # New column:
        df[Col.DISCARD_HANDICAP] = (
            df[Col.ADDITIONAL_DISCARDS] +  #
            df[Col.HANDICAP_ESTABLISHMENT_RACES])
        return df

    def get_discards_allowed(
        self,
        race_count: int,
        #is_handicap: bool = False
    ) -> tuple[int, int]:
        """Lookup number of discards permitted matching race_count.

        :param race_count: Number of races
        :param is_handicap: True if looking for handicap data
        :returns: tuple: total_discards, handicap establishment race discards

        """
        # logger.debug(f'race_count \t= {race_count}')
        up_to = Col.UP_TO_INCLUDING_RACE
        df_sorted = self.df_validated.sort_values(up_to)
        if not df_sorted.empty and race_count > df_sorted[up_to].iloc[-1]:
            logger.debug(
                f"Requested number of races = {race_count}. This exceeds values in column \"Discards\".",
                stack_info=True)
            non_her_discards = df_sorted[canonical(
                Col.ADDITIONAL_DISCARDS)].iloc[-1]
            her_discards = df_sorted[canonical(
                Col.HANDICAP_ESTABLISHMENT_RACES)].iloc[-1]
        else:
            mask = df_sorted[up_to] >= race_count  # only those >= race_count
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
            non_her_discards = df_sorted.loc[mask, canonical(Col.ADDITIONAL_DISCARDS)].iloc[0] # first on list
            her_discards = df_sorted.loc[mask, canonical(Col.HANDICAP_ESTABLISHMENT_RACES)].iloc[0] # first on list

        total_discards = non_her_discards + her_discards
        # logger.debug(f'Handicap: race_count = {race_count}, her_discards = {her_discards}; discards = {non_her_discards}.')
        return total_discards, her_discards

    def print_discards(self):
        """Print the discards as a simple table for checking.

        :param is_handicap: if True show handicap discards else scratch.
        :returns: None

        """
        #
        lines: list[str] = []
        lines.append(f'{"N Races":>12}\t{"N HERs":>10}\t{"N Total Discards":>16}')
        # Print up to 12 values:
        max = min(12, self.df_validated[Col.UP_TO_INCLUDING_RACE].max())
        for n in range(1, max + 1):
            n_total_discards, n_her_required = self.get_discards_allowed(n)
            line = f'{n:12d}\t{n_her_required:10d}\t{n_total_discards:16d}'
            lines.append(line)
        s = "\n".join(lines)
        logger.debug(f'\nHandicap Races: HER and Discard Pattern\n{s}')
        return
