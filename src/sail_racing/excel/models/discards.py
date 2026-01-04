from __future__ import annotations

import logging
import sys
from dataclasses import dataclass

import pandas as pd

from ..specs.discards import DISCARDS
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
logger.setLevel(logging.DEBUG)  # DEBUG, INFO, WARNING, ERROR
# ##############################################################


@dataclass
class DiscardsSheet(Sheet):

    def __post_init__(self):
        super().__post_init__()  # do normalisation and validation
        self.validate_extra()
        self.process()

    @classmethod
    def from_workbook(cls, wb: ExcelWorkbook) -> DiscardsSheet:
        df = wb.get_sheet(DISCARDS.name)  # resolved canonical name
        return cls(df, wb.name, sheet_name=DISCARDS.name, SPEC=DISCARDS)

    def validate_extra(self):
        required_numeric = [
            "Up to and including Race",
            "Discards",
            "Extra Handicap Establishment Discards",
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
        self.df["Handicap Discards"] = self.df["Discards"] + self.df[
            "Extra Handicap Establishment Discards"]

        # with pd.option_context("display.max_rows", None, "display.max_columns", None, "display.width", 0, "display.max_colwidth", None, "display.precision", 3, "display.expand_frame_repr", False): # yapf: disable
        #     logger.debug(f'self.df \t= \n{self.df}')
        #     logger.debug(f'df.types \t= \n{self.df.dtypes}')
        return self.df


    def get_discards_allowed(self, race_count: int,
                           is_handicap: bool = False)-> int:

        """Lookup number of discards permitted matching race_count.

        :param race_count: Number of races
        :param is_handicap: True if looking for handicap data
        :returns: int no of discards

        """
        result_prefix = "Handicap " if is_handicap else ""
        df_sorted = self.df.sort_values("Up to and including Race")
        mask = df_sorted["Up to and including Race"] <= race_count
        if not mask.any():
            raise SheetError(
                f"Problem looking up matching number of discards in column \"{result_prefix}Discards\" "
                f"when number of races is {race_count} in column \"Up to and including Race\".",
                workbook_name=self.workbook_name,
                sheet_name=self.sheet_name,
            )
        discard = df_sorted.loc[mask, f"{result_prefix}Discards"].iloc[-1] # last on list
        #logger.debug(f'is_handicap {is_handicap}, race_count = {race_count}, discards = {discard}.')
        return discard
