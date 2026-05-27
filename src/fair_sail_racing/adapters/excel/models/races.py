from __future__ import annotations

import logging
import sys
import warnings
from dataclasses import dataclass
from pprint import pformat

import numpy as np
import pandas as pd
from fair_sail_racing.pipeline import (ALL_INPUT_CODE_SPECS, RRS_CODE_SPECS,
                                       scoring_codes, scoring_codes_selection)
from fair_sail_racing.schema import (UNKNOWN_CLASS, YARDSTICK_REFERENCE, Code,
                                     Col, canonical)
from fair_sail_racing.utils import (SheetWarning, create_unique_id_index,
                                    issue_table, order_columns,
                                    race_cols_order, sail_no_to_ID)

from ..normalise import Normalise
from ..specs.base import ScoringPenaltyRequirement, ValidTimeRequirement
from ..specs.race import RACE
from ..validation.engine import (mask_numeric_pre_normalisation,
                                 mask_timedeltas_pre_normalisation,
                                 run_validation)
from ..validation.rules import Severity, ValidationRule
from ..validation.validation import Validator
from ..workbook import ExcelWorkbook
from .base import Sheet
from .competitors import CompetitorsSheet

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
class RaceSheets:
    races: list[RaceSheet]  # races in order

    @classmethod
    def from_workbook(cls, wb: ExcelWorkbook,
                      competitors: CompetitorsSheet) -> RaceSheets:
        races_data = wb.get_race_sheets()
        races = [
            RaceSheet.from_df(df,
                              i,
                              competitors,
                              wb.name,
                              sheet_name=sheet_name)
            for i, sheet_name, df in races_data
        ]
        return cls(races)


