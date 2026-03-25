import logging
import sys
import warnings
from dataclasses import dataclass
from functools import partial
from pprint import pformat

import pandas as pd

from ...utils import SheetWarning, SheetError
from ..normalise import Normalise
from ..specs.base import SheetSpec
from ..validation.validation import Validator
from ..validation.engine import run_validation
from ..validation.rules import FixRule, ValidationRule

# ##############################################################
logger = logging.getLogger(__name__)
handler = logging.StreamHandler(sys.stdout)
formatter_str: str = '%(levelname)-8s:%(filename)-15s:%(lineno)4d: %(funcName)-12s: %(message)s'
formatter = logging.Formatter(formatter_str)
handler.setFormatter(formatter)
logger.addHandler(handler)
logger.setLevel(logging.ERROR)  # DEBUG, INFO, WARNING, ERROR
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
        self.df = Normalise.columns(self.df,
                                    specs=self.SPEC.columns,
                                    workbook_name=self.workbook_name,
                                    sheet_name=self.sheet_name)
        # Apply data level normalisers:
        #
        # actual_columns = set(str(c) for c in self.df.columns)
        # # actual_columns = set(self.df.columns)
        # unexpected_columns = actual_columns - set(expected_columns.keys())
        # if unexpected_columns:
        #     logger.debug('Extra columns found!')
        #     warnings.warn(
        #         SheetWarning(
        #             f'Note: Extra columns found!  These columns will be ignored:\n  {pformat(list(unexpected_columns), indent=2)}.',
        #             workbook_name=self.workbook_name, sheet_name=self.sheet_name,))
        # # missing = { name for name, spec in expected.items()
        # #     if not spec.optional and name not in actual}

        logger.warning('FIXME: Maybe check this later!')
        # Normalise empty strings, "", " ", "\t", "\n" etc to pd.NA
        self.df = self.df.replace(r'^\s*$', pd.NA, regex=True)

        expected_columns = {
            spec.name: spec
            for spec in self.SPEC.columns.values()
        }
        for name, spec in expected_columns.items():
            if name not in self.df.columns:
                continue  # optional + missing already handled

            if not spec.normalise_data_fn:
                continue

            try:
                self.df[spec.name] = self.df[spec.name].map(
                    partial(
                        spec.normalise_data_fn,
                        column_name=name,                 # pyright: ignore 
                        workbook_name=self.workbook_name,  # pyright: ignore 
                        sheet_name=self.sheet_name))  # pyright: ignore yapf: disable
            except Exception as exc:
                raise SheetError(
                    f"Suspect bad data or value in column \"{spec.name}\"!",
                    workbook_name=self.workbook_name,
                    sheet_name=self.sheet_name) from exc
        return

    def validate(self):
        """Validate column names then valid column data if a
        function is provided in the specification.
        """
        Validator.validate_column_names(self.df,
                                        specs=self.SPEC.columns,
                                        workbook_name=self.workbook_name,
                                        sheet_name=self.sheet_name)
        # Validator.validate_group_column_names(self.df,
        #                                       specs=self.SPEC.group_columns,
        #                                       workbook_name=self.workbook_name,
        #                                       sheet_name=self.sheet_name)
        for spec in self.SPEC.columns.values():

            if not spec.validate_data_fn:
                continue

            try:
                self.df[spec.name] = self.df[spec.name].map(
                    partial(
                        spec.validate_data_fn,
                        column_name=spec.name,  # pyright: ignore
                        workbook_name=self.workbook_name,  # pyright: ignore
                        sheet_name=self.sheet_name))  # pyright: ignore
            except Exception as exc:
                with pd.option_context("display.max_rows", 10, "display.max_columns", None, "display.width", 0, "display.max_colwidth", None, "display.precision", 3, "display.expand_frame_repr", False): # yapf: disable
                    logger.error(f'self.df \t= \n{self.df}.\nException: {exc}')
                # raise SheetError(
                #     f"Failed to validate column"
                #     f"Columns \t = \n{self.df.columns}",
                #     workbook_name=self.workbook_name,
                #     sheet_name=self.sheet_name)
                raise TypeError(f"\n❌ Failed to validate data in column:\n"
                                f"  Spec   \t= {spec}\n"
                                f"  Note:\n"
                                f"  Columns\t= {self.df.columns!r}\n") from exc
        return

    def validate_with_rules(self,
                            rules: list[ValidationRule],
                            fixes: list[FixRule] | None = None,
                            strict: bool = False,
                            classifier: dict | None = None) -> None:
        """This applies predefined validation rules to a Sheet.

        :param rules: 
        :param fixes: 
        :param strict: if true halt the program.
        :returns: N/A

        """
        run_validation(self, rules, fixes, strict, classifier=classifier)
