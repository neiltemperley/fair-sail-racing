from __future__ import annotations
import logging
import sys
from dataclasses import dataclass

import pandas as pd

from ..normalise import Normalise
from ..specs.base import SheetSpec
from ..specs.event import EVENT
from ..validation import Validator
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
class EventSheet(Sheet):

    def __post_init__(self):
        super().__post_init__()  # do normalisation and validation
        self.process()

    @classmethod
    def from_workbook(cls, wb: ExcelWorkbook) -> EventSheet:
        df = wb.get_sheet(EVENT.name)  # resolved canonical name
        return cls(df, wb.name, sheet_name=EVENT.name, SPEC=EVENT)

    # @classmethod
    # def from_workbook(cls, wb: ExcelWorkbook) -> "EventSheet":
    #     """Use this to create a valid EventSheet dataframe"""
    #     df = wb.get_sheet(cls.SPEC.name)
    #     cls.normalise(df, workbook_name=wb.name, sheet_name=cls.SPEC.name)
    #     cls.validate(df, workbook_name=wb.name, sheet_name=cls.SPEC.name)
    #     cls.process(df)
    #     return cls(df, wb.name)

    def process(self):
        """Extra processing of sheet if required.
            """
        logger.debug(f'self.df.types \t= \n{self.df.dtypes}')
