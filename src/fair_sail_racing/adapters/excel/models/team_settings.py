# Copyright (c) 2025-2026 Neil Temperley
# SPDX-License-Identifier: MIT
# See the LICENSE file in the project root for full license text.
# https://github.com/neiltemperley/fair-sail-racing

from __future__ import annotations

import logging
import sys
from dataclasses import dataclass

import pandas as pd
from fair_sail_racing.schema import Col
from fair_sail_racing.utils import SheetError

from ..specs.team_settings import TEAM_SETTINGS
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
class TeamSettingsSheet(Sheet):

    def __post_init__(self):
        super().__post_init__()
        self.issues.report()
        self.df_validated = self.process(self.df_validated)
        logger.debug('self.df_validated       \t= \n%s', self.df_validated.to_string(max_rows=14, float_format=lambda x: f"{x:.3f}")) # yapf: disable
        logger.debug(f"self.df_validated.types\t=\n{self.df_validated.dtypes}")
        if logger.level == logging.DEBUG:
            self.print_discards()
        return

    @classmethod
    def from_workbook(cls, wb: ExcelWorkbook) -> TeamSettingsSheet:
        """Create the object using this method
        :param wb: 
        :returns: object
        """
        df = wb.get_sheet(TEAM_SETTINGS.name)  # resolved canonical name
        if df is None:
            df = pd.DataFrame()
        return cls(df,
                   wb.name,
                   sheet_name=TEAM_SETTINGS.name,
                   sheet_spec=TEAM_SETTINGS)

    @property
    def team_size(self) -> int:
        team_size = self.df_validated.iloc[0][Col.TEAM_SIZE]
        return team_size

    @property
    def n_teams_per_race(self) -> int:
        n_teams_per_race = self.df_validated.iloc[0][Col.N_TEAMS_PER_RACE]
        return n_teams_per_race

    def validate_raw_data(self, df: pd.DataFrame) -> pd.DataFrame:
        """Validate column data.
        Check for missing or extra values.
        """
        # Classify the data types in each cell of a race sheet.
        # df_types = df_classify_cell_types(df, self.sheet_spec)

        # df with junk rows and columns ignored:
        df = self.df_data_rows(df)

        # logger.debug('df \t= \n%s', df.to_string(max_rows=14, float_format=lambda x: f"{x:.3f}")) # yapf: disable

        # ==============================================================
        # masks to show errors in columns:
        rules = [
            # --------------------------------------------------------------
            # Identify strings or floating point, real numbers:
            ValidationRule(
                id=Col.TEAM_SIZE + " MISSING",
                # Test for one value in row 0.
                error_mask=lambda df: (
                    df[Col.TEAM_SIZE].isna()
                    # First row mask
                    & (df.index == df.index[0])),
                issue=f'Missing integer value for "{Col.TEAM_SIZE}" in Row 2.',
                report_cols=[
                    Col.TEAM_SIZE,
                ],
                severity=Severity.ERROR,
            ),
            ValidationRule(
                id=Col.TEAM_SIZE + " WHOLE NUMBER",
                # Test for one value in row 0.
                error_mask=lambda df: (
                    pd.to_numeric(df[Col.TEAM_SIZE], errors="coerce").mod(1).ne(0)  # type: ignore 
                    # First row mask
                    & (df.index == df.index[0])),
                issue=f'"{Col.TEAM_SIZE}" must be an integer.',
                report_cols=[
                    Col.TEAM_SIZE,
                ],
                severity=Severity.ERROR,
            ),
            ValidationRule(
                id=Col.TEAM_SIZE + " EXTRA VALUES",
                error_mask=lambda df: (
                    # Test no values in row 1 onwards:
                    df[Col.TEAM_SIZE].notna()
                    # Trick to force row0 = False
                    & (df.index != df.index[0])),
                issue=f'Extra or misplaced value in "{Col.TEAM_SIZE}" column.\n'
                'It only needs one value in Row 2.',
                report_cols=[
                    Col.TEAM_SIZE,
                ],
                severity=Severity.ERROR,
            ),
            # --------------------------------------------------------------
            # Identify strings or floating point, real numbers:
            ValidationRule(
                id=Col.N_TEAMS_PER_RACE + " MISSING",
                # Test for one value in row 0.
                error_mask=lambda df: (
                    df[Col.N_TEAMS_PER_RACE].isna()
                    # First row mask
                    & (df.index == df.index[0])),
                issue=f'Missing integer value for "{Col.N_TEAMS_PER_RACE}" in Row 2.',
                report_cols=[
                    Col.N_TEAMS_PER_RACE,
                ],
                severity=Severity.ERROR,
            ),
            ValidationRule(
                id=Col.N_TEAMS_PER_RACE + " WHOLE NUMBER",
                # Test for one value in row 0.
                error_mask=lambda df: (
                    pd.to_numeric(df[Col.N_TEAMS_PER_RACE], errors="coerce").mod(1).ne(0)  # type: ignore 
                    # First row mask
                    & (df.index == df.index[0])),
                issue=f'"{Col.N_TEAMS_PER_RACE}" must be an integer.',
                report_cols=[
                    Col.N_TEAMS_PER_RACE,
                ],
                severity=Severity.ERROR,
            ),
            ValidationRule(
                id=Col.N_TEAMS_PER_RACE + " EXTRA VALUES",
                error_mask=lambda df: (
                    # Test no values in row 1 onwards:
                    df[Col.N_TEAMS_PER_RACE].notna()
                    # Trick to force row0 = False
                    & (df.index != df.index[0])),
                issue=f'Extra or misplaced value in "{Col.N_TEAMS_PER_RACE}" column.\n'
                'It only needs one value in Row 2.',
                report_cols=[
                    Col.N_TEAMS_PER_RACE,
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
                id=Col.DISCARD_TEAM_SCRATCH + " WHOLE NUMBER",
                error_mask=lambda df: (
                    self.mask_to_last_value(df[Col.DISCARD_TEAM_SCRATCH]) &
                    pd.to_numeric(df[Col.DISCARD_TEAM_SCRATCH], errors="coerce").mod(1).ne(0)  # type: ignore 
                ),
                issue=f'"{Col.DISCARD_TEAM_SCRATCH}" must be an integer.',
                report_cols=[
                    Col.DISCARD_TEAM_SCRATCH,
                ],
                severity=Severity.ERROR,
            ),
            # --------------------------------------------------------------
            # Must have matching entries for these columns.
             ValidationRule(
                id=Col.UP_TO_INCLUDING_RACE + " MISSING",
                error_mask=lambda df: (
                    df[Col.UP_TO_INCLUDING_RACE].isna() &
                    df[Col.DISCARD_TEAM_SCRATCH].notna()),
                issue=f'"{Col.UP_TO_INCLUDING_RACE}" value missing.',
                report_cols=[
                    Col.UP_TO_INCLUDING_RACE,
                    Col.DISCARD_TEAM_SCRATCH,
                ],
                severity=Severity.ERROR,
            ),
            ValidationRule(
                id=Col.DISCARD_TEAM_SCRATCH + " MISSING",
                error_mask=lambda df: (
                    df[Col.UP_TO_INCLUDING_RACE].notna() &
                    df[Col.DISCARD_TEAM_SCRATCH].isna()),
                issue=f'"{Col.DISCARD_TEAM_SCRATCH}" value missing.',
                report_cols=[
                    Col.UP_TO_INCLUDING_RACE,
                    Col.DISCARD_TEAM_SCRATCH,
                ],
                severity=Severity.ERROR,
            ),
        ] # yapf: disable
        # --------------------------------------------------------------
        # Numeric pairs:
        # required_numeric = [
        #      Col.UP_TO_INCLUDING_RACE, Col.DISCARD_TEAM_SCRATCH]
        # # Drop rows missing required numeric data
        # df = df.dropna(subset=required_numeric)
        # for col in required_numeric:
        #     df[col] = pd.to_numeric(df[col], errors="coerce")
        # # Convert only numeric columns
        # df[required_numeric] = df[required_numeric].astype(int)
        # # Sort by race number
        # df = df.sort_values(Col.UP_TO_INCLUDING_RACE)

        # logger.debug('df \t= \n%s', df.to_string(max_rows=14, float_format=lambda x: f"{x:.3f}")) # yapf: disable
        return run_validation(self, df, rules, strict=False)

    def process(self, df: pd.DataFrame) -> pd.DataFrame:
        """After validation, force column types."""
        df = df.copy()
        int_columns = [
            Col.UP_TO_INCLUDING_RACE,
            Col.DISCARD_TEAM_SCRATCH,
            Col.TEAM_SIZE
        ]
        df[int_columns] = df[int_columns].astype("Int64")
        return df

    def get_scratch_discards_allowed(
        self,
        race_count: int,
        # is_handicap: bool = False
    ) -> int:
        """Lookup number of discards permitted matching race_count.

        :param race_count: Number of races
        :param is_handicap: True if looking for handicap data
        :returns: int no of discards

        """
        # logger.debug(f'race_count \t= {race_count}') # yapf: disable

        df_sorted = self.df_validated.sort_values(Col.UP_TO_INCLUDING_RACE)
        mask = df_sorted[Col.UP_TO_INCLUDING_RACE] >= race_count
        # logger.debug(f'race_count \t= {race_count} [-]')
        # logger.debug(f'df_sorted \t= \n{df_sorted}')
        # logger.debug(f'mask \t=\n{mask}')
        if not mask.any():
            raise SheetError(
                f"Problem looking up matching number of discards in column \"{Col.DISCARDS}\"\n"
                f"when number of races is {race_count} in column \"Up to and including Race\".",
                workbook_name=self.workbook_name,
                sheet_name=self.sheet_name,
            )
        discard = df_sorted.loc[mask, Col.DISCARD_TEAM_SCRATCH].iloc[0]  # first on list
        logger.debug(f'race_count = {race_count}, discards = {discard}.')
        return discard

    def print_discards(self):
        """Print the discards as a simple table for checking.

        :param is_handicap: if True show handicap discards else scratch.
        :returns: None

        """
        #
        lines: list[str] = []
        lines.append(f'{"N Races":>7}\t{"N Discards":>10}')
        # Print up to 12 values:
        max = min(12, self.df_validated[Col.UP_TO_INCLUDING_RACE].max())
        for n in range(1, max + 1):
            n_discards = float(self.get_scratch_discards_allowed(n))
            line = f'{n:7d}\t{n_discards:10.0f}'
            lines.append(line)
        s = "\n".join(lines)
        logger.debug(f'\nTeam Discards\n{s}')
        return
