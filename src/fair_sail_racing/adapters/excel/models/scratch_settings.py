from __future__ import annotations

import logging
import sys
from dataclasses import dataclass

import pandas as pd
from fair_sail_racing.schema import Col
from fair_sail_racing.utils import SheetError

from ..specs.scratch_settings import SCRATCH_SETTINGS
from ..validation.engine import run_validation
from ..validation.rules import Severity, ValidationRule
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
class ScratchSettingsSheet(Sheet):

    def __post_init__(self):
        super().__post_init__()
        self.issues.report()
        self.df_validated = self.process(self.df_validated)
        logger.debug('self.df_validated \t= \n%s', self.df_validated.to_string(max_rows=14, float_format=lambda x: f"{x:.3f}")) # yapf: disable
        logger.debug(f"self.df_validated.types\t=\n{self.df_validated.dtypes}")
        if logger.level == logging.DEBUG:
            self.print_discards()
        return

    @classmethod
    def from_workbook(cls, wb: ExcelWorkbook) -> ScratchSettingsSheet:
        df = wb.get_sheet(SCRATCH_SETTINGS.name)  # resolved canonical name
        if df is None:
            df = pd.DataFrame()
        return cls(df,
                   wb.name,
                   sheet_name=SCRATCH_SETTINGS.name,
                   sheet_spec=SCRATCH_SETTINGS)

    def validate_normalised_column_data(self,
                                        df: pd.DataFrame) -> pd.DataFrame:
        """Validate column data.
        Check for missing or extra values.
        """
        logger.warning('FIXME: Work to do here? Is validation done elsewhere?')
        # Discard-related data is validated elsewhere.

        df = df.copy()
        # ==============================================================
        # masks to show errors in columns:
        rules = [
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
                id=Col.DISCARDS + " WHOLE NUMBER",
                error_mask=lambda df: (
                    self.mask_to_last_value(df[Col.DISCARDS]) &
                    pd.to_numeric(df[Col.DISCARDS], errors="coerce").mod(1).ne(0)  # type: ignore 
                ),
                issue=f'"{Col.DISCARDS}" must be an integer.',
                report_cols=[
                    Col.DISCARDS,
                ],
                severity=Severity.ERROR,
             ),
            # --------------------------------------------------------------
            # Must have matching entries for these columns.
            ValidationRule(
                id=Col.UP_TO_INCLUDING_RACE + " MISSING",
                error_mask=lambda df: (
                    df[Col.UP_TO_INCLUDING_RACE].isna() &
                    df[Col.DISCARDS].notna()),
                issue=f'"{Col.UP_TO_INCLUDING_RACE}" value missing.',
                report_cols=[
                    Col.UP_TO_INCLUDING_RACE,
                    Col.DISCARDS,
                ],
                severity=Severity.ERROR,
            ),
            ValidationRule(
                id=Col.DISCARDS + " MISSING",
                error_mask=lambda df: (
                    df[Col.UP_TO_INCLUDING_RACE].notna() &
                    df[Col.DISCARDS].isna()),
                issue=f'"{Col.DISCARDS}" value missing.',
                report_cols=[
                    Col.UP_TO_INCLUDING_RACE,
                    Col.DISCARDS,
                ],
                severity=Severity.ERROR,
            ),
            # --------------------------------------------------------------
        ] # yapf: disable
        # ==============================================================

        # required_numeric = [Col.UP_TO_INCLUDING_RACE, Col.DISCARDS]
        # # Drop rows missing required numeric data
        # df = df.dropna(subset=required_numeric)
        # for col in required_numeric:
        #     df[col] = pd.to_numeric(df[col], errors="coerce")
        # # Convert only numeric columns
        # df[required_numeric] = df[required_numeric].astype(int)
        # # Sort by race number
        # df = df.sort_values(Col.UP_TO_INCLUDING_RACE)
        # logger.debug('df \t= \n%s', df.to_string(max_rows=14, float_format=lambda x: f"{x:.3f}")) # yapf: disable
        # --------------------------------------------------------------

        return run_validation(self, df, rules, strict=False)

    def process(self, df: pd.DataFrame) -> pd.DataFrame:
        """After validation, force column types."""
        df = df.copy()
        int_columns = [
            Col.UP_TO_INCLUDING_RACE,
            Col.DISCARDS,
        ]
        df[int_columns] = df[int_columns].astype("Int64")
        return df

    def get_discards_allowed(
        self,
        race_count: int,
        # is_handicap: bool = False
    ) -> int:
        """Lookup number of discards permitted matching race_count.

        :param race_count: Number of races
        :param is_handicap: True if looking for handicap data
        :returns: int no of discards

        """
        df_sorted = self.df_validated.sort_values(Col.UP_TO_INCLUDING_RACE)
        mask = df_sorted[Col.UP_TO_INCLUDING_RACE] >= race_count
        # logger.debug(f'race_count \t= {race_count} [-]')
        # logger.debug(f'df_sorted \t= \n{df_sorted}')
        # logger.debug(f'mask \t=\n{mask}')
        if not mask.any():
            raise SheetError(
                f"Problem looking up matching number of discards in column \"{Col.DISCARDS}\"\n"
                f"when number of races is {race_count} in column \"{Col.UP_TO_INCLUDING_RACE}\".",
                workbook_name=self.workbook_name,
                sheet_name=self.sheet_name,
            )
        discard = df_sorted.loc[mask, Col.DISCARDS].iloc[0]  # first on list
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
        # Print up to 12 values:
        max = min(12, self.df_validated[Col.UP_TO_INCLUDING_RACE].max())
        for n in range(1, max + 1):
            n_discards = self.get_discards_allowed(n)
            line = f'{n:7d}\t{n_discards:10d}'
            lines.append(line)
        s = "\n".join(lines)
        logger.debug(f'\n{"Scratch"} Discards\n{s}')
        return
