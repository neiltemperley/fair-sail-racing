import logging
import sys
import warnings
from dataclasses import dataclass, field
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
    df_raw: pd.DataFrame  # raw user input
    # After pre_normalisation and normalisation:
    df_normalised: pd.DataFrame = field(init=False)
    # normalised and validated:
    df_validated: pd.DataFrame = field(init=False)
    workbook_name: str
    sheet_name: str
    SPEC: SheetSpec

    def __post_init__(self):
        self.df_normalised = self.normalise()
        self.df_validated = self.validate()
        return

    def normalise(self):
        """Normalise column names to canonical names then normalise column data
        if a function is provided in the specification.
        """
        df_normalised = self.df_raw.copy()
        df_normalised = Normalise.columns(df_normalised,
                                          specs=self.SPEC.columns,
                                          workbook_name=self.workbook_name,
                                          sheet_name=self.sheet_name)

        logger.warning('FIXME: Maybe check this later!')
        # Normalise empty strings, "", " ", "\t", "\n" etc to pd.NA
        df_normalised = df_normalised.replace(r'^\s*$', pd.NA, regex=True)

        expected_columns = {
            spec.name: spec
            for spec in self.SPEC.columns.values()
        }
        for name, spec in expected_columns.items():
            if name not in df_normalised.columns:
                continue  # optional + missing already handled

            if not spec.normalise_data_fn:
                continue

            try:
                df_normalised[spec.name] = df_normalised[spec.name].map(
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
        return df_normalised

    def validate(self):
        """Validate column names then valid column data if a
        function is provided in the specification.
        """
        df_validated = self.df_normalised.copy()
        Validator.validate_column_names(df_validated,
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
                df_validated[spec.name] = df_validated[spec.name].map(
                    partial(
                        spec.validate_data_fn,
                        column_name=spec.name,  # pyright: ignore
                        workbook_name=self.workbook_name,  # pyright: ignore
                        sheet_name=self.sheet_name))  # pyright: ignore
            except Exception as exc:
                with pd.option_context("display.max_rows", 10, "display.max_columns", None, "display.width", 0, "display.max_colwidth", None, "display.precision", 3, "display.expand_frame_repr", False): # yapf: disable
                    logger.error(
                        f'self.df \t= \n{df_validated}.\nException: {exc}')
                # raise SheetError(
                #     f"Failed to validate column"
                #     f"Columns \t = \n{self.df.columns}",
                #     workbook_name=self.workbook_name,
                #     sheet_name=self.sheet_name)
                raise TypeError(
                    f"\n❌ Failed to validate data in column:\n"
                    f"  Spec   \t= {spec}\n"
                    f"  Note:\n"
                    f"  Columns\t= {df_validated.columns!r}\n") from exc
        return df_validated

    # def validate_with_rules(self,
    #                         rules: list[ValidationRule],
    #                         fixes: list[FixRule] | None = None,
    #                         strict: bool = False,
    #                         classifier: dict | None = None) -> None:
    #     """This applies predefined validation rules to a Sheet.

    #     :param rules:
    #     :param fixes:
    #     :param strict: if true halt the program.
    #     :returns: N/A

    #     """
    #     run_validation(self, rules, fixes, strict)
