import logging
import sys
from dataclasses import dataclass
from functools import partial

import pandas as pd

from ..normalise import Normalise
from ..specs.base import SheetSpec
from ..validation import Validator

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
class Sheet:
    df: pd.DataFrame
    workbook_name: str
    sheet_name: str
    SPEC: SheetSpec

    def __post_init__(self):
        self.normalise()
        self.validate()
        return

    def normalise(self):
        """Normalise column names to canonical names then normalise column data
        if a function is provided in the specification.
        """
        Normalise.columns(self.df,
                          specs=self.SPEC.columns,
                          workbook_name=self.workbook_name,
                          sheet_name=self.sheet_name)
        # Apply data level normalisers:
        for spec in self.SPEC.columns:
            if spec.normalise_data_fn:
                self.df[spec.name] = self.df[spec.name].map(
                    partial(
                        spec.normalise_data_fn,
                        workbook_name=self.workbook_name,  # pyright: ignore
                        sheet_name=self.sheet_name))  # pyright: ignore
        # logger.debug(f'self.df \t= \n{self.df}')

    def validate(self):
        """Validate column names then valid column data if a
        function is provided in the specification.
        """
        Validator.validate_columns(self.df,
                                   specs=self.SPEC.columns,
                                   workbook_name=self.workbook_name,
                                   sheet_name=self.sheet_name)
        for spec in self.SPEC.columns:
            if spec.validate_data_fn:
                self.df[spec.name] = self.df[spec.name].map(
                    partial(
                        spec.validate_data_fn,
                        workbook_name=self.workbook_name,  # pyright: ignore
                        sheet_name=self.sheet_name))  # pyright: ignore
        return
