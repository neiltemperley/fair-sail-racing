import logging
import sys
from dataclasses import dataclass

import pandas as pd

from ..normalise import Normalise
from ..specs.base import SheetSpec
from ..specs.event import EVENT
from ..validation import Validator
from ..workbook import ExcelWorkbook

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
class EventSheet:
    df: pd.DataFrame  # sheet dataframe
    workbook_name: str
    SPEC: SheetSpec = EVENT

    @classmethod
    def from_workbook(cls, wb: ExcelWorkbook) -> "EventSheet":
        """Use this to create a valid EventSheet dataframe"""
        df = wb.get_sheet(cls.SPEC.name)
        cls.normalise(df, workbook_name=wb.name, sheet_name=cls.SPEC.name)
        cls.validate(df, workbook_name=wb.name, sheet_name=cls.SPEC.name)
        cls.process(df)
        return cls(df, wb.name)

    @classmethod
    def normalise(
        cls,
        df: pd.DataFrame,
        workbook_name: str = "<unknown workbook>",
        sheet_name: str = "<unknown sheet>",
    ):
        Normalise.columns(df,
                          specs=cls.SPEC.columns,
                          workbook_name=workbook_name,
                          sheet_name=sheet_name)

    @classmethod
    def validate(
        cls,
        df: pd.DataFrame,
        workbook_name: str = "<unknown workbook>",
        sheet_name: str = "<unknown sheet>",
    ):
        Validator.validate_columns(df,
                                   specs=cls.SPEC.columns,
                                   workbook_name=workbook_name,
                                   sheet_name=sheet_name)

    @classmethod
    def process(cls, df: pd.DataFrame):  # -> pd.DataFrame:
        """
            """
        logger.debug(f'df.types \t= {df.dtypes}')
        # return df
