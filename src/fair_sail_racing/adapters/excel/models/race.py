# Copyright (c) 2025-2026 Neil Temperley
# SPDX-License-Identifier: MIT
# See the LICENSE file in the project root for full license text.
# https://github.com/neiltemperley/fair-sail-racing

from __future__ import annotations

import logging
from dataclasses import dataclass

import numpy as np
import pandas as pd
from fair_sail_racing.adapters.excel.normalisation import Normalisation
from fair_sail_racing.domain.competitors.competitor_data import CompetitorData
from fair_sail_racing.pipeline import (ALL_INPUT_CODE_SPECS,
                                       scoring_codes_selection)
from fair_sail_racing.schema import (COMMENT_CHAR, Code, Col, CompetitorStatus,
                                     canonical)
from fair_sail_racing.utils import (order_columns, race_cols_order)

from ..specs.base import ScoringPenaltyRequirement, ValidTimeRequirement
from ..specs.race import RACE
from ..validation.engine import run_validation
from ..validation.rules import (ValidationRule, handicap_exclude_rule,
                                yes_no_rule)
from ..validation.type_classifier import CellType, df_classify_cell_types
from ..validation.validation_issues import Severity, ValidationIssues
from .competitors import CompetitorsSheet
from .sheet import Sheet

# ##############################################################
logger = logging.getLogger(__name__)
# ##############################################################
LIST_DISPLAY_COLUMN_WIDTH = 15  # issue display
# A race without any of these hasn't been sailed yet:
RESULT_COLS = [
    Col.BOAT_NO, Col.TIME_FINISH_HMS, Col.TIME_ELAPSED_HMS, Col.SCORING_CODE,
    Col.SCORING_ADJUSTMENT
]


