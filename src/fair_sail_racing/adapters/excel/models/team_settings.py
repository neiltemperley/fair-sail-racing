from __future__ import annotations

import logging
import sys
from dataclasses import dataclass

import pandas as pd
from fair_sail_racing.schema import Col
from fair_sail_racing.utils import SheetError

from ..specs.settings import TEAM_SETTINGS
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
        df_pre_normal = self.to_canonical_column_names(self.df_raw)
        self.validate_data_pre_normalisation(df_pre_normal)
        self.normalise_and_validate_data(df_pre_normal)
        self.df_validated = self.validate_extra()
        self.df_validated = self.process()
        if logger.level == logging.DEBUG:
            self.print_discards()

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

    def validate_data_pre_normalisation(self,
                                        df: pd.DataFrame) -> pd.DataFrame:
        """Validate the sheet BEFORE normalisation.
        Check for missing or extra values.
        """
        logger.warning(
            'FIXME: Work to do here? See handicap_settings.py event.py!')
        return df

    def validate_extra(self) -> pd.DataFrame:
        df_validated = self.df_validated.copy()
        required_numeric = [Col.UP_TO_INCLUDING_RACE, Col.DISCARD_TEAM_SCRATCH]
        # Drop rows missing required numeric data
        df_validated = df_validated.dropna(subset=required_numeric)
        for col in required_numeric:
            df_validated[col] = pd.to_numeric(df_validated[col],
                                              errors="coerce")

        # logger.debug(
        #     f'df_validated[required_numeric] \t= \n{df_validated[required_numeric]}'
        # )

        # Convert only numeric columns
        df_validated[required_numeric] = df_validated[required_numeric].astype(
            int)
        # Sort by race number
        df_validated = df_validated.sort_values(Col.UP_TO_INCLUDING_RACE)
        return df_validated

    def process(self) -> pd.DataFrame:
        """After validation create extra data column.
            """
        return self.df_validated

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
            n_discards = self.get_scratch_discards_allowed(n)
            line = f'{n:7d}\t{n_discards:10d}'
            lines.append(line)
        s = "\n".join(lines)
        # logger.debug(f'\n{"Scratch"} Discards\n{s}')
        return
