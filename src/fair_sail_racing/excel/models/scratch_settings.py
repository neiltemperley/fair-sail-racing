from __future__ import annotations

import logging
import sys
from dataclasses import dataclass

import pandas as pd

from ..specs.settings import SCRATCH_SETTINGS
from ..workbook import ExcelWorkbook
from .base import Sheet
from ...utils import SheetError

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
        super().__post_init__()  # do normalisation and validation
        self.validate_extra()
        self.process()
        if logger.level == logging.DEBUG:
            self.print_discards()

    @classmethod
    def from_workbook(cls, wb: ExcelWorkbook) -> ScratchSettingsSheet | None:
        df = wb.get_sheet(SCRATCH_SETTINGS.name)  # resolved canonical name
        if df is None:
            return None
        return cls(df,
                   wb.name,
                   sheet_name=SCRATCH_SETTINGS.name,
                   SPEC=SCRATCH_SETTINGS)

    def validate_extra(self):
        required_numeric = [
            "Up to and including Race",
            "Discards",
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
        return self.df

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
        result_prefix = ""
        df_sorted = self.df.sort_values("Up to and including Race")
        mask = df_sorted["Up to and including Race"] >= race_count
        logger.debug(f'race_count \t= {race_count} [-]')
        logger.debug(f'df_sorted \t= \n{df_sorted}')
        logger.debug(f'mask \t=\n{mask}')
        if not mask.any():
            raise SheetError(
                f"Problem looking up matching number of discards in column \"{result_prefix}Discards\"\n"
                f"when number of races is {race_count} in column \"Up to and including Race\".",
                workbook_name=self.workbook_name,
                sheet_name=self.sheet_name,
            )
        discard = df_sorted.loc[mask, f"{result_prefix}Discards"].iloc[
            0]  # first on list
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
        logger.debug(f'\n{"Scratch"} Discards\n{s}')
