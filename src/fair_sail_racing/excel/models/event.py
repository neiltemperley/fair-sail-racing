from __future__ import annotations

import logging
import sys
from dataclasses import dataclass

from ..specs.event import EVENT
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
    def from_workbook(cls, wb: ExcelWorkbook) -> EventSheet | None:
        df = wb.get_sheet(EVENT.name)  # resolved canonical name
        if df is None:
            return None
        return cls(df, wb.name, sheet_name=EVENT.name, SPEC=EVENT)

    def process(self):
        """Extra processing of sheet if required.
            """
        #logger.debug(f'self.df.types \t= \n{self.df.dtypes}')
        pass
