from __future__ import annotations

import logging
import sys
from dataclasses import dataclass

import pandas as pd
from fair_sail_racing.schema import Col
from fair_sail_racing.utils import SheetError

from ..specs.settings import SCRATCH_SETTINGS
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
class ScratchSettingsSheet(Sheet):

    def __post_init__(self):
        df = self.normalise_to_canonical_column_names(self.df_raw)
        df = self.validate_column_schema(df)
        df = self.run_validatation_fns(df)
        df = self.run_data_normalisation_fns(df)
        df = self.validate_normalised_column_data(df)
        df = self.validate_extra(df)
        self.df_validated = df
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
        """Validate the sheet BEFORE normalisation.
        Check for missing or extra values.
        """
        logger.warning('FIXME: Work to do here? Is validation done elsewhere?')
        # Discard-related data is validated elsewhere.

        df_validated = df.copy()
        # --------------------------------------------------------------
        required_numeric = [Col.UP_TO_INCLUDING_RACE, Col.DISCARDS]
        # Drop rows missing required numeric data
        df_validated = df_validated.dropna(subset=required_numeric)
        for col in required_numeric:
            df_validated[col] = pd.to_numeric(df_validated[col],
                                              errors="coerce")
        # Convert only numeric columns
        df_validated[required_numeric] = df_validated[required_numeric].astype(
            int)
        # Sort by race number
        df_validated = df_validated.sort_values(Col.UP_TO_INCLUDING_RACE)
        # --------------------------------------------------------------

        return df_validated

    def validate_extra(self, df: pd.DataFrame) -> pd.DataFrame:
        df_validated = df.copy()
        # required_numeric = [Col.UP_TO_INCLUDING_RACE, Col.DISCARDS]
        # # Drop rows missing required numeric data
        # df_validated = df_validated.dropna(subset=required_numeric)
        # for col in required_numeric:
        #     df_validated[col] = pd.to_numeric(df_validated[col],
        #                                       errors="coerce")

        # # Convert only numeric columns
        # df_validated[required_numeric] = df_validated[required_numeric].astype(
        #     int)
        # # Sort by race number
        # df_validated = df_validated.sort_values(Col.UP_TO_INCLUDING_RACE)
        return df_validated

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
                f"when number of races is {race_count} in column \"Up to and including Race\".",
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
        for n in range(1, 10 + 1):
            n_discards = self.get_discards_allowed(n)
            line = f'{n:7d}\t{n_discards:10d}'
            lines.append(line)
        s = "\n".join(lines)
        # logger.debug(f'\n{"Scratch"} Discards\n{s}')
        return
