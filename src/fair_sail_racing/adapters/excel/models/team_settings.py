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
class TeamSettingsSheet(Sheet):

    def __post_init__(self):
        logger.debug('self.df_raw \t= \n%s', self.df_raw.to_string(max_rows=14, float_format=lambda x: f"{x:.3f}")) # yapf: disable
        df = self.normalise_to_canonical_column_names(self.df_raw)
        df = self.validate_column_schema(df)
        df = self.run_data_validatation_fns(df)
        df = self.run_data_normalisation_fns(df)
        df = self.validate_normalised_column_data(df)
        self.df_validated = df
        if logger.level == logging.DEBUG:
            self.print_discards()
        logger.warning('FIXME: Remove breakpoint()!')
        breakpoint()  #### FIXME BREAKPOINT #### yapf: disable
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

    def validate_normalised_column_data(self,
                                        df: pd.DataFrame) -> pd.DataFrame:
        """Validate column data.
        Check for missing or extra values.
        """
        df = df.copy()
        # logger.debug('df \t= \n%s', df.to_string(max_rows=14, float_format=lambda x: f"{x:.3f}")) # yapf: disable
        # --------------------------------------------------------------
        # ==============================================================
        # masks to show errors in columns:
        rules = [
            # --------------------------------------------------------------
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
                severity=Severity.WARNING,
            ),
            ValidationRule(
                id=Col.TEAM_SIZE + " WHOLE NUMBER",
                # Test for one value in row 0.
                error_mask=lambda df: (
                    (pd.to_numeric(df[Col.TEAM_SIZE], errors="coerce") % 1 != 0)  # type: ignore 
                    # First row mask
                    & (df.index == df.index[0])),
                issue=f'"{Col.TEAM_SIZE}" must be an integer.',
                report_cols=[
                    Col.TEAM_SIZE,
                ],
                severity=Severity.WARNING,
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
                severity=Severity.WARNING,
            ),
            # --------------------------------------------------------------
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
                severity=Severity.WARNING,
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
                severity=Severity.WARNING,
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
        #logger.debug(f'is_handicap {is_handicap}, race_count = {race_count}, discards = {discard}.')
        return discard

    def print_discards(self):
        """Print the discards as a simple table for checking.

        :param is_handicap: if True show handicap discards else scratch.
        :returns: None

        """
        #
        lines: list[str] = []
        lines.append(f'{"N Races":>7}\t{"N Discards":>10}')
        for n in range(1, 10 + 1):
            n_discards = float(self.get_scratch_discards_allowed(n))
            line = f'{n:7d}\t{n_discards:10.0f}'
            lines.append(line)
        s = "\n".join(lines)
        logger.debug(f'\n{"Scratch"} Discards\n{s}')
        return
