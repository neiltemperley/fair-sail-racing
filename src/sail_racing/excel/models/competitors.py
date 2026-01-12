from __future__ import annotations

import logging
import sys
from dataclasses import dataclass

import pandas as pd

from ...utils import create_unique_id_index
from ..specs.competitors import COMPETITORS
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
class CompetitorsSheet(Sheet):

    def __post_init__(self):
        # logger.debug(f'self.df \t= \n{self.df}')
        super().__post_init__()  # do normalisation and validation
        self.process()

    @classmethod
    def from_workbook(cls, wb: ExcelWorkbook) -> CompetitorsSheet:
        df = wb.get_sheet(COMPETITORS.name)  # resolved canonical name
        return cls(df, wb.name, sheet_name=COMPETITORS.name, SPEC=COMPETITORS)

    def process(self) -> pd.DataFrame:
        """Create index ready for matching to Race Sheets
            """
        # Remove rows with missing Sail No
        self.df = self.df.dropna(subset=["Sail No"])
        self.df = create_unique_id_index(self.df,
                                         workbook_name=self.workbook_name,
                                         sheet_name=self.sheet_name)
        self.df = self.df.astype({
            "Comment": str,  # coerce type
            #     "Pre-Series Handicap": "Float64",
        })
        # with pd.option_context("display.max_rows", None, "display.max_columns", None, "display.width", 0, "display.max_colwidth", None,
        #                        "display.precision", 3, "display.expand_frame_repr", False): # yapf: disable
        #     logger.debug(f'Competitor self.df \t= \n{self.df}')
        #     logger.debug(f'self.df.types \t= {self.df.dtypes}')
        return self.df