@dataclass
class RaceSheet(Sheet):
    """Read and verify a worksheet containing one race.
    Core scratch data is calculated: e.g Elapsed Times, and Yardstick Times.
    Note that competitor data may be updated from race data, i.e. when a new competitor ID is found
    in the race sheet.
    """
    race_no: int  # 1...N races in order
    competitors: CompetitorsSheet
    competitor_data: CompetitorData

    # df_missing_registered_competitors: pd.DataFrame = field(default_factory=pd.DataFrame)

    def __post_init__(self):
        # NOTE: Can't simply call super().__post_init__() because
        # of extra steps and validations...
        # ==============================================================
        df = self.initialise_and_clean()
        # Check columns:
        df = self.normalise_to_canonical_column_names(df)
        df = self.validate_column_schema(df)
        self._warn_switched_off_columns(df)
        # ==============================================================
        # Add required data:
        # For later audit indicate not added by software.
        self.df_raw[Col.ADDED_AUTOMATICALLY] = False
        df[Col.ADDED_AUTOMATICALLY] = False
        #
        # ==============================================================
        # Initialise issues after column name changes:
        self.issues = ValidationIssues(
            self.workbook_name, self.sheet_name, self.df_raw,
            self.map_raw_to_normalised_column_names(df))
        # --------------------------------------------------------------
        # Create data:
        # Create Col.ID:
        df = self.get_id(df, self.competitor_data.map_alias_to_id)
        #
        df = self.run_create_missing_optional_col_fns(df)
        # Ensure these columns exist for missing-data tests:
        for col in [
                Col.TIME_START_HMS, Col.TIME_FINISH_HMS, Col.TIME_ELAPSED_HMS
        ]:
            if col not in df.columns:
                df[col] = pd.Series(
                    pd.NaT,
                    index=df.index,
                    dtype="timedelta64[ns]",
                )
        # Totally ignored rows are deleted from the raw frame:
        df = self._remove_ignored_rows(df)
        self.has_results = self._has_results(df)
        if not self.has_results:
            self.issues.report()
            self.df_validated = df.iloc[0:0]
            return
        # ==============================================================
        # Validate raw data:
        df = self.validate_raw_data(df)
        # Keep "Check" because normalising leaves only True or False:
        df[Col.HANDICAP_CHECK] = df[Col.HANDICAP_EXCLUDE].map(
            Normalisation.is_handicap_check).astype(bool)
        df = self.run_raw_data_normalisation_fns(df)  # normalise
        # --------------------------------------------------------------
        # More complex cross-column validation:
        # Data should be valid now:
        df = self.normalise_types(df)
        df = self.fill_columns(df)
        df = self.validate_normalised_data(df)
        self.issues.report()

        # Integrate with competitors and yardsticks:
        self.df_validated = self.process(df)

        # logger.debug(f'========== RACE NO. {self.race_no}: self.df_validated       \t= \n%s', self.df_validated.to_string(max_rows=14, float_format=lambda x: f"{x:.3f}")) # yapf: disable
        # logger.debug(f"## RACE NO. {self.race_no}: self.df_validated.types\t=\n{self.df_validated.dtypes}") # yapf: disable
        return

    @staticmethod
    def _has_results(df: pd.DataFrame) -> bool:
        """Check for any boats or results, not just a race name, date or start time.
        Times without a boat number count, so that they are reported as errors.
        :param df: data without ignored rows
        """
        cols = [col for col in RESULT_COLS if col in df.columns]
        return bool(df[cols].notna().to_numpy().any())

    def _warn_switched_off_columns(self, df: pd.DataFrame) -> None:
        """Warn when "Yes" or "Check" is entered in a column that is switched off by a
        heading beginning with COMMENT_CHAR, e.g. "# Ignore".
        :param df: data with canonical column names
        """
        for col in (Col.IGNORE, Col.HANDICAP_EXCLUDE):
            if col in df.columns:
                continue  # in use, so the other column is a deliberate copy
            pattern = self.sheet_spec.columns[col].pattern
            for raw_col in df.columns:
                heading = str(raw_col).strip()
                if not (heading.startswith(COMMENT_CHAR) and pattern.fullmatch(
                        heading.lstrip(COMMENT_CHAR).strip())):
                    continue
                mask_yes = df[raw_col].map(
                    lambda value: Normalisation.is_yes_no(value)
                    and Normalisation.yes_no_value(value)).astype(bool)
                entry = '"Yes"'
                if col == Col.HANDICAP_EXCLUDE:
                    mask_yes |= df[raw_col].map(
                        Normalisation.is_handicap_check).astype(bool)
                    entry = '"Yes" or "Check"'
                if not mask_yes.any():
                    continue
                rows = ", ".join(
                    str(row) for row in df.loc[mask_yes, Col.EXCEL_ROW_NO])
                logger.warning(
                    f'{entry} has no effect in column "{heading}" (row {rows}) '
                    f'because "{COMMENT_CHAR}" switches the column off.\n'
                    f'  To use it, change the heading to "{col}".\n'
                    f"  See sheet '{self.sheet_name}' in workbook '{self.workbook_name}'."
                )

    def _remove_ignored_rows(self, df: pd.DataFrame) -> pd.DataFrame:
        """Rows marked to be ignored are removed as if they were commented out
        then Col.IGNORE is dropped.
        This is done early BEFORE data validation for normal columns.
        Rows with an unrecognised value are reported as errors, and removed
        so that their other data isn't reported as well.
        :param df: 
        :returns: df without ignored rows and no Col.IGNORE

        """
        rule = yes_no_rule(Col.IGNORE, report_cols=[Col.BOAT_NO, Col.IGNORE])
        run_validation(self, self.df_data_rows(df), [rule])
        mask_bad = rule.error_mask(df)
        mask_ignore = (df[Col.IGNORE].where(~mask_bad)
                       .map(Normalisation.yes_no_value).astype(bool))
        mask: pd.Series = mask_bad | mask_ignore
        return df.loc[~mask].drop(columns=[Col.IGNORE]).copy()


    def _set_competitor_status_column(self, df: pd.DataFrame) -> pd.DataFrame:
        """Add a column indicating audit status
        e.g. REGISTERED, unregistered known, UNKNOWN (unregistered unknown)
        unregistered unknown may be a typo or a visitor.
        Do this early after valid IDs have been created in a race.
        :param df: 
        :returns: 
        """
        df_competitors = self.competitors.df_validated
        registered_ids = df_competitors.loc[df_competitors[Col.REGISTERED], Col.ID]
        known_ids = df_competitors[Col.ID]
        mask_registered = df[Col.ID].isin(registered_ids)
        mask_known = df[Col.ID].isin(known_ids)
        # Initialise
        df[Col.COMPETITOR_STATUS] = CompetitorStatus.UNKNOWN
        df.loc[mask_registered, Col.COMPETITOR_STATUS] = CompetitorStatus.REGISTERED
        df.loc[(~mask_registered & mask_known), Col.COMPETITOR_STATUS] = CompetitorStatus.UNREGISTERED_KNOWN
        df.loc[(~mask_registered & ~mask_known), Col.COMPETITOR_STATUS] = CompetitorStatus.UNKNOWN
        return df

    @classmethod
    def from_df(cls, df: pd.DataFrame, race_no: int,
                competitors: CompetitorsSheet,
                competitor_data: CompetitorData,
                workbook_name: str,
                sheet_name: str) -> RaceSheet:
        return cls(df,
                   workbook_name,
                   sheet_name=sheet_name,
                   sheet_spec=RACE,
                   race_no=race_no,
                   competitors=competitors,
                   competitor_data=competitor_data)

    def validate_raw_data(self, df: pd.DataFrame) -> pd.DataFrame:
        """Validate the column data.
        This runs initial validation before we convert to standard types
        and move on to complex cross-column validation.
        For exmaple: Check for scoring_codes in wrong columns or weird strings.
        """
        # Classify the data types in each cell of a race sheet.
        df_types = df_classify_cell_types(df, self.sheet_spec)

        # df with junk rows and columns ignored:
        df = self.df_data_rows(df)

        # logger.debug('df \t= \n%s', df.to_string(max_rows=14, float_format=lambda x: f"{x:.3f}")) # yapf: disable
        # ==============================================================
        # Data check rules.
        rules = [
            # Basic check because unique ID is built on BOAT_NO:
            ValidationRule(
                id=Col.BOAT_NO + " DUPLICATE",
                error_mask=lambda df: (
                    df[Col.BOAT_NO].notna() &
                    df[Col.BOAT_NO].astype("string").str.strip() #
                    .duplicated(keep=False)),
                issue=f'Duplicate "{Col.BOAT_NO}".',
                report_cols=[Col.BOAT_NO],
                severity=Severity.ERROR,
            ),
            # Possible deliberate empty line.
            ValidationRule(
                id=Col.BOAT_NO + " MISSING INCOMPLETE LINE",
                error_mask=lambda df: (
                    df[Col.BOAT_NO].isna()
                    & (df[Col.TIME_FINISH_HMS].isna() &
                       df[Col.TIME_ELAPSED_HMS].isna())
                ),
                issue=f'Possible incomplete line; missing "{Col.BOAT_NO}" and time data.',
                report_cols=[
                    Col.BOAT_NO, Col.TIME_FINISH_HMS, Col.TIME_ELAPSED_HMS
                ],
                severity=Severity.WARNING,
            ),
            # Likely error:
            ValidationRule(
                id=Col.BOAT_NO + " MISSING",
                error_mask=lambda df: (
                    df[Col.BOAT_NO].isna()
                    & (df[Col.TIME_FINISH_HMS].notna() |
                       df[Col.TIME_ELAPSED_HMS].notna())
                    #     df_types[Col.TIME_FINISH_HMS].eq(CellType.TIME)
                    #     | df_types[Col.TIME_FINISH_HMS].eq(CellType.TIME_STR)
                    #     | df_types[Col.TIME_ELAPSED_HMS].eq(CellType.TIME)
                    #     | df_types[Col.TIME_ELAPSED_HMS].eq(CellType.TIME_STR)
                    # )
                ),
                issue=f'Missing "{Col.BOAT_NO}".',
                report_cols=[
                    Col.BOAT_NO,
                    #Col.TIME_FINISH_HMS, Col.TIME_ELAPSED_HMS,
                    #Col.SCORING_CODE, Col.SCORING_PENALTY_OR_REDRESS
                ],
                severity=Severity.ERROR,
            ),
            # --------------------------------------------------------------
            handicap_exclude_rule(),
            # --------------------------------------------------------------
            # Scoring code found in wrong column:
            ValidationRule(
                id=Col.SCORING_CODE + " WRONG COLUMN FINISH",
                error_mask=lambda df: (
                    df_types[Col.TIME_FINISH_HMS].eq(CellType.SCORING_CODE)
                ),
                issue=f'"{Col.SCORING_CODE}" found in "{Col.TIME_FINISH_HMS}" column!\n'
                f'Should be a single code in the "{Col.SCORING_CODE}" column.',
                report_cols=[
                    Col.BOAT_NO, Col.SCORING_CODE,
                    Col.TIME_FINISH_HMS
                ],
                severity=Severity.ERROR,
            ),
            ValidationRule(
                id=Col.SCORING_CODE + " WRONG COLUMN ELAPSED",
                error_mask=lambda df: (
                    df_types[Col.TIME_ELAPSED_HMS].eq(CellType.SCORING_CODE)
                ),
                issue=f'"{Col.SCORING_CODE}" found in "{Col.TIME_ELAPSED_HMS}" column!\n'
                f'Should be a single code in the "{Col.SCORING_CODE}" column.',
                report_cols=[
                    Col.BOAT_NO, Col.SCORING_CODE,
                    Col.TIME_ELAPSED_HMS
                ],
                severity=Severity.ERROR,
            ),
            ValidationRule(
                id=Col.SCORING_CODE + " WRONG COLUMN REDRESS",
                error_mask=lambda df: (
                    df_types[Col.SCORING_ADJUSTMENT].eq(CellType.SCORING_CODE)
                ),
                issue=f'"{Col.SCORING_CODE}" found in "{Col.SCORING_ADJUSTMENT}" column!\n'
                f'Should be a single code in the "{Col.SCORING_CODE}" column.',
                report_cols=[
                    Col.BOAT_NO, Col.SCORING_CODE,
                    Col.SCORING_ADJUSTMENT
                ],
                severity=Severity.ERROR,
            ),
            # --------------------------------------------------------------
            # Invalid value/string found:
            ValidationRule(
                id=Col.TIME_START_HMS + " INVALID",
                error_mask=lambda df: (
                    ~(df_types[Col.TIME_START_HMS].isna() |
                     df_types[Col.TIME_START_HMS].eq(CellType.TIME) |
                     df_types[Col.TIME_START_HMS].eq(CellType.TIME_STR))
                ),
                issue=
                f'Unrecognised value in "{Col.TIME_START_HMS}" column!',
                report_cols=[
                    Col.BOAT_NO,
                    Col.TIME_START_HMS,
                ],
                severity=Severity.ERROR,
            ),
            # --------------------------------------------------------------
            ValidationRule(
                id=Col.TIME_FINISH_HMS + " DATETIME",
                error_mask=lambda df: (
                    df_types[Col.TIME_FINISH_HMS].notna() &
                    (df_types[Col.TIME_FINISH_HMS].eq(CellType.DATETIME) |
                     df_types[Col.TIME_FINISH_HMS].eq(CellType.DATETIME_STR))
                ),
                issue="A combined date and time was found where a simple time is expected "
                f"in the \"{Col.TIME_FINISH_HMS}\" column!\n"
                "Check your data carefully by moving to the spreadsheet cell and comparing the value "
                "displayed in the forumula bar (above the column headings) to the value "
                "displayed in the cell. Reformating the cell may also expose the problem.\n"
                "It may be safer to delete the cell and re-enter the data!"
                ,
                report_cols=[
                    Col.BOAT_NO,
                    Col.TIME_FINISH_HMS,
                ],
                severity=Severity.ERROR,
            ),
            ValidationRule(
                id=Col.TIME_FINISH_HMS + " INVALID",
                error_mask=lambda df: (
                    # We check for DATETIME elsewhere so we exclude that case:
                    ~(df_types[Col.TIME_FINISH_HMS].eq(CellType.DATETIME) |
                      df_types[Col.TIME_FINISH_HMS].eq(CellType.DATETIME_STR)) &
                    ~(df_types[Col.TIME_FINISH_HMS].isna() |
                     df_types[Col.TIME_FINISH_HMS].eq(CellType.TIME) |
                     df_types[Col.TIME_FINISH_HMS].eq(CellType.TIME_STR))
                ),
                issue=
                f'Unrecognised value in "{Col.TIME_FINISH_HMS}" column!',
                report_cols=[
                    Col.BOAT_NO,
                    Col.TIME_FINISH_HMS,
                ],
                severity=Severity.ERROR,
            ),
            ValidationRule(
                id=Col.TIME_ELAPSED_HMS + " INVALID",
                error_mask=lambda df: (
                    ~(df_types[Col.TIME_ELAPSED_HMS].isna() |
                     df_types[Col.TIME_ELAPSED_HMS].eq(CellType.TIME) |
                     df_types[Col.TIME_ELAPSED_HMS].eq(CellType.TIME_STR))
                ),
                issue=
                f'Unrecognised value in "{Col.TIME_ELAPSED_HMS}" column!',
                report_cols=[
                    Col.BOAT_NO,
                    Col.TIME_ELAPSED_HMS,
                ],
                severity=Severity.ERROR,
            ),
            # --------------------------------------------------------------
            # Missing:
            ValidationRule(
                id=Col.START_DATE + " MISSING",
                # Test for one value in row 0.
                error_mask=lambda df: (
                    ~df[Col.START_DATE].astype("string").notna()
                    # First row mask
                    & (df.index == df.index[0])),
                issue=f'Missing "{Col.START_DATE}" in Row 2.\n'
                'International form is best YYYY-MM-DD, e.g. 2027-01-31.',
                report_cols=[
                    Col.START_DATE,
                ],
                severity=Severity.WARNING,
            ),
            ValidationRule(
                id=Col.TIME_START_HMS + " MISSING",
                # Test for one value in row 0.
                error_mask=lambda df: (
                    ~df[Col.TIME_START_HMS].astype("string").notna()
                    # First row mask
                    & (df.index == df.index[0])),
                issue=f'Missing "{Col.TIME_START_HMS}" in Row 2.\n'
                'International form is best YYYY-MM-DD, e.g. 2027-01-31.',
                report_cols=[
                    Col.TIME_START_HMS,
                ],
                severity=Severity.ERROR,
            ),
            # --------------------------------------------------------------
            # Extra values:
            ValidationRule(
                id=Col.RACE_NAME + " EXTRA VALUES",
                error_mask=lambda df: (
                    # Test no values in row 1 onwards:
                    df[Col.RACE_NAME].astype("string").notna()
                    # Trick to force row0 = False
                    & (df.index != df.index[0])),
                issue=f'Extra or misplaced value in "{Col.RACE_NAME}" column.\n'
                'It only needs one value in Row 2.',
                report_cols=[
                    Col.RACE_NAME,
                ],
                severity=Severity.WARNING,
            ),
            ValidationRule(
                id=Col.START_DATE + " EXTRA VALUES",
                error_mask=lambda df: (
                    # Test no values in row 1 onwards:
                    df[Col.START_DATE].notna()
                    # Trick to force row0 = False
                    & (df.index != df.index[0])),
                issue=f'Extra or misplaced value in "{Col.START_DATE}" column.\n'
                'It only needs one value in Row 2.',
                report_cols=[
                    Col.START_DATE,
                ],
                severity=Severity.WARNING,
            ),
            ValidationRule(
                id=Col.TIME_START_HMS + " EXTRA VALUES",
                error_mask=lambda df: (
                    # Test no values in row 1 onwards:
                    df[Col.TIME_START_HMS].notna()
                    # Trick to force row0 = False
                    & (df.index != df.index[0])),
                issue=f'Extra or misplaced value in "{Col.TIME_START_HMS}" column.\n'
                'It only needs one value in Row 2.',
                report_cols=[
                    Col.TIME_START_HMS,
                ],
                severity=Severity.ERROR,
            ),
            # --------------------------------------------------------------
            # Simple Scoring Code related issues:
            # More complex cross-column relationship issues are checked elsewhere.
            ValidationRule(
                id=Col.SCORING_CODE + " UNRECOGNISED",
                error_mask=lambda df: (
                    ~(df_types[Col.SCORING_CODE].isna() |
                    df_types[Col.SCORING_CODE].eq(CellType.SCORING_CODE))
                ),
                issue=f'Unrecognised value found in "{Col.SCORING_CODE}" column!\n'
                f'Must be a legitmate "{Col.SCORING_CODE}".',
                report_cols=[
                    Col.BOAT_NO, Col.SCORING_CODE,
                ],
                severity=Severity.ERROR,
            ),
            ValidationRule(
                id=Col.SCORING_ADJUSTMENT + " UNRECOGNISED",
                error_mask=lambda df: (
                    ~(df_types[Col.SCORING_ADJUSTMENT].isna()
                      | df_types[Col.SCORING_ADJUSTMENT].eq(CellType.FLOAT)
                      | df_types[Col.SCORING_ADJUSTMENT].eq(CellType.FLOAT_STR)
                      | df_types[Col.SCORING_ADJUSTMENT].eq(CellType.INT)
                      | df_types[Col.SCORING_ADJUSTMENT].eq(CellType.INT_STR)
                      # | df_types[Col.SCORING_PENALTY_OR_REDRESS].eq(CellType.FLOAT_STR)
                      )
                ),
                issue=f'Unrecognised value found in "{Col.SCORING_ADJUSTMENT}" column!\n'
                f'Must be a number.',
                report_cols=[
                    Col.BOAT_NO, Col.SCORING_ADJUSTMENT,
                ],
                severity=Severity.ERROR,
            ),
            ValidationRule(
                id=Col.SCORING_ADJUSTMENT + " BLANK_EXPECTED",
                error_mask=lambda df:
                (df[Col.SCORING_CODE].isna()
                 & df[Col.SCORING_ADJUSTMENT].notna()),
                issue=
                f'If "{Col.SCORING_CODE}" is blank, "{Col.SCORING_ADJUSTMENT}" should be blank too!',
                report_cols=[
                    Col.BOAT_NO, Col.SCORING_CODE,
                    Col.SCORING_ADJUSTMENT
                ],
                severity=Severity.WARNING,
            ),
            # --------------------------------------------------------------
        ] # yapf: disable

        return run_validation(self, df, rules)

    def normalise_types(self, df: pd.DataFrame) -> pd.DataFrame:
        """Normalise types on column validated DataFrame
        Do this prior to complex cross column validation.
        :param df: 
        :returns: df with column types
        """
        string_cols = [
            Col.ID, Col.RACE_NAME, Col.BOAT_NO, Col.SCORING_CODE, Col.COMMENT
        ]
        cols = [col for col in string_cols if col in df.columns]
        df[cols] = df[cols].astype("string")

        # NOte: Convert to string first because some values may be strings:
        df[Col.START_DATE] = pd.to_datetime(
            df[Col.START_DATE].astype("string"))
        df[Col.TIME_START_HMS] = pd.to_timedelta(
            df[Col.TIME_START_HMS].astype("string"))  # type: ignore
        df[Col.TIME_FINISH_HMS] = pd.to_timedelta(
            df[Col.TIME_FINISH_HMS].astype("string"))  # type: ignore
        df[Col.TIME_ELAPSED_HMS] = pd.to_timedelta(
            df[Col.TIME_ELAPSED_HMS].astype("string"))  # type: ignore

        df[Col.SCORING_ADJUSTMENT] = pd.to_numeric(
            df[Col.SCORING_ADJUSTMENT]).astype("Float64")  # type: ignore # yapf: disable

        # logger.debug('df \t= \n%s', df.to_string(max_rows=14, float_format=lambda x: f"{x:.3f}")) # yapf: disable
        # logger.debug(f'df.types \t= \n{df.dtypes}')  # or df.dtypes["A"]
        return df

    def fill_columns(self, df: pd.DataFrame) -> pd.DataFrame:
        """Fill whole columns with one value from the first row
        e.g. Col.START_DATE
        :param df: 
        :returns: 
        """
        # Force fill whole column:
        df[Col.RACE_NAME] = df[Col.RACE_NAME].bfill().ffill()
        df[Col.START_DATE] = df[Col.START_DATE].bfill().ffill()
        first = df[Col.TIME_START_HMS].iloc[0]
        if pd.notna(first):  # ensure type doesn't change to datetime on fill.
            df[Col.TIME_START_HMS] = first
        return df

    def validate_normalised_data(self, df: pd.DataFrame) -> pd.DataFrame:
        """Extra validation specific to this Sheet

        :returns: updated df
        """
        # --------------------------------------------------------------
        df = df.copy()
        #logger.debug('df \t= \n%s', df.to_string(max_rows=14, float_format=lambda x: f"{x:.3f}")) # yapf: disable
        df = self.validate_scoring_codes_penalties_times(df)
        df = self.validate_handicap_exclude(df)
        df = self.validate_race(df)
        df = self.validate_race_competitors(df)
        return df

    def _penalties_num(self, df: pd.DataFrame) -> pd.Series:
        """Create a cached value using the df."""
        col = "_penalties_num"
        if col not in df:
            df[col] = pd.to_numeric(df[Col.SCORING_ADJUSTMENT],
                                    errors="coerce")
        return df[col]  # type: ignore

    def _invalid_penalty_mask(self, df: pd.DataFrame, scoring_code: str,
                              req: ScoringPenaltyRequirement) -> pd.Series:
        """Masks for different types of invalid penalties.
        :param df: 
        :param scoring_code: 
        :param req: 
        :returns: mask
        """

        mask_code = df[Col.SCORING_CODE] == scoring_code
        p = self._penalties_num(df)
        pen = df[Col.SCORING_ADJUSTMENT]

        if req == ScoringPenaltyRequirement.NEGATIVE_REQUIRED:
            return mask_code & (p.isna() | (p >= 0))
        elif req == ScoringPenaltyRequirement.POSITIVE_REQUIRED:
            return mask_code & (p.isna() | (p <= 0))
        elif req == ScoringPenaltyRequirement.NONE_ALLOWED:
            return mask_code & pen.notna()
        else:
            raise ValueError(f"Unhandled requirement: {req}")

    def _penalty_issue(self, scoring_code: str,
                       req: ScoringPenaltyRequirement) -> str:
        """Return issue for given error.
        :param scoring_code: 
        :param req: 
        :returns: 
        """
        if req == ScoringPenaltyRequirement.NEGATIVE_REQUIRED:
            return f'"{scoring_code}" requires a negative "{Col.SCORING_ADJUSTMENT}" value!'
        elif req == ScoringPenaltyRequirement.POSITIVE_REQUIRED:
            return f'"{scoring_code}" requires a positive "{Col.SCORING_ADJUSTMENT}" value!'
        elif req == ScoringPenaltyRequirement.NONE_ALLOWED:
            return f'"{Col.SCORING_ADJUSTMENT}" should be empty for "{scoring_code}"!'
        else:
            raise ValueError(f"Unhandled requirement: {req}")

    def _make_penalty_rule(self, scoring_code: str,
                          req: ScoringPenaltyRequirement) -> ValidationRule:
        """Build the ValidationRule for a given scoring_code."""
        return ValidationRule(
            id=f"{scoring_code}_{req.name}",
            # Ensure we pass on each value from call:
            error_mask=lambda df, scoring_code=scoring_code, req=req: (
                self._invalid_penalty_mask(df, scoring_code, req)),
            issue=self._penalty_issue(scoring_code, req),
            report_cols=[
                Col.BOAT_NO,
                Col.SCORING_CODE,
                Col.SCORING_ADJUSTMENT,
            ],
        )
    def valid_time(self, df):
        """Series of valid time combinations.
        Helper to reduce duplication."""
        return (
            (df[Col.TIME_START_HMS].notna() & df[Col.TIME_FINISH_HMS].notna())
            | df[Col.TIME_ELAPSED_HMS].notna())

    def validate_scoring_codes_penalties_times(
            self, df_validated: pd.DataFrame) -> pd.DataFrame:
        """Ensure the SCORING_CODE and SCORING_PENALTY_OR_REDRESS and
        Col.TIME_FINISH_HMS OR `Col.TIME_ELAPSED_HMS` are a valid match.
        Assumes data is normalised, e.g. blank times are pd.NaT, blanks are pd.NA
        Assumes codes are valid.
        """
        # # A fully empty column is NaN not pd.NA so we ensure pd.NAs:
        # df_validated[Col.SCORING_CODE] = df_validated[Col.SCORING_CODE].astype(
        #     "string")
        # ==============================================================
        # Check Col.SCORING_PENALTY_OR_REDRESS values make sense:
        rules = [
            self._make_penalty_rule(code, spec.scoring_penalty_req)
            for code, spec in ALL_INPUT_CODE_SPECS.items()
        ]

        # ==============================================================
        for code, spec in ALL_INPUT_CODE_SPECS.items():
            if spec.times_req == ValidTimeRequirement.FORBIDDEN:
                rules.append(
                    ValidationRule(
                        id=f"{code}_FORBIDDEN_TIME",
                        error_mask=lambda df, code=code: (
                            df[Col.BOAT_NO].notna() & ((df[Col.SCORING_CODE] == code)
                            & (df[Col.TIME_FINISH_HMS].notna()
                               | df[Col.TIME_ELAPSED_HMS].notna()))),
                        issue=
                        f'"{code}" requires a blank "{Col.TIME_FINISH_HMS}" and "{Col.TIME_ELAPSED_HMS}"!',
                        report_cols=[
                            Col.BOAT_NO, Col.TIME_FINISH_HMS,
                            Col.TIME_ELAPSED_HMS, Col.SCORING_CODE
                        ],
                        severity=Severity.WARNING,
                    ))
            elif spec.times_req == ValidTimeRequirement.REQUIRED:
                rules.append(
                    ValidationRule(
                        id=f"{code}_REQUIRED_TIME",
                        error_mask=lambda df, code=code: (
                            df[Col.BOAT_NO].notna() & (df[Col.SCORING_CODE] == code)
                            & ~self.valid_time(df)),
                        issue=
                        f'"{code}" requires a "{Col.TIME_START_HMS}" and "{Col.TIME_FINISH_HMS}"\nOR an "{Col.TIME_ELAPSED_HMS}"!\n'
                        f'Until then it scores the same points as a "{Code.DID_NOT_COMPETE}".',
                        report_cols=[
                            Col.BOAT_NO, Col.TIME_START_HMS,
                            Col.TIME_FINISH_HMS, Col.TIME_ELAPSED_HMS,
                            Col.SCORING_CODE
                        ],
                        severity=Severity.WARNING,
                    ))

        # ==============================================================
        # Check Blank field for Col.SCORING_CODE has matching valid time data:
        rules.append(
            ValidationRule(
                id="NA",
                error_mask=lambda df: (df[Col.BOAT_NO].notna() & (df[Col.SCORING_CODE].isna()
                                       & ~self.valid_time(df))),
                issue=f'This entry requires a proper:\n'
                f'"{Col.TIME_START_HMS}" and "{Col.TIME_FINISH_HMS}"; OR "{Col.TIME_ELAPSED_HMS}";\nOR a "{Code.DID_NOT_COMPETE}", "{Code.DID_NOT_FINISH}" or similar "{Col.SCORING_CODE}"!\n'
                f'Until then it scores the same points as a "{Code.DID_NOT_COMPETE}".',
                report_cols=[
                    Col.BOAT_NO, Col.TIME_START_HMS, Col.TIME_FINISH_HMS,
                    Col.TIME_ELAPSED_HMS, Col.SCORING_CODE,
                    Col.SCORING_ADJUSTMENT
                ],
                severity=Severity.WARNING,
            ))

        # ==============================================================

        return run_validation(self, df_validated, rules)

    def validate_handicap_exclude(self, df: pd.DataFrame) -> pd.DataFrame:
        """Warn about results excluded from handicapping without a reason
        or where the exclusion does nothing.
        :param df: normalised data
        :returns: df
        """

        def mask_usable(df: pd.DataFrame) -> pd.Series:
            """Results that would otherwise be used for handicapping."""
            return self.valid_time(df) & (
                df[Col.SCORING_CODE].isna()
                | df[Col.SCORING_CODE].isin(
                    scoring_codes_selection(is_points_adjustment=True)))

        def mask_no_reason(df: pd.DataFrame) -> pd.Series:
            if Col.COMMENT not in df.columns:  # optional column
                return pd.Series(True, index=df.index)
            return df[Col.COMMENT].fillna("").str.strip().eq("")

        comment_cols = [Col.COMMENT] if Col.COMMENT in df.columns else []
        rules = [
            ValidationRule(
                id=Col.HANDICAP_EXCLUDE + " NO REASON",
                error_mask=lambda df: (df[Col.HANDICAP_EXCLUDE].eq(True)
                                       & mask_usable(df) & mask_no_reason(df)),
                issue=f'"{Col.HANDICAP_EXCLUDE}" affects every boat\'s handicap.\n'
                f'Give the reason in the "{Col.COMMENT}" column.',
                report_cols=[Col.BOAT_NO, Col.HANDICAP_EXCLUDE, *comment_cols],
                severity=Severity.WARNING,
            ),
            ValidationRule(
                id=Col.HANDICAP_EXCLUDE + " NO EFFECT",
                error_mask=lambda df: ((df[Col.HANDICAP_EXCLUDE].eq(True)
                                        | df[Col.HANDICAP_CHECK])
                                       & df[Col.BOAT_NO].notna()
                                       & ~mask_usable(df)),
                issue=f'"{Col.HANDICAP_EXCLUDE}" has no effect here: '
                'this result isn\'t used for handicapping anyway.',
                report_cols=[
                    Col.BOAT_NO, Col.HANDICAP_EXCLUDE, Col.SCORING_CODE
                ],
                severity=Severity.WARNING,
            ),
        ]
        return run_validation(self, df, rules)

    def validate_race(self, df_validated: pd.DataFrame):
        """Calc and validate complex time relationships.
        Fixes types.
        Ensures we have a valid Elapsed Time if possible.
        Converts frame to multi-index for processing and combining with Competitors.
        This assumes all data is valid or NA.
        """
        df_validated = df_validated.dropna(subset=[canonical(
            Col.BOAT_NO)]).copy()  # drop rows without sail numbers
        #logger.debug(f'df_race_raw \t= \n{df_race_raw}')

        # --------------------------------------------------------------
        # Initialise
        # df_validated[Col.VALID_PLACING_TIME] = False
        df_validated[Col.TIME_ELAPSED_RAW] = np.nan  # 0.0

        # --------------------------------------------------------------
        # If TIME_FINISH_HMS and TIME_ELAPSED_HMS, data TIME_ELAPSED_HMS takes precedence:
        mask_finish = (df_validated[Col.TIME_FINISH_HMS].notna()
                       & df_validated[Col.TIME_START_HMS].notna()
                       & df_validated[Col.TIME_ELAPSED_HMS].isna())

        df_validated.loc[mask_finish, Col.TIME_ELAPSED_HMS] = (
            df_validated.loc[mask_finish, Col.TIME_FINISH_HMS] -
            df_validated.loc[mask_finish, Col.TIME_START_HMS])
        # self.df.loc[mask_finish, [Col.VALID, Col.STATUS]] = [True, "OK"]
        # --------------------------------------------------------------
        mask_elapsed_valid = (
            df_validated[Col.TIME_ELAPSED_HMS].notna() &
            (df_validated[Col.SCORING_CODE].isin(
                scoring_codes_selection(is_points_adjustment=True))
             | df_validated[Col.SCORING_CODE].isna()))
        # df_validated.loc[mask_elapsed_valid, Col.VALID_PLACING_TIME] = True
        # with pd.option_context("display.max_rows", None, "display.max_columns", None, "display.width", 0, "display.max_colwidth", None, "display.precision", 3, "display.expand_frame_repr", False): # yapf: disable
        #     logger.debug(f'mask_elapsed_valid \t= \n{mask_elapsed_valid}')
        #     logger.debug(f'df_validated \t= \n{df_validated}')
        #     logger.debug(f'df_validated.types \t= \n{df_validated.dtypes}')
        # --------------------------------------------------------------
        mask_elapsed_and_start = (df_validated[Col.TIME_ELAPSED_HMS].notna()
                                  & df_validated[Col.TIME_START_HMS].notna())
        df_validated.loc[mask_elapsed_and_start, Col.TIME_FINISH_HMS] = (
            df_validated.loc[mask_elapsed_and_start, Col.TIME_START_HMS] +
            df_validated.loc[mask_elapsed_and_start, Col.TIME_ELAPSED_HMS])
        # --------------------------------------------------------------
        mask_elapsed_present = df_validated[Col.TIME_ELAPSED_HMS].notna()
        df_validated.loc[mask_elapsed_present, Col.TIME_ELAPSED_RAW] = (
            df_validated.loc[mask_elapsed_present,
                             Col.TIME_ELAPSED_HMS].dt.total_seconds())
        # --------------------------------------------------------------
        # Don't place-score non-registered boats:
        # FIXME:
        #  2026-08-24 08:02: Putting Code.DID_NOT_REGISTER in a column is DEPRECATED.
        #  2026-11-06 10:17: is it???
        # df_validated.loc[mask_not_registered, Col.VALID_PLACING_TIME] = False

        # ==============================================================
        # logger.warning('FIXME: This is too late.  Needs to occur as soon as sail number is validated.')
        # df_validated = get_id(df_validated,
        #                                     self.competitor_data.map_alias_to_id,
        #                                     workbook_name=self.workbook_name,
        #                                     sheet_name=self.sheet_name)
        # Add key cols:
        df_validated[Col.RACE_NO] = self.race_no
        df_validated[Col.SHEET] = self.sheet_name  # keep a record of this in the frame. yapf: disable
        df_validated = self._set_competitor_status_column(df_validated)

        # Fix column order...
        NEW_COLS = [Col.RACE_NO, Col.SHEET]
        cols = (NEW_COLS + [c for c in df_validated if c not in NEW_COLS])
        df_validated = pd.DataFrame(df_validated[cols])
        df_validated = order_columns(df_validated, race_cols_order)  # tidy
        # ==============================================================
        # logger.debug('df_validated \t= \n%s', df_validated.to_string(max_rows=14, float_format=lambda x: f"{x:.3f}")) # yapf: disable
        # logger.debug(f'df_validated.types \t= \n{df_validated.dtypes}')

        return df_validated

    def validate_race_competitors(self, df_race_validated: pd.DataFrame):
        """Validates the race in terms of registered competitors.
        Is a registered competitor missing from this race?
        Note: self.df is multi-index[Col.RACE_NO, Col.ID] with one race number.
        Note: Reporting is done elsewhere based on examining all races.
        :returns: races df_validated

        """
        # logger.debug('df_race_validated \t= \n%s', df_race_validated.to_string(max_rows=14, float_format=lambda x: f"{x:.3f}")) # yapf: disable
        expected_ids = set(self.competitors.df_validated.loc[
            self.competitors.df_validated[Col.REGISTERED], Col.ID])
        present_ids = set(df_race_validated[Col.ID])
        missing_ids = list(expected_ids - present_ids)  # should be counted but missing from race.

        # from pprint import pformat
        # logger.debug(f'expected_ids \t= \n{pformat(expected_ids, width=140, sort_dicts=False)}') # yapf: disable
        # logger.debug(f'present_ids \t= \n{pformat(present_ids, width=140, sort_dicts=False)}') # yapf: disable
        # logger.debug(f'missing_ids \t= \n{pformat(missing_ids, width=140, sort_dicts=False)}') # yapf: disable

        if missing_ids:
            # Create race entry from competitor data for registered competitors missing from this race!
            mask_missing = self.competitors.df_validated[Col.ID].isin(missing_ids)
            missing_ids = (self.competitors.df_validated #
                           .loc[mask_missing, Col.ID].to_numpy())
            boat_nos = (self.competitors.df_validated.loc[mask_missing, Col.ALIASES] #
                        .map(lambda aliases: aliases[0] if aliases else pd.NA).to_numpy())

            # BEWARE!: WRONG TYPES HERE WILL CRASH THE CODE!
            df_new_competitors_in_race = pd.DataFrame(
                {
                    Col.RACE_NO: self.race_no,
                    Col.ID: missing_ids,
                    Col.SHEET: df_race_validated[Col.SHEET].iloc[0],
                    Col.RACE_NAME: df_race_validated[Col.RACE_NAME].iloc[0],
                    Col.START_DATE: df_race_validated[Col.START_DATE].iloc[0],
                    Col.TIME_START_HMS: df_race_validated[Col.TIME_START_HMS].iloc[0],
                    Col.BOAT_NO: boat_nos,
                    # For NaT to be the right type do this trick:
                    Col.TIME_ELAPSED_HMS: pd.Series([pd.NaT] * len(missing_ids),
                              dtype="timedelta64[ns]"),  # trick to get timedelta NaTs.
                    Col.SCORING_CODE: Code.DID_NOT_COMPETE,
                    Col.HANDICAP_EXCLUDE: False,
                    Col.HANDICAP_CHECK: False,
                    Col.TIME_ELAPSED_RAW: np.nan,
                    Col.COMMENT: "Missing race entry for this competitor added!",
                    Col.EXCEL_ROW_NO: pd.NA,
                    Col.ADDED_AUTOMATICALLY: True,
                },
                ) # yapf: disable

            # Needs no index, just identical columns:
            df_race_validated = (pd.concat(
                [df_race_validated, df_new_competitors_in_race],
                ignore_index=True,
            ).reset_index(drop=True))  # Tidy index.

            logger.debug('With missing added: df_race_validated \t= \n%s', df_race_validated.to_string(max_rows=50, float_format=lambda x: f"{x:.3f}")) # yapf: disable


        # ==============================================================
        # logger.debug(f'Race {self.race_no}: expected_ids  \t= {expected_ids}') # yapf: disable
        # logger.debug(f'Race {self.race_no}: missing_ids   \t= {missing_ids}') # yapf: disable
        # logger.debug('self.competitors.df_validated \t= \n%s', self.competitors.df_validated.to_string(max_rows=14, float_format=lambda x: f"{x:.3f}")) # yapf: disable
        # logger.debug('df_race_validated \t= \n%s', df_race_validated.to_string(max_rows=14, float_format=lambda x: f"{x:.3f}")) # yapf: disable

        return df_race_validated


    def process(self, df: pd.DataFrame) -> pd.DataFrame:
        """Final cleanup.
            """
        df = df.copy()
        # Set some types:
        string_cols = [col for col in [Col.RACE_NAME, Col.SHEET, Col.BOAT_NO, Col.COMMENT, Col.ID]
                       if col in df.columns]
        df[string_cols] = df[string_cols].astype("string")

        #logger.debug('df \t= \n%s', df.to_string(max_rows=14, float_format=lambda x: f"{x:.3f}")) # yapf: disable
        # logger.debug(f'df.types \t= \n{df.dtypes}')
        return df


    def boat_no_to_ID(self, boat_no) -> str:
        """Convert Boat/Sail No to an ID.
        Used on unknown boats."""
        return str(boat_no).strip().upper()

    def get_id(self,
        df: pd.DataFrame,
        map_alias_to_id: dict,
    ):
        """Normalises Boat No then get ID
        from competitors map or creates and id.
        """
        df = df.copy()  # necessary!
        # Normalise:
        df[Col.BOAT_NO] = (
            df[Col.BOAT_NO]
            .astype("string")
            .str.strip()
        )
        # Initialise:
        df[Col.ID] = df[Col.BOAT_NO].apply(self.boat_no_to_ID)
        # Next overwrite with known aliases:
        df[Col.ID] = (
            df[Col.BOAT_NO].map(map_alias_to_id)  # type: ignore
            # Only replace where map succeeded:
            .fillna(df[Col.ID]))

        # Move ID to the front:
        col = df.pop(Col.ID)
        df.insert(0, Col.ID, col)
        # logger.debug('df \t= \n%s', df.to_string(max_rows=14, float_format=lambda x: f"{x:.3f}")) # yapf: disable
        return df