@dataclass
class RaceSheet(Sheet):
    """Read and verify a worksheet containing one race.
    Core scratch data is calculated: e.g Elapsed Times, and Yardstick Times.
    """
    race_no: int  # 1...N races in order
    competitors: CompetitorsSheet

    def __post_init__(self):
        # df_pre_normal = self.to_canonical_column_names(self.df_raw)
        df_pre_normal = Normalise.to_canonical_column_names(
            self.df_raw,
            specs=self.SPEC.columns,
            workbook_name=self.workbook_name,
            sheet_name=self.sheet_name)

        # Ensure these columns exist for data tests:
        for col in [
                Col.TIME_START_HMS, Col.TIME_FINISH_HMS, Col.TIME_ELAPSED_HMS
        ]:
            if col not in df_pre_normal.columns:
                df_pre_normal[col] = pd.Series(
                    pd.NaT,
                    index=df_pre_normal.index,
                    dtype="timedelta64[ns]",
                )

        Validator.validate_column_names(
            df_pre_normal,
            col_specs=self.SPEC.columns,
            group_col_specs=self.SPEC.group_columns,
            workbook_name=self.workbook_name,
            sheet_name=self.sheet_name)

        self.validate_data_pre_normalisation(df_pre_normal)
        self.normalise_and_validate_data(df_pre_normal)
        self.df_validated = self.validate_extra()
        self.df_validated = self.process()
        return

    @classmethod
    def from_df(cls, df: pd.DataFrame, race_no: int,
                competitors: CompetitorsSheet, workbook_name: str,
                sheet_name: str) -> RaceSheet:
        return cls(df,
                   workbook_name,
                   sheet_name=sheet_name,
                   SPEC=RACE,
                   race_no=race_no,
                   competitors=competitors)

    def validate_data_pre_normalisation(self, df: pd.DataFrame) -> None:
        """Validate the sheet BEFORE data normalisation.
        e.g. check SAIL_NO data is correct for ID creation.
        For exmaple: Check for scoring_codes in wrong columns or weird strings.
        """
        all_codes = scoring_codes(is_RRS_only=False)

        time_cols = [
            col for col in
            [Col.TIME_START_HMS, Col.TIME_FINISH_HMS, Col.TIME_ELAPSED_HMS]
            if col in df.columns
        ]
        df_masks_timedelta = mask_timedeltas_pre_normalisation(
            df, time_cols, all_codes)

        df_masks_numeric = mask_numeric_pre_normalisation(
            df, [Col.SCORING_PENALTY_OR_REDRESS], all_codes)

        # ==============================================================
        def has_match(df: pd.DataFrame, col: str,
                      match_str: str) -> pd.Series | bool:
            """Helper fn."""
            if col not in df:
                return False
            return df[col] == match_str

        def has_scoring_code(df: pd.DataFrame, col: str) -> pd.Series | bool:
            """Helper fn."""
            if col not in df:
                return False
            return df[col] == "SCORING_CODE"

        # ==============================================================
        rules = [
            # Basic check because unique ID is built on SAIL_NO:
            ValidationRule(
                id=Col.SAIL_NO + " DUPLICATE",
                mask=lambda df: (df[Col.SAIL_NO].astype(str).str.strip().
                                 duplicated(keep=False)),
                issue=f'Duplicate "{Col.SAIL_NO}".',
                report_cols=[
                    Col.SAIL_NO, Col.TIME_FINISH_HMS, Col.TIME_ELAPSED_HMS,
                    Col.SCORING_CODE, Col.SCORING_PENALTY_OR_REDRESS
                ],
                severity=Severity.ERROR,
            ),
            ValidationRule(
                id=Col.SAIL_NO + " MISSING",
                mask=lambda df: (pd.Series(df[Col.SAIL_NO].isna())),
                issue=f'Missing "{Col.SAIL_NO}".',
                report_cols=[
                    Col.SAIL_NO, Col.TIME_FINISH_HMS, Col.TIME_ELAPSED_HMS,
                    Col.SCORING_CODE, Col.SCORING_PENALTY_OR_REDRESS
                ],
                severity=Severity.ERROR,
            ),
            # Scoring code found in wrong column:
            ValidationRule(
                id=f"{Col.SCORING_CODE}_WRONG_COLUMN",
                mask=lambda df:
                (has_scoring_code(df_masks_timedelta, Col.TIME_START_HMS)
                 | has_scoring_code(df_masks_timedelta, Col.TIME_FINISH_HMS)
                 | has_scoring_code(df_masks_timedelta, Col.TIME_ELAPSED_HMS)
                 | has_scoring_code(
                     df_masks_numeric,
                     Col.SCORING_PENALTY_OR_REDRESS,
                 )),
                # mask=lambda df:
                # ((df_masks_timedelta[Col.TIME_START_HMS] == "SCORING_CODE") |
                #  (df_masks_timedelta[Col.TIME_FINISH_HMS] == "SCORING_CODE") |
                #  (df_masks_timedelta[Col.TIME_ELAPSED_HMS] == "SCORING_CODE"
                #   ) |  #
                #  (df_masks_numeric[Col.SCORING_PENALTY_OR_REDRESS] ==
                #   "SCORING_CODE")),
                issue=f'"{Col.SCORING_CODE}" found in wrong column!',
                report_cols=[
                    Col.SAIL_NO, Col.TIME_START_HMS, Col.TIME_FINISH_HMS,
                    Col.TIME_ELAPSED_HMS, Col.SCORING_CODE,
                    Col.SCORING_PENALTY_OR_REDRESS
                ],
                severity=Severity.ERROR,
            ),
            # Invalid value/string found:
            ValidationRule(
                id="INVALID_STRING",
                mask=lambda df: (
                    has_match(df_masks_timedelta, Col.TIME_START_HMS,
                              "INVALID_STRING") |  #
                    has_match(df_masks_timedelta, Col.TIME_FINISH_HMS,
                              "INVALID_STRING") |  #
                    has_match(df_masks_timedelta, Col.TIME_ELAPSED_HMS,
                              "INVALID_STRING") |  #
                    has_match(df_masks_timedelta, Col.
                              SCORING_PENALTY_OR_REDRESS, "INVALID_STRING")),
                #  ((df_masks_timedelta[Col.TIME_START_HMS] == "INVALID_STRING") |
                # (df_masks_timedelta[Col.TIME_FINISH_HMS] == "INVALID_STRING"
                #  ) |  #
                # (df_masks_timedelta[Col.TIME_ELAPSED_HMS] == "INVALID_STRING"
                #  ) | (df_masks_numeric[Col.SCORING_PENALTY_OR_REDRESS] ==
                #       "INVALID_STRING")),
                issue=
                f'Unrecognised value in "{Col.TIME_START_HMS}" or "{Col.TIME_FINISH_HMS}"\nor "{Col.TIME_ELAPSED_HMS}" or "{Col.SCORING_PENALTY_OR_REDRESS}"!',
                report_cols=[
                    Col.SAIL_NO,
                    Col.TIME_START_HMS,
                    Col.TIME_FINISH_HMS,
                    Col.TIME_ELAPSED_HMS,
                    Col.SCORING_PENALTY_OR_REDRESS,
                ],
                severity=Severity.ERROR,  # definitely ERROR
            ),
            ValidationRule(
                id=Col.START_DATE + " MISSING",
                # Test for one value in row 0.
                mask=lambda df: (
                    ~df[Col.START_DATE].astype("string")  #
                    .replace(r"^\s*$", pd.NA, regex=True)  #
                    .notna()
                    # First row mask
                    & (df.index == df.index[0])),
                issue=f'Missing "{Col.START_DATE}" in Row 2.\n'
                'International form is best YYYY-MM-DD, e.g. 2027-01-31.',
                report_cols=[
                    Col.SAIL_NO,
                    Col.START_DATE,
                    Col.TIME_START_HMS,
                ],
                severity=Severity.WARNING,
            ),
            ValidationRule(
                id=Col.START_DATE + " EXTRA VALUES",
                mask=lambda df: (
                    # Test no values in row 1 onwards:
                    df[Col.START_DATE]  #
                    .astype("string")  #
                    .replace(r"^\s*$", pd.NA, regex=True)  #
                    .notna()
                    # Trick to force row0 = False
                    & (df.index != df.index[0])),
                issue=f'Extra or misplaced value in "{Col.START_DATE}" column.\n'
                'It only needs one value in Row 2.',
                report_cols=[
                    Col.SAIL_NO,
                    Col.START_DATE,
                    Col.TIME_START_HMS,
                ],
                severity=Severity.WARNING,
            ),
            ValidationRule(
                id=Col.RACE_NAME + " EXTRA VALUES",
                mask=lambda df: (
                    # Test no values in row 1 onwards:
                    df[Col.RACE_NAME].astype("string")  #
                    .replace(r"^\s*$", pd.NA, regex=True)  #
                    .notna()
                    # Trick to force row0 = False
                    & (df.index != df.index[0])),
                issue=f'Extra or misplaced value in "{Col.RACE_NAME}" column.\n'
                'It only needs one value in Row 2.',
                report_cols=[
                    Col.SAIL_NO,
                    Col.RACE_NAME,
                    Col.START_DATE,
                ],
                severity=Severity.WARNING,
            ),
        ]
        run_validation(self, df, rules)
        return None

    def validate_extra(self) -> pd.DataFrame:
        """Extra validation specific to this Sheet

        :returns: updated copy of df_validated

        """

        # --------------------------------------------------------------
        df_validated = self.df_validated.copy()
        df_validated = self.validate_scoring_codes_penalties_times(
            df_validated)
        df_validated = self.validate_race(df_validated)
        df_validated = self.validate_race_competitors(df_validated)
        return df_validated

    def _penalties_num(self, df: pd.DataFrame) -> pd.Series:
        """Create a cached value using the df."""
        col = "_penalties_num"
        if col not in df:
            df[col] = pd.to_numeric(df[Col.SCORING_PENALTY_OR_REDRESS],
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
        pen = df[Col.SCORING_PENALTY_OR_REDRESS]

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
            return f'"{scoring_code}" requires a negative "{Col.SCORING_PENALTY_OR_REDRESS}" value!'
        elif req == ScoringPenaltyRequirement.POSITIVE_REQUIRED:
            return f'"{scoring_code}" requires a positive "{Col.SCORING_PENALTY_OR_REDRESS}" value!'
        elif req == ScoringPenaltyRequirement.NONE_ALLOWED:
            return f'"{Col.SCORING_PENALTY_OR_REDRESS}" should be empty for "{scoring_code}"!'
        else:
            raise ValueError(f"Unhandled requirement: {req}")

    def make_penalty_rule(self, scoring_code: str,
                          req: ScoringPenaltyRequirement) -> ValidationRule:
        """Build the ValidationRule for a given scoring_code."""
        return ValidationRule(
            id=f"{scoring_code}_{req.name}",
            # Ensure we pass on each value from call:
            mask=lambda df, scoring_code=scoring_code, req=req: self.
            _invalid_penalty_mask(df, scoring_code, req),
            issue=self._penalty_issue(scoring_code, req),
            report_cols=[
                Col.SAIL_NO,
                Col.SCORING_CODE,
                Col.SCORING_PENALTY_OR_REDRESS,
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
        # A fully empty column is NaN not pd.NA so we ensure pd.NAs:
        df_validated[Col.SCORING_CODE] = df_validated[Col.SCORING_CODE].astype(
            "string")
        # ==============================================================

        # Fill times and ensure correct types:
        # Force fill whole column:
        df_validated[Col.RACE_NAME] = df_validated[
            Col.RACE_NAME].bfill().ffill()
        df_validated[Col.START_DATE] = df_validated[
            Col.START_DATE].bfill().ffill()
        first = df_validated[Col.TIME_START_HMS].iloc[0]
        if pd.notna(first):  # ensure type doesn't change to datetime on fill.
            df_validated[Col.TIME_START_HMS] = first
        df_validated[Col.TIME_START_HMS] = pd.to_timedelta(
            df_validated[Col.TIME_START_HMS],  # type: ignore 
            errors="coerce")
        if Col.TIME_FINISH_HMS in df_validated.columns:
            df_validated[Col.TIME_FINISH_HMS] = pd.to_timedelta(
                df_validated[Col.TIME_FINISH_HMS],  # type: ignore 
                errors="coerce")
        if Col.TIME_ELAPSED_HMS in df_validated.columns:
            df_validated[Col.TIME_ELAPSED_HMS] = pd.to_timedelta(
                df_validated[Col.TIME_ELAPSED_HMS],  # type: ignore 
                errors="coerce")
        # ==============================================================
        rules = [
            ValidationRule(
                id="UNRECOGNISED",
                mask=lambda df: (df[Col.SCORING_CODE].notna()
                                 & ~df[Col.SCORING_CODE].isin(
                                     scoring_codes(is_RRS_only=False))),
                issue=f'Unrecoginsed "{Col.SCORING_CODE}"!',
                report_cols=[Col.SAIL_NO, Col.SCORING_CODE],
                severity=Severity.ERROR,
            ),
            ValidationRule(
                id="BLANK_EXPECTED",
                mask=lambda df: (df[Col.SCORING_CODE].isna()
                                 & df[Col.SCORING_PENALTY_OR_REDRESS].notna()),
                issue=
                f'If "{Col.SCORING_CODE}" is blank, "{Col.SCORING_PENALTY_OR_REDRESS}" should be blank too!',
                report_cols=[
                    Col.SAIL_NO, Col.SCORING_CODE,
                    Col.SCORING_PENALTY_OR_REDRESS
                ],
                severity=Severity.WARNING,
            ),
        ]

        # # Note: We expect Col.START_TIME has been filled!
        # mask_valid_time = ((self.df[Col.TIME_FINISH_HMS].notna()
        #                     & self.df[Col.START_TIME].notna())
        #                    | self.df[Col.TIME_ELAPSED_HMS].notna())
        # ==============================================================
        # Check Col.SCORING_PENALTY_OR_REDRESS values make sense:
        rules.extend([
            self.make_penalty_rule(code, spec.scoring_penalty_req)
            for code, spec in ALL_INPUT_CODE_SPECS.items()
        ])

        # ==============================================================
        for code, spec in ALL_INPUT_CODE_SPECS.items():
            if spec.times_req == ValidTimeRequirement.FORBIDDEN:
                rules.append(
                    ValidationRule(
                        id=f"{code}_FORBIDDEN_TIME",
                        mask=lambda df, code=code: (
                            (df[Col.SCORING_CODE] == code)
                            & (df[Col.TIME_FINISH_HMS].notna()
                               | df[Col.TIME_ELAPSED_HMS].notna())),
                        issue=
                        f'"{code}" requires blank "{Col.TIME_FINISH_HMS}" and "{Col.TIME_ELAPSED_HMS}"!',
                        report_cols=[
                            Col.SAIL_NO, Col.TIME_FINISH_HMS,
                            Col.TIME_ELAPSED_HMS, Col.SCORING_CODE
                        ],
                        severity=Severity.WARNING,
                    ))
            elif spec.times_req == ValidTimeRequirement.REQUIRED:
                rules.append(
                    ValidationRule(
                        id=f"{code}_REQUIRED_TIME",
                        mask=lambda df, code=code: (
                            (df[Col.SCORING_CODE] == code)
                            & ~self.valid_time(df)),
                        issue=
                        f'"{code}" requires a "{Col.TIME_START_HMS}" and "{Col.TIME_FINISH_HMS}"\nOR an "{Col.TIME_ELAPSED_HMS}"!',
                        report_cols=[
                            Col.SAIL_NO, Col.TIME_START_HMS,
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
                mask=lambda df: (df[Col.SCORING_CODE].isna()
                                 & ~self.valid_time(df)),
                issue=f'This entry requires a proper:\n'
                f'"{Col.TIME_START_HMS}" and "{Col.TIME_FINISH_HMS}"; OR "{Col.TIME_ELAPSED_HMS}";\nOR a "DNC", "DNF" or similar "{Col.SCORING_CODE}"!',
                report_cols=[
                    Col.SAIL_NO, Col.TIME_START_HMS, Col.TIME_FINISH_HMS,
                    Col.TIME_ELAPSED_HMS, Col.SCORING_CODE,
                    Col.SCORING_PENALTY_OR_REDRESS
                ],
                severity=Severity.WARNING,
            ))

        # ==============================================================
        run_validation(self, df_validated, rules)
        return df_validated

    def validate_race(self, df_validated: pd.DataFrame):
        """Try to do minimal validate and fast fail on error.
        Fixes types.
        Ensures we have a valid Elapsed Time if possible.
        Converts frame to multi-index for processing and combining with Competitors.
        This assumes all data is valid or None.
        Assume types etc are OK.
        """
        df_validated = df_validated.dropna(subset=[canonical(
            Col.SAIL_NO)]).copy()  # drop rows without sail numbers
        #logger.debug(f'df_race_raw \t= \n{df_race_raw}')

        # --------------------------------------------------------------
        # Initialise
        # df_validated[Col.VALID_PLACING_TIME] = False
        df_validated[Col.TIME_ELAPSED_RAW] = np.nan  # 0.0
        # logger.debug(f'self.df.types \t= \n{self.df.dtypes}')
        # with pd.option_context("display.max_rows", 10, "display.max_columns", None, "display.width", 0, "display.max_colwidth", None, "display.precision", 3, "display.expand_frame_repr", False): # yapf: disable
        #     logger.debug(f'self.df \t= \n{self.df}')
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
        # Don't place score not registered boats:
        mask_not_registered = (
            df_validated[Col.SCORING_CODE] == Code.DID_NOT_REGISTER)
        # df_validated.loc[mask_not_registered, Col.VALID_PLACING_TIME] = False

        # ==============================================================
        # Multi-Index DataFrame with Columns in order
        df_validated = create_unique_id_index(df_validated,
                                              workbook_name=self.workbook_name,
                                              sheet_name=self.sheet_name)
        # Make an outer index of the race name:
        df_validated[Col.RACE_NO] = self.race_no
        df_validated[Col.SHEET] = self.sheet_name  # keep a record of this in the frame. yapf: disable
        # Fix column order...
        NEW_COLS = [Col.RACE_NO, Col.SHEET]
        cols = (NEW_COLS + [c for c in df_validated if c not in NEW_COLS])
        df_validated = pd.DataFrame(df_validated[cols])
        # Create multi-index:
        df_validated = (
            df_validated.reset_index()  # ID becomes a column again
            .set_index([Col.RACE_NO, Col.ID])  # multi-index
            .sort_index()  # sort does some kind of tidy.
        )
        df_validated = order_columns(df_validated, race_cols_order)  # tidy
        # ==============================================================
        # with pd.option_context("display.max_rows", None, "display.max_columns", None, "display.width", 0,  "display.max_colwidth", None, "display.precision", 2, "display.expand_frame_repr", False): # yapf: disable
        #     logger.debug(f'self.df  \t= \n{self.df}')
        #     logger.debug(f'self.df.types \t= \n{self.df.dtypes}')
        assert isinstance(df_validated.index, pd.MultiIndex)
        return df_validated

    def validate_race_competitors(self, df_validated: pd.DataFrame):
        """Validates the race in terms of competitors.
        Did we have unregistered visitors?
        Note: self.df is multi-index[Col.RACE_NO, Col.ID] with one race number.
        :returns: 

        """
        # Easy access to useful once-per-race data:
        df_races_meta = (
            df_validated.reset_index()[[
                Col.RACE_NO, Col.SHEET, Col.RACE_NAME, Col.START_DATE,
                Col.TIME_START_HMS
            ]].drop_duplicates(subset=[Col.RACE_NO])  # pyright: ignore
            .set_index(Col.RACE_NO))
        # ==============================================================
        expected_ids = set(self.competitors.df_validated.index[
            self.competitors.df_validated[Col.REGISTERED]])
        all_known_ids = set(self.competitors.df_validated.index)
        # present_ids = set(self.df.index)  # assuming ID is the index
        present_ids = set(df_validated.index.get_level_values(Col.ID))
        #
        missing_ids = expected_ids - present_ids  # should be counted but missing from race.
        new_unknown_ids = present_ids - all_known_ids  # seen for the first time in this race.  Perhaps an error!
        non_counted_ids = present_ids - expected_ids  # These shouldn't be counted.

        # ==============================================================
        if non_counted_ids:
            logger.warning(
                'FIXME: Col.VALID_PLACING_TIME is deprecated! Need alternative approach here.'
            )
            idx = pd.IndexSlice
            race_no = df_validated.index.get_level_values(Col.RACE_NO)[0]
            # df_validated.loc[idx[race_no, list(non_counted_ids)],
            #                  Col.VALID_PLACING_TIME] = False
            # race_no = self.df.index.get_level_values(Col.RACE_NO)[0]
            # self.df.loc[list(non_counted_ids),
            #             (race_no, Col.STATUS)] = CODE_SPECS["NOT_REGISTERED"]  # Not Counted

        # ++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++
        if missing_ids:
            df_missing = (
                self.competitors.df_validated.loc[list(missing_ids), :].assign(
                    Issue="Missing from this race sheet!"))
            ERROR_COLS = [Col.SAIL_NO, Col.BOAT_NAME, Col.ISSUE]
            table_str, _ = issue_table(
                pd.DataFrame(
                    df_missing[ERROR_COLS].sort_values(by=Col.SAIL_NO)))
            logger.warning("Race %s: %d registered competitors missing:",
                           self.race_no, len(df_missing))
            warnings.warn(
                SheetWarning(
                    f'Note: Entries for registered competitors are missing from Race {self.race_no}.\n'
                    f'  The {len(missing_ids)} missing competitor(s) are:\n{table_str}\n'
                    f'  They will be awarded "DNC" for this race.\n'
                    f'  Check the "{Col.SAIL_NO}s" entered in this race sheet are correct and match those of registered competitors.\n'
                    f'  If that is all OK, it\'s a good idea to add any missing competitors to this race.',
                    workbook_name=self.workbook_name,
                    sheet_name=self.sheet_name),
                stacklevel=2,
            )
            # ==============================================================
            # Create race entry from competitor data for registered competitors missing from this race!
            # index = missing competitor IDs
            # Must be MultiIndex!!
            idx = self.competitors.df_validated.index.intersection(missing_ids)
            # logger.debug(f'idx \t= \n{idx}')
            ids = self.competitors.df_validated.loc[
                idx, Col.SAIL_NO.value].apply(sail_no_to_ID)  # Series()
            sail_nos = self.competitors.df_validated.loc[
                idx, Col.SAIL_NO.value].to_numpy()  # string list
            # build rows for df_races
            multi_idx = pd.MultiIndex.from_product(
                [[self.race_no], ids],  # Col.RACE_NO + competitor IDs
                names=[Col.RACE_NO, Col.ID])
            # --------------------------------------------------------------
            race_meta = df_races_meta.loc[self.race_no]
            # logger.debug(f'idx \t= \n{idx}')
            # logger.debug(f'multi_idx \t= \n{multi_idx}')
            # BEWARE!: WRONG TYPES HERE WILL CRASH THE CODE!
            df_new_competitors_in_race = pd.DataFrame(
                {
                    Col.SHEET: race_meta[Col.SHEET],
                    Col.RACE_NAME: race_meta[Col.RACE_NAME],
                    Col.START_DATE: race_meta[Col.START_DATE],
                    Col.TIME_START_HMS: race_meta[Col.TIME_START_HMS],
                    Col.SAIL_NO: sail_nos,
                    Col.CLASS: UNKNOWN_CLASS,
                    Col.YARDSTICK: YARDSTICK_REFERENCE,
                    # For NaT to be the right type do this trick:
                    Col.TIME_ELAPSED_HMS: pd.Series([pd.NaT] * len(sail_nos),
                              dtype="timedelta64[ns]"),  # trick to get NaTs.
                    Col.TIME_ELAPSED_RAW: np.nan,
                    Col.SCORING_CODE: RRS_CODE_SPECS["DNC"].code,
                    # Col.VALID_PLACING_TIME: False,  # MUST BE SCALAR LIKE THIS TO BE CREATED CORRECTLY IN MULTI-INDEX.
                    Col.COMMENT: "Missing race entry for this registered competitor added!",
                },
                index=multi_idx) # yapf: disable
            df_validated = pd.concat(
                [df_validated, df_new_competitors_in_race])
            # with pd.option_context("display.max_rows", 10, "display.max_columns", None, "display.width", 0, "display.max_colwidth", None, "display.precision", 3, "display.expand_frame_repr", False): # yapf: disable
            #     logger.debug(f'df_new  \t= \n{df_new}')
            #     logger.debug(f'self.df \t= \n{self.df}')
            # logger.debug(f'self.df.types \t= \n{self.df.dtypes}') # or df.dtypes["A"]
            # ==============================================================
        # ++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++
        # Extra boats or not included boats are in this race.
        if new_unknown_ids:
            logger.debug(f'new_unknown_ids \t= \n{new_unknown_ids}')
            mask_unknown_ids = df_validated.index.get_level_values(Col.ID).isin(new_unknown_ids)
            df_extras = (df_validated.loc[mask_unknown_ids].assign(Issue="Unknown boat in this race sheet!"))

            # logger.debug(f'mask \t= \n{mask}')
            # df_extras = pd.DataFrame({
            #     Col.SAIL_NO: list(new_unknown_ids),
            #     Col.ISSUE: "Unknown boat in this race sheet!",
            # })
            ERROR_COLS = [Col.SAIL_NO, Col.ISSUE]
            table_str, _ = issue_table(pd.DataFrame(df_extras[ERROR_COLS].sort_values(by=Col.SAIL_NO))) # pyright: ignore
            logger.warning(
                "Race %s: %d unrecognised competitors present", self.race_no, len(new_unknown_ids))
            warnings.warn(
                SheetWarning(
                    f'Note: Extra unrecognised competitors participated in Race {self.race_no}.\n'
                    f'  The {len(new_unknown_ids)} extra competitor(s) are:\n{table_str}\n'
                    f'  Since they are unregisterd for this series they will be ignored for this race!'
                    ,
                    workbook_name=self.workbook_name, sheet_name=self.sheet_name),
                stacklevel=2,
            )

            # Score as Not Counted.
            df_validated.loc[mask_unknown_ids, Col.SCORING_CODE] = Code.DID_NOT_REGISTER.value  # Not Registered so not counted
            df_validated.loc[mask_unknown_ids, Col.VALID_PLACING_TIME] = False
            # --------------------------------------------------------------
            # Create matching entry in self.competitors.df
            sail_nos = df_validated.loc[mask_unknown_ids, Col.SAIL_NO]
            # Extract the IDs explicitly
            ids = sail_nos.index.get_level_values(Col.ID)
            df_new_competitors = pd.DataFrame(
                {
                    Col.CLASS: UNKNOWN_CLASS,
                    Col.SAIL_NO: sail_nos.values.astype(str),
                    Col.BOAT_NAME: "[Unknown CHECK YOUR DATA!]",
                    Col.HELM: "[Unknown CHECK YOUR DATA!]",
                    Col.CREW: "[Unknown CHECK YOUR DATA!]",
                    Col.CLUB: "[Unknown CHECK YOUR DATA!]",
                    Col.HANDICAP_PRE_SERIES: pd.Series([np.nan]*len(sail_nos), dtype=float),
                    Col.HANDICAP_CONFIDENCE_PRE_SERIES: "Zero",
                    Col.REGISTERED: False,
                    Col.COMMENT: f"Missing entry added from sheet {self.sheet_name}!",
                },
                index=ids,  # <--- THIS sets the correct ID for each new row
            )
            self.competitors.df_validated = pd.concat([self.competitors.df_validated, df_new_competitors])

            # with pd.option_context("display.max_rows", 10, "display.max_columns", None, "display.width", 0, "display.max_colwidth", None, "display.precision", 3, "display.expand_frame_repr", False): # yapf: disable
            #     logger.debug(f'self.df \t= \n{self.df}')
            #     logger.debug(f'self.competitors.df \t= \n{self.competitors.df}')
            # logger.debug(f'self.competitors.df.types \t= \n{self.competitors.df.dtypes}') # or df.dtypes["A"]
        # ==============================================================
        # with pd.option_context("display.max_rows", 10, "display.max_columns", None, "display.width", 0, "display.max_colwidth", None, "display.precision", 3, "display.expand_frame_repr", False): # yapf: disable
        #     logger.debug(f'self.competitors.df \t= \n{self.competitors.df}')
        #     logger.debug(f'self.df \t= \n{self.df}')
        #     logger.debug(f'missing_ids \t= \n{missing_ids}')
        # with pd.option_context("display.max_rows", 10, "display.max_columns", None, "display.width", 0, "display.max_colwidth", None, "display.precision", 3, "display.expand_frame_repr", False): # yapf: disable
        #     logger.debug(f'self.df \t= \n{self.df}')
        # logger.debug(f'self.df.types \t= \n{self.df.dtypes}') # or df.dtypes["A"]
        assert isinstance(df_validated.index, pd.MultiIndex)
        return df_validated

    def process(self) -> pd.DataFrame:
        """Calc Col.TIME_YARDSTICK
        If no yardsticks where provided all yardsticks = YARDSTICK_REFERENCE so
        Col.RACE_YARDSTICK_CORRECTED_ELAPSED = Col.TIME_ELAPSED
        Final processing specific to race sheet ready for calculating, placings and performance etc.
            """
        df = self.df_validated.copy()
        # Note: With .map() unmatched get pd.NA:
        df[Col.REGISTERED] = (df.index.get_level_values(Col.ID).map(self.competitors.df_validated[Col.REGISTERED]))
        # Map class and yardsticks:
        df[Col.CLASS] = (df.index.get_level_values(Col.ID).map(self.competitors.df_validated[Col.CLASS]))
        df[Col.YARDSTICK] = (df.index.get_level_values(Col.ID).map(self.competitors.df_validated[Col.YARDSTICK]))
        df[Col.TIME_YARDSTICK_SCRATCH] = df[Col.TIME_ELAPSED_RAW] * YARDSTICK_REFERENCE / df[Col.YARDSTICK]

        # --------------------------------------------------------------
        # Time used for initial scratch placing before any points correction, e.g. redress.
        # This = np.nan in rare case of not valid, e.g. with DSQ:
        df[Col.TIME_PLACING_SCRATCH] = np.nan  # 0.0
        mask_elapsed_valid = (
            df[Col.TIME_YARDSTICK_SCRATCH].notna() &
            (df[Col.SCORING_CODE].isin(
                scoring_codes_selection(is_points_adjustment=True))
             | df[Col.SCORING_CODE].isna()))
        df.loc[mask_elapsed_valid, Col.TIME_PLACING_SCRATCH] = (
            df.loc[mask_elapsed_valid, Col.TIME_YARDSTICK_SCRATCH])

        return df
