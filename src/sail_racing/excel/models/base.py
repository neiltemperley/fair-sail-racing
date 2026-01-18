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
        expected = {spec.name: spec for spec in self.SPEC.columns}
        actual = set(self.df.columns)
        unexpected = actual - expected.keys()
        if unexpected:
            logger.debug(
                f'\n⚠️ Extra columns found \t= \n  {unexpected}.\n'
                f'  See sheet {self.sheet_name!r} in workbook {self.workbook_name!r}.'
            )
        # missing = { name for name, spec in expected.items()
        #     if not spec.optional and name not in actual}

        for name, spec in expected.items():
            if name not in self.df.columns:
                continue  # optional + missing already handled

            if not spec.normalise_data_fn:
                continue

            try:
                self.df[spec.name] = self.df[spec.name].map(
                    partial(
                        spec.normalise_data_fn,
                        workbook_name=self.workbook_name,  # pyright: ignore 
                        sheet_name=self.sheet_name))  # pyright: ignore yapf: disable
            except Exception as exc:
                raise TypeError(
                    f"Failed to normalise column name:\n"
                    f"  spec\t= {spec}\n"
                    f"  self.df[spec.name]\t= {self.df.columns!r}\n") from exc
        # logger.debug(f'self.df \t= \n{self.df}')
        return

    def validate(self):
        """Validate column names then valid column data if a
        function is provided in the specification.
        """
        Validator.validate_columns(self.df,
                                   specs=self.SPEC.columns,
                                   workbook_name=self.workbook_name,
                                   sheet_name=self.sheet_name)
        for spec in self.SPEC.columns:
            if not spec.validate_data_fn:
                continue

            try:
                self.df[spec.name] = self.df[spec.name].map(
                    partial(
                        spec.validate_data_fn,
                        workbook_name=self.workbook_name,  # pyright: ignore
                        sheet_name=self.sheet_name))  # pyright: ignore
            except Exception as exc:
                raise TypeError(f"Failed to validate column name:\n"
                                f"  Spec   \t= {spec}\n"
                                f"  Columns\t= {self.df.columns!r}\n") from exc

        return
