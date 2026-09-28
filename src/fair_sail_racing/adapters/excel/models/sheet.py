import logging
import sys
import warnings
from dataclasses import dataclass, field
from functools import partial

# from pprint import pformat
import pandas as pd
from fair_sail_racing.utils import SheetError, SheetWarning
from fair_sail_racing.schema import Col

from ..normalisation import Normalisation
from ..specs.base import SheetSpec
from ..validation.validation_issues import ValidationIssues

# ##############################################################
logger = logging.getLogger(__name__)
handler = logging.StreamHandler(sys.stdout)
formatter_str: str = '%(levelname)-8s:%(filename)-15s:%(lineno)4d: %(funcName)-12s: %(message)s'
formatter = logging.Formatter(formatter_str)
handler.setFormatter(formatter)
logger.addHandler(handler)
logger.setLevel(logging.DEBUG)  #ERROR)  # DEBUG, INFO, WARNING, ERROR
# ##############################################################

help_str: str = "Note: Running the program with the option --help will show how to create a working template with correct sheet and column names."


@dataclass
class Sheet:
    df_raw: pd.DataFrame  # raw user input
    # Normalised and validated:
    workbook_name: str
    sheet_name: str
    sheet_spec: SheetSpec
    df_validated: pd.DataFrame = field(init=False)
    issues: ValidationIssues = field(init=False)  # errors and warnings.

    def __post_init__(self):
        self.issues = ValidationIssues(self.workbook_name, self.sheet_name,
                                       self.df_raw)
        df = self.normalise_to_canonical_column_names(self.df_raw)
        df = self.validate_column_schema(df)
        df[Col.EXCEL_ROW_NO] = df.index + 2
        # Empty excels cells are pd.NA; we convert any "empty" strings cells
        # to pd.NA too for consistent processing:
        df = df.replace(r"^\s*$", pd.NA, regex=True)
        df = self.run_data_validatation_fns(df)
        df = self.run_data_normalisation_fns(df)
        df = self.validate_normalised_column_data(df)
        self.df_validated = df
        return

    def validate_normalised_column_data(self,
                                        df: pd.DataFrame) -> pd.DataFrame:
        """Parent should provide this code if required.
        :param df: 
        :returns: df unchanged
        """
        logger.warning('Normally a method should be supplied in parent.')
        return df

    def normalise_to_canonical_column_names(
        self,
        df: pd.DataFrame,
    ) -> pd.DataFrame:
        """
        Rename recognised columns of a DataFrame to canonical Col names based on regex matches.
        This safely ignores Division columns.
        Note: Division column names are not unique.
        Do this as the first step after reading a sheet.
        :param workbook_name: source
        :param sheet_name: source
       """
        col_specs = self.sheet_spec.columns
        workbook_name = self.workbook_name
        sheet_name = self.sheet_name

        df = df.copy()

        rename_map = {}  # {OldName: NewName}

        for col, col_spec in col_specs.items():
            try:
                for raw_col in df.columns:
                    # In case column header is not a string!
                    if not isinstance(raw_col, str):
                        continue
                    raw_clean = raw_col.strip()
                    # Check if any pattern matches
                    if col_spec.pattern.fullmatch(raw_clean):
                        rename_map[
                            raw_col] = col  # canonical name class Col(StrEnum)
                        # Then check if we have exact name match:
                        if raw_col != col:
                            logger.debug(f'Column name issue! col = "{col}"')
                            warnings.warn(SheetWarning(
                                f"Assuming \"{col_spec.name}\" is meant by column name \"{raw_col}\".",
                                workbook_name=workbook_name,
                                sheet_name=sheet_name),
                                          stacklevel=2)
                        break
            except Exception as exc:
                raise TypeError(
                    f"Failed to normalise column name:\n"
                    f"  col_spec\t= {col_spec}\n"
                    f"  value   \t= {raw_col!r}\n"  # pyright: ignore
                    f"  type    \t= {type(raw_col).__name__}\n"  # pyright: ignore
                    f"  columns \t= {list(df.columns)!r}") from exc
        return df.rename(columns=rename_map)

    def validate_column_schema(self, df: pd.DataFrame) -> pd.DataFrame:
        """
        Check for:
        missing columns
        duplicate columns
        unexpected columns
        Do this after normalising column names.
        """
        df = df.copy()
        logger.warning('FIXME: WIP. Fix for groups.')
        # --------------------------------------------------------------
        required_columns = {
            col: col_spec
            for col, col_spec in self.sheet_spec.columns.items()
            if (col_spec.template_col_prefix == "")
            & col_spec.is_column_required
        }
        optional_columns = {
            col: col_spec
            for col, col_spec in self.sheet_spec.columns.items()
            if (col_spec.template_col_prefix == "")
            & (not col_spec.is_column_required)
        }
        # --------------------------------------------------------------
        # Create sets() for comparisons:
        required_cols = set(required_columns.keys())
        optional_cols = set(optional_columns.keys())
        actual_cols = {col for col in df.columns if not col.startswith("#")}
        duplicate_cols = {
            col
            for col in df.columns[df.columns.duplicated(keep=False)]
            if not col.startswith("#")
        }
        # --------------------------------------------------------------
        # Missing required columns are an error:
        missing_required_cols = required_cols - actual_cols
        if missing_required_cols:
            col_names = ", ".join(f'"{c.value}"'
                                  for c in missing_required_cols)
            logger.debug('df \t= \n%s', df.to_string(max_rows=14, float_format=lambda x: f"{x:.3f}")) # yapf: disable
            logger.debug(f"Missing column name(s): {col_names}.  See exception for details.") # yapf: disable
            raise SheetError(
                f"Missing column name(s) {col_names}!\n"
                f"  Note: Column names must be in first (top) row of the spreadsheet.\n"
                f'  {help_str}',
                workbook_name=self.workbook_name,
                sheet_name=self.sheet_name)
        # --------------------------------------------------------------
        # Create dummy optional columns if function provided.
        missing_optional_cols = optional_cols - actual_cols
        if missing_optional_cols:
            for missing_col in missing_optional_cols:
                col_spec = optional_columns[missing_col]
                if col_spec.create_missing_col_fn:
                    logger.debug('BEFORE COLUMN ADDED: df \t= \n%s', df.to_string(max_rows=14, float_format=lambda x: f"{x:.3f}")) # yapf: disable
                    df = col_spec.create_missing_col_fn(df)
                    logger.debug('AFTER COLUMN ADDED: df \t= \n%s', df.to_string(max_rows=14, float_format=lambda x: f"{x:.3f}")) # yapf: disable
        # --------------------------------------------------------------
        # Report harmless unexpected extra columns:
        unexpected_cols = actual_cols - required_cols - optional_cols
        if unexpected_cols:
            col_names = ", ".join(f'"{c}"' for c in unexpected_cols)
            logger.debug('Extra column(s) found that are ignored.',
                         stack_info=False)
            warnings.warn(
                SheetWarning(
                    f'Extra column(s) found that are ignored are: {col_names}.',
                    workbook_name=self.workbook_name,
                    sheet_name=self.sheet_name,
                ),
                stacklevel=2,
            )
        # --------------------------------------------------------------
        # Any duplicate column names may be an error:
        if len(duplicate_cols) > 1:
            col_names = ", ".join(f'"{c}"' for c in duplicate_cols)
            logger.debug('Duplicate column names in df \t= \n%s', df.to_string(max_rows=14, float_format=lambda x: f"{x:.3f}")) # yapf: disable
            raise SheetError(
                f"Ambiguous or duplicate column names: {col_names}.",
                workbook_name=self.workbook_name,
                sheet_name=self.sheet_name)
        # --------------------------------------------------------------
        # logger.debug('df \t= \n%s', df.to_string(max_rows=14, float_format=lambda x: f"{x:.3f}")) # yapf: disable
        return df

    def mask_to_last_value(self, series) -> pd.Series:
        """Trick to ignore trailing pd.NAs in a column
        Solves problem of Excel reader padding of columns to equal lengths
        with NAs, e.g. a Comments column may introduce extra
        rows that may pad data columns with NAs.
        :param series: 
        :returns: mask ignoring trailing pd.NAs
        """
        # Reverses column then checks cummax then restores order:
        return series.notna()[::-1].cummax()[::-1]

    def normalise_data_OLD(self, df: pd.DataFrame) -> pd.DataFrame:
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

    def run_data_normalisation_fns(self, df: pd.DataFrame) -> pd.DataFrame:
        """Normalise column data if a function is provided in the specification.
        """
        df_normalised = df.copy()
        # logger.debug('BEFORE: df_normalised \t= \n%s', df_normalised.to_string(max_rows=14, float_format=lambda x: f"{x:.3f}")) # yapf: disable

        # # Normalise empty strings, "", " ", "\t", "\n" etc to pd.NA
        # df_normalised = df_normalised.replace(r'^\s*$', pd.NA, regex=True)

        # if self.sheet_spec.name == "Competitors":
        #     logger.debug(f'{self.sheet_spec.name}: expected_columns \t= \n{[c.name for c in expected_columns.values()]}') # yapf: disable

        for spec in self.sheet_spec.columns.values():
            if not spec.normalise_data_fn:
                continue
            try:
                if spec.name in df_normalised.columns:
                    df_normalised[spec.name] = df_normalised[spec.name].map(
                        partial(
                            spec.normalise_data_fn,
                            column_name=spec.name,                 # pyright: ignore 
                            workbook_name=self.workbook_name,  # pyright: ignore 
                            sheet_name=self.sheet_name))  # pyright: ignore yapf: disable
            except Exception as exc:
                raise SheetError(
                    f"Suspect bad data or value in column \"{spec.name}\"!",
                    workbook_name=self.workbook_name,
                    sheet_name=self.sheet_name) from exc
        # logger.debug('AFTER: df_normalised \t= \n%s', df_normalised.to_string(max_rows=14, float_format=lambda x: f"{x:.3f}")) # yapf: disable
        return df_normalised

    def run_data_validatation_fns(self, df: pd.DataFrame) -> pd.DataFrame:
        """Run validation function on column data if provided.
        FIXME: 2026-09-23 11:19 This may be redundant!
        """
        df_validated = df.copy()
        for spec in self.sheet_spec.columns.values():
            if not spec.validate_data_fn:
                continue
            try:
                logger.debug(f'spec.name  \t= \n{spec.name}') # yapf: disable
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


    # def validate_OLD(self) -> pd.DataFrame:
    #     """Validate column names then validate column data if a
    #     function is provided in the specification.
    #     """
    #     df_validated = self.df_normalised.copy()
    #     # logger.debug('self.df_normalised \t= \n%s', self.df_normalised.to_string(max_rows=14, float_format=lambda x: f"{x:.3f}")) # yapf: disable

    #     df_validated = Validator.validate_column_names_DEPRECATED(
    #         df_validated,
    #         col_specs=self.sheet_spec.columns,
    #         group_col_specs=self.sheet_spec.group_columns,
    #         workbook_name=self.workbook_name,
    #         sheet_name=self.sheet_name)
    #     # Validator.validate_group_column_names(self.df,
    #     #                                       specs=self.SPEC.group_columns,
    #     #                                       workbook_name=self.workbook_name,
    #     #                                       sheet_name=self.sheet_name)
    #     for spec in self.sheet_spec.columns.values():

    #         if not spec.validate_data_fn:
    #             continue

    #         try:
    #             # logger.debug(f'spec.name  \t= \n{spec.name}') # yapf: disable
    #             if spec.name in df_validated.columns:
    #                 df_validated[spec.name] = df_validated[spec.name].map(
    #                     partial(
    #                         spec.validate_data_fn,
    #                         column_name=spec.name,  # pyright: ignore
    #                         workbook_name=self. workbook_name,  # pyright: ignore
    #                         sheet_name=self.sheet_name))  # pyright: ignore yapf: disable
    #         except Exception as exc:
    #             with pd.option_context("display.max_rows", 10, "display.max_columns", None, "display.width", 0, "display.max_colwidth", None, "display.precision", 3, "display.expand_frame_repr", False): # yapf: disable
    #                 logger.error(
    #                     f'self.df \t= \n{df_validated}.\nException: {exc}')
    #             # raise SheetError(
    #             #     f"Failed to validate column"
    #             #     f"Columns \t = \n{self.df.columns}",
    #             #     workbook_name=self.workbook_name,
    #             #     sheet_name=self.sheet_name)
    #             raise TypeError(
    #                 f"\n❌ Failed to validate data in column:\n"
    #                 f"  Spec   \t= {spec}\n"
    #                 f"  Note:\n"
    #                 f"  Columns\t= {df_validated.columns!r}\n") from exc
    #     # logger.debug('df_validated \t= \n%s', df_validated.to_string(max_rows=14, float_format=lambda x: f"{x:.3f}")) # yapf: disable
    #     return df_validated


    def to_canonical_column_names_OLD(self, df: pd.DataFrame) -> pd.DataFrame:
        """Renames recognised column labels to canonical Col names.
        This doesn't apply to Division columns.
        Do this as the first step after reading a sheet.

        :param df: Sheet dataframe
        :returns: dataframe with canonical column labels.
        """
        df_normalised_names = df.copy()
        df_normalised_names = Normalisation.to_canonical_column_names(
            df_normalised_names,
            specs=self.sheet_spec.columns,
            workbook_name=self.workbook_name,
            sheet_name=self.sheet_name)
        return df_normalised_names
