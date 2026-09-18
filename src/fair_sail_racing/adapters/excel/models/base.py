import logging
import sys
from dataclasses import dataclass, field
from functools import partial

import pandas as pd

from fair_sail_racing.utils import SheetError
from ..normalise import Normalise
from ..specs.base import SheetSpec
from ..validation.validation import Validator

# ##############################################################
logger = logging.getLogger(__name__)
handler = logging.StreamHandler(sys.stdout)
formatter_str: str = '%(levelname)-8s:%(filename)-15s:%(lineno)4d: %(funcName)-12s: %(message)s'
formatter = logging.Formatter(formatter_str)
handler.setFormatter(formatter)
logger.addHandler(handler)
logger.setLevel(logging.DEBUG)  #ERROR)  # DEBUG, INFO, WARNING, ERROR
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
    sheet_spec: SheetSpec

    def __post_init__(self):
        logger.error('FIXME: THIS SHOULD NOT BE CALLED')
        logger.warning('FIXME: Remove breakpoint()!')
        breakpoint()  #### FIXME BREAKPOINT #### yapf: disable
        return

    def normalise_and_validate_data(self, df_canonical: pd.DataFrame) -> None:
        """
        :param df_canonical: sheet dataframe with canonical column label names.
        :returns: None
        """
        self.df_normalised = self.normalise_data(df_canonical)
        self.df_validated = self.validate()

    def to_canonical_column_names(self, df: pd.DataFrame) -> pd.DataFrame:
        """Renames column labels to canonical names.
        This doesn't apply to Division or Team columns.
        Do this as the first step after reading a sheet.

        :param df: Sheet dataframe
        :returns: dataframe with canonical column labels.
        """
        df_normalised_names = df.copy()
        df_normalised_names = Normalise.to_canonical_column_names(
            df_normalised_names,
            specs=self.sheet_spec.columns,
            workbook_name=self.workbook_name,
            sheet_name=self.sheet_name)
        return df_normalised_names

    def normalise_data(self, df: pd.DataFrame) -> pd.DataFrame:
        """Normalise column names to canonical names then normalise column data
        if a function is provided in the specification.
        """
        df_normalised = df.copy()
        # logger.debug('BEFORE: df_normalised \t= \n%s', df_normalised.to_string(max_rows=14, float_format=lambda x: f"{x:.3f}")) # yapf: disable

        # Normalise empty strings, "", " ", "\t", "\n" etc to pd.NA
        df_normalised = df_normalised.replace(r'^\s*$', pd.NA, regex=True)

        expected_columns = {
            spec.name: spec
            for spec in self.sheet_spec.columns.values()
            # if spec.is_column_required
            if spec.template_col_prefix == ""
        }

        # if self.sheet_spec.name == "Competitors":
        #     logger.debug(f'{self.sheet_spec.name}: expected_columns \t= \n{[c.name for c in expected_columns.values()]}') # yapf: disable

        for name, spec in expected_columns.items():
            if name not in df_normalised.columns:
                continue  # optional + missing handled elsewhere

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
        # logger.debug('AFTER: df_normalised \t= \n%s', df_normalised.to_string(max_rows=14, float_format=lambda x: f"{x:.3f}")) # yapf: disable
        return df_normalised

    def validate(self) -> pd.DataFrame:
        """Validate column names then validate column data if a
        function is provided in the specification.
        """
        df_validated = self.df_normalised.copy()
        # logger.debug('self.df_normalised \t= \n%s', self.df_normalised.to_string(max_rows=14, float_format=lambda x: f"{x:.3f}")) # yapf: disable

        df_validated = Validator.validate_column_names(
            df_validated,
            col_specs=self.sheet_spec.columns,
            group_col_specs=self.sheet_spec.group_columns,
            workbook_name=self.workbook_name,
            sheet_name=self.sheet_name)
        # Validator.validate_group_column_names(self.df,
        #                                       specs=self.SPEC.group_columns,
        #                                       workbook_name=self.workbook_name,
        #                                       sheet_name=self.sheet_name)
        for spec in self.sheet_spec.columns.values():

            if not spec.validate_data_fn:
                continue

            try:
                # logger.debug(f'spec.name  \t= \n{spec.name}') # yapf: disable
                if spec.name in df_validated.columns:
                    df_validated[spec.name] = df_validated[spec.name].map(
                        partial(
                            spec.validate_data_fn,
                            column_name=spec.name,  # pyright: ignore
                            workbook_name=self. workbook_name,  # pyright: ignore
                            sheet_name=self.sheet_name))  # pyright: ignore yapf: disable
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
        # logger.debug('df_validated \t= \n%s', df_validated.to_string(max_rows=14, float_format=lambda x: f"{x:.3f}")) # yapf: disable
        return df_validated
