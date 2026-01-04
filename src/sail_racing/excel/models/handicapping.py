from __future__ import annotations

import logging
import sys
from dataclasses import dataclass

import pandas as pd

from ..specs.handicapping import HANDICAPPING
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
class HandicappingSheet(Sheet):

    def __post_init__(self):
        super().__post_init__()  # do normalisation and validation
        self.process()

    @classmethod
    def from_workbook(cls, wb: ExcelWorkbook) -> HandicappingSheet:
        df = wb.get_sheet(HANDICAPPING.name)  # resolved canonical name
        return cls(df,
                   wb.name,
                   sheet_name=HANDICAPPING.name,
                   SPEC=HANDICAPPING)

    def process(self) -> pd.DataFrame:
        """None required for this sheet.
            """
        # with pd.option_context("display.max_rows", None, "display.max_columns", None, "display.width", 0, "display.max_colwidth", None,
        #                        "display.precision", 3, "display.expand_frame_repr", False): # yapf: disable
        #     logger.debug(f'Competitor self.df \t= \n{self.df}')
        #     logger.debug(f'self.df.types \t= {self.df.dtypes}')
        return self.df
