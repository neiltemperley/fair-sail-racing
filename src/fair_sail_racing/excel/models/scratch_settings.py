from __future__ import annotations

import logging
import sys
from dataclasses import dataclass

import pandas as pd

from ..specs.settings import SCRATCH_SETTINGS
from ..workbook import ExcelWorkbook
from .base import Sheet
from ...utils import SheetError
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
logger.setLevel(logging.DEBUG)  # DEBUG, INFO, WARNING, ERROR
# ##############################################################


@dataclass
class ScratchSettingsSheet(Sheet):

    def __post_init__(self):
        df_pre_normal = self.normalise_column_names(self.df_raw)
        self.validate_pre_normalisation(df_pre_normal)
        self.normalise_and_validate_data(df_pre_normal)
        self.df_validated = self.validate_extra()
        self.df_validated = self.process()
        if logger.level == logging.DEBUG:
            self.print_discards()

    @classmethod
    def from_workbook(cls, wb: ExcelWorkbook) -> ScratchSettingsSheet:
        df = wb.get_sheet(SCRATCH_SETTINGS.name)  # resolved canonical name
        if df is None:
            df = pd.DataFrame()
        return cls(df,
                   wb.name,
                   sheet_name=SCRATCH_SETTINGS.name,
                   SPEC=SCRATCH_SETTINGS)

    def validate_pre_normalisation(self, df: pd.DataFrame) -> pd.DataFrame:
        """Validate the sheet BEFORE normalisation.
        Check for missing or extra values.
        """
        logger.warning('FIXME: Work to do here?')
        return df

    def validate_extra(self) -> pd.DataFrame:
        df_validated = self.df_validated.copy()
        required_numeric = [Col.UP_TO_INCLUDING_RACE, Col.DISCARDS]
        # Drop rows missing required numeric data
        df_validated = df_validated.dropna(subset=required_numeric)
        for col in required_numeric:
            df_validated[col] = pd.to_numeric(df_validated[col],
                                              errors="coerce")

        # logger.debug(type(required_numeric))
        # logger.debug(df_validated.columns.duplicated())

        # logger.debug(f'required_numeric \t= \n{required_numeric}')
        # logger.debug(f'df_validated.columns \t= \n{df_validated.columns}')
        # with pd.option_context("display.max_rows", 10, "display.max_columns", None, "display.width", 0, "display.max_colwidth", None, "display.precision", 3, "display.expand_frame_repr", False): # yapf: disable
        #     logger.debug(f'df_validated \t= \n{df_validated}')
        #     logger.debug(f'df_validated.types \t= \n{df_validated.dtypes}')

        # logger.debug(type(df_validated.columns))
        # logger.debug(df_validated.columns.nlevels)
        # logger.debug(
        #     f'repr(df_validated.columns) \t= \n{repr(df_validated.columns)}')

        # for c in df_validated.columns:
        #     print(c, type(c))

        # subset = df_validated[required_numeric]
        # logger.debug(f'df_validated[required_numeric] \t= \n{subset}')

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
        df_sorted = self.df_validated.sort_values(Col.UP_TO_INCLUDING_RACE)
        mask = df_sorted[Col.UP_TO_INCLUDING_RACE] >= race_count
        # logger.debug(f'race_count \t= {race_count} [-]')
        # logger.debug(f'df_sorted \t= \n{df_sorted}')
        # logger.debug(f'mask \t=\n{mask}')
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
        # logger.debug(f'\n{"Scratch"} Discards\n{s}')
        return
