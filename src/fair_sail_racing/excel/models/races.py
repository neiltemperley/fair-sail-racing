from __future__ import annotations

import logging
import sys
import warnings
from dataclasses import dataclass

import numpy as np
import pandas as pd

from ...columns.canonical import Code, Col
from ...columns.semantic import canonical
from ...placing.code_specs import (ALL_INPUT_CODE_SPECS, RRS_CODE_SPECS,
                                   scoring_codes, scoring_codes_selection)
from ...utils import (SheetError, SheetWarning, create_unique_id_index,
                      issue_table, order_columns, race_cols_order,
                      sail_no_to_ID)
from ..specs.base import ScoringPenaltyRequirement, ValidTimeRequirement
from ..specs.race import RACE
from ..validation.engine import (mask_numeric_pre_normalisation,
                                 mask_timedeltas_pre_normalisation)
from ..validation.rules import Severity, ValidationRule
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
    # Need competitors to validate race participants!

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
    race_no: int  # 1...N races in order
    competitors: CompetitorsSheet

    def __post_init__(self):
        self.validate_pre_normalisation()
        # Do basic normalisation and validation
        super().__post_init__()
        self.validate_extra()
        # self.process()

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

    def validate_pre_normalisation(self):
        """Validate the sheet BEFORE normalisation.
        For exmaple: Check for scoring_codes in wrong columns or weird strings.
        """
        all_codes = scoring_codes(is_RRS_only=False)
        df_masks_timedelta = mask_timedeltas_pre_normalisation(
            self.df, [Col.START_TIME, Col.FINISH_TIME, Col.ELAPSED_TIME],
            all_codes)
        df_masks_numeric = mask_numeric_pre_normalisation(
            self.df, [Col.SCORING_PENALTY_OR_REDRESS], all_codes)
        # --------------------------------------------------------------
        rules = [
            ValidationRule(
                id=f"{Col.SCORING_CODE}_WRONG_COLUMN",
                mask=lambda df:
                ((df_masks_timedelta[Col.START_TIME] == "SCORING_CODE") |
                 (df_masks_timedelta[Col.FINISH_TIME] == "SCORING_CODE") |
                 (df_masks_timedelta[Col.ELAPSED_TIME] == "SCORING_CODE") |  #
                 (df_masks_numeric[Col.SCORING_PENALTY_OR_REDRESS] ==
                  "SCORING_CODE")),
                issue=f'"{Col.SCORING_CODE}" found in wrong column!',
                report_cols=[
                    Col.SAIL_NO, Col.START_TIME, Col.FINISH_TIME,
                    Col.ELAPSED_TIME, Col.SCORING_CODE,
                    Col.SCORING_PENALTY_OR_REDRESS
                ],
                severity=Severity.WARNING,
            ),
            ValidationRule(
                id=f"INVALID_STRING",
                mask=lambda df:
                ((df_masks_timedelta[Col.START_TIME] == "INVALID_STRING") |
                 (df_masks_timedelta[Col.FINISH_TIME] == "INVALID_STRING") |  #
                 (df_masks_timedelta[Col.ELAPSED_TIME] == "INVALID_STRING") |
                 (df_masks_numeric[Col.SCORING_PENALTY_OR_REDRESS] ==
                  "INVALID_STRING")),
                issue=
                f'Unrecognised value in "{Col.START_TIME}" or "{Col.FINISH_TIME}"\nor "{Col.ELAPSED_TIME}" or "{Col.SCORING_PENALTY_OR_REDRESS}"!',
                report_cols=[
                    Col.SAIL_NO,
                    Col.START_TIME,
                    Col.FINISH_TIME,
                    Col.ELAPSED_TIME,
                    Col.SCORING_PENALTY_OR_REDRESS,
                ],
                severity=Severity.WARNING,
            ),
        ]
        self.validate_with_rules(rules)
        return

    def validate_extra(self):
        rules = [
            ValidationRule(
                id=Col.SAIL_NO + "_Duplicate",
                mask=lambda df: (df[Col.SAIL_NO].duplicated(keep=False)),
                issue=f'Duplicate "{Col.SAIL_NO}".',
                report_cols=[Col.SAIL_NO],
                severity=Severity.ERROR,
            ),
            ValidationRule(
                id="Missing",
                mask=lambda df: (pd.Series(df[Col.SAIL_NO].isna())),
                issue=f'Missing "{Col.SAIL_NO}".',
                report_cols=[Col.SAIL_NO],
                severity=Severity.ERROR,
            ),
        ]
        self.validate_with_rules(rules)
        # --------------------------------------------------------------
        self.validate_scoring_codes_penalties_times()
        self.validate_race()
        self.validate_race_competitors()
        return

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
        return ((df[Col.START_TIME].notna() & df[Col.FINISH_TIME].notna())
                | df[Col.ELAPSED_TIME].notna())

    def validate_scoring_codes_penalties_times(self):
        """Ensure the SCORING_CODE and SCORING_PENALTY_OR_REDRESS and
        Col.FINISH_TIME OR `Col.ELAPSED_TIME` are a valid match.
        Assumes data is normalised, e.g. blank times are pd.NaT, blanks are pd.NA
        Assumes codes are valid.
        """
        # ==============================================================
        # Fill times and ensure correct types:
        # Force fill whole column:
        self.df[Col.RACE_NAME] = self.df[Col.RACE_NAME].bfill().ffill()
        self.df[Col.START_DATE] = self.df[Col.START_DATE].bfill().ffill()
        first = self.df[Col.START_TIME].iloc[0]
        if pd.notna(first):  # ensure type doesn't change to datetime on fill.
            self.df[Col.START_TIME] = first
        self.df[Col.START_TIME] = pd.to_timedelta(
            self.df[Col.START_TIME], errors="coerce")  # pyright: ignore
        self.df[Col.FINISH_TIME] = pd.to_timedelta(
            self.df[Col.FINISH_TIME], errors="coerce")  # pyright: ignore
        self.df[Col.ELAPSED_TIME] = pd.to_timedelta(
            self.df[Col.ELAPSED_TIME], errors="coerce")  # pyright: ignore
        # ==============================================================
        # codes = self.df[Col.SCORING_CODE]
        # penalties = self.df[Col.SCORING_PENALTY_OR_REDRESS]
        # invalids: dict[str, dict] = {}

        # ==============================================================
        rules = [
            ValidationRule(
                id=f"UNRECOGNISED",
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
                severity=Severity.ERROR,
            ),
        ]

        # Note: We expect Col.START_TIME has been filled!
        mask_valid_time = ((self.df[Col.FINISH_TIME].notna()
                            & self.df[Col.START_TIME].notna())
                           | self.df[Col.ELAPSED_TIME].notna())
        # ==============================================================
        # Check when matching values should be empty:
        # mask_empty = (self.df[Col.SCORING_CODE].isna()
        #               & self.df[Col.SCORING_PENALTY_OR_REDRESS].notna())
        # if mask_empty.any():
        #     key = "BLANK_EXPECTED"
        #     invalids[key] = {
        #         "issue":
        #         f'If "{Col.SCORING_CODE}" is blank, "{Col.SCORING_PENALTY_OR_REDRESS}" should be blank too!',
        #         "mask":
        #         mask_empty,
        #         "report_cols": ([
        #             Col.SAIL_NO, Col.SCORING_CODE,
        #             Col.SCORING_PENALTY_OR_REDRESS
        #         ])
        #     }
        # ==============================================================
        # For each SCORING_CODE check if other data matches a valid entry:
        rules.extend([
            self.make_penalty_rule(code, spec.scoring_penalty_req)
            for code, spec in ALL_INPUT_CODE_SPECS.items()
        ])

        # for code, spec in ALL_INPUT_CODE_SPECS.items():
        #     mask_code = self.df[Col.SCORING_CODE] == code

        #     if spec.scoring_penalty_req == ScoringPenaltyRequirement.NEGATIVE_REQUIRED:
        #         penalties_num = pd.Series(
        #             pd.to_numeric(penalties, errors="coerce"))
        #         key = f"{code}_NEGATIVE_REQUIRED"
        #         invalids[key] = {
        #             "issue":
        #             f'"{code}" requires a negative "{Col.SCORING_PENALTY_OR_REDRESS}" value!',
        #             "mask":
        #             mask_code & (penalties_num.isna() | (penalties_num >= 0)),
        #             "report_cols": ([
        #                 Col.SAIL_NO, Col.SCORING_CODE,
        #                 Col.SCORING_PENALTY_OR_REDRESS
        #             ])
        #         }

        #     elif spec.scoring_penalty_req == ScoringPenaltyRequirement.POSITIVE_REQUIRED:
        #         penalties_num = pd.Series(
        #             pd.to_numeric(penalties, errors="coerce"))
        #         key = f"{code}_POSITIVE_REQUIRED"
        #         invalids[key] = {
        #             "issue":
        #             f'"{code}" requires a positive "{Col.SCORING_PENALTY_OR_REDRESS}" value!',
        #             "mask":
        #             mask_code & (penalties_num.isna() |
        #                          (penalties_num <= 0)),  # error condition.
        #             "report_cols": ([
        #                 Col.SAIL_NO, Col.SCORING_CODE,
        #                 Col.SCORING_PENALTY_OR_REDRESS
        #             ])
        #         }

        #     elif spec.scoring_penalty_req == ScoringPenaltyRequirement.NONE_ALLOWED:
        #         key = f"{code}_NONE_ALLOWED"
        #         invalids[key] = {
        #             "issue":
        #             f'"{Col.SCORING_PENALTY_OR_REDRESS}" should be empty for "{code}"!',
        #             "mask":
        #             mask_code & penalties.notna(),
        #             "report_cols": ([
        #                 Col.SAIL_NO, Col.SCORING_CODE,
        #                 Col.SCORING_PENALTY_OR_REDRESS
        #             ])
        #         }
        # ==============================================================
        for code, spec in ALL_INPUT_CODE_SPECS.items():
            if spec.times_req == ValidTimeRequirement.FORBIDDEN:
                rules.append(
                    ValidationRule(
                        id=f"{code}_FORBIDDEN_TIME",
                        mask=lambda df, code=code: (
                            (df[Col.SCORING_CODE] == code)
                            & (df[Col.FINISH_TIME].notna()
                               | df[Col.ELAPSED_TIME].notna())),
                        issue=
                        f'"{code}" requires blank "{Col.FINISH_TIME}" and "{Col.ELAPSED_TIME}"!',
                        report_cols=[
                            Col.SAIL_NO, Col.FINISH_TIME, Col.ELAPSED_TIME,
                            Col.SCORING_CODE
                        ]))
            elif spec.times_req == ValidTimeRequirement.REQUIRED:
                rules.append(
                    ValidationRule(
                        id=f"{code}_REQUIRED_TIME",
                        mask=lambda df, code=code: (
                            (df[Col.SCORING_CODE] == code)
                            & ~self.valid_time(df)),
                        issue=
                        f'"{code}" requires a "{Col.START_TIME}" and "{Col.FINISH_TIME}"\nOR an "{Col.ELAPSED_TIME}"!',
                        report_cols=[
                            Col.SAIL_NO, Col.START_TIME, Col.FINISH_TIME,
                            Col.ELAPSED_TIME, Col.SCORING_CODE
                        ]))

            # if spec.times_req == ValidTimeRequirement.FORBIDDEN:
            #     key = f"{code}_FORBIDDEN"
            #     invalids[key] = {
            #         "issue":
            #         f'"{code}" requires blank "{Col.FINISH_TIME}" and "{Col.ELAPSED_TIME}" values!',
            #         "mask":
            #         mask_code &
            #         (self.df[Col.FINISH_TIME].notna()
            #          | self.df[Col.ELAPSED_TIME].notna()),  # error condition.
            #         "report_cols": ([
            #             Col.SAIL_NO, Col.FINISH_TIME, Col.ELAPSED_TIME,
            #             Col.SCORING_CODE
            #         ])
            #     }
            # if spec.times_req == ValidTimeRequirement.REQUIRED:
            #     key = f"{code}_REQUIRED"
            #     invalids[key] = {
            #         "issue":
            #         f'"{code}" requires a proper "{Col.START_TIME}" and "{Col.FINISH_TIME}";\nOR "{Col.ELAPSED_TIME}" values!',
            #         "mask":
            #         mask_code & ~mask_valid_time,  # error condition.
            #         "report_cols": ([
            #             Col.SAIL_NO, Col.START_TIME, Col.FINISH_TIME,
            #             Col.ELAPSED_TIME, Col.SCORING_CODE
            #         ])
            #     }
        # Check Blank field for Col.SCORING_CODE has valid time data:
        rules.append(
            ValidationRule(
                id="NA",
                mask=lambda df: (df[Col.SCORING_CODE].isna()
                                 & ~self.valid_time(df)),
                issue=f'This entry requires a proper:\n'
                f'"{Col.START_TIME}" and "{Col.FINISH_TIME}"; OR "{Col.ELAPSED_TIME}";\nOR a "DNC", "DNF" or similar "{Col.SCORING_CODE}"!',
                report_cols=[
                    Col.SAIL_NO, Col.START_TIME, Col.FINISH_TIME,
                    Col.ELAPSED_TIME, Col.SCORING_CODE,
                    Col.SCORING_PENALTY_OR_REDRESS
                ]))
        # mask_code = self.df[Col.SCORING_CODE].isna()
        # key = f"NA"
        # invalids[key] = {
        #     "issue":
        #     f'This entry requires a proper:\n'
        #     f'"{Col.START_TIME}" and "{Col.FINISH_TIME}"; OR "{Col.ELAPSED_TIME}";\nOR a "DNC", "DNF" or similar "{Col.SCORING_CODE}"!',
        #     "mask":
        #     mask_code & ~mask_valid_time,  # error condition.
        #     "report_cols": ([
        #         Col.SAIL_NO, Col.START_TIME, Col.FINISH_TIME, Col.ELAPSED_TIME,
        #         Col.SCORING_CODE, Col.SCORING_PENALTY_OR_REDRESS
        #     ])
        # }
        # ==============================================================
        self.validate_with_rules(rules)
        return

    def validate_scoring_codes_penalties_times_OLD(self):
        """Ensure the SCORING_CODE and SCORING_PENALTY_OR_REDRESS and
        Col.FINISH_TIME OR `Col.ELAPSED_TIME` are a valid match.
        Assumes codes are valid.
        Assumes START_TIME is filled into all rows.
        """
        # Fill times and ensure correct types:
        # Force fill whole column:
        self.df[Col.RACE_NAME] = self.df[Col.RACE_NAME].iloc[0]
        self.df[Col.START_DATE] = self.df[Col.START_DATE].iloc[
            0]  # force fill whole column.
        # FIXME: Still have problems if Col.START_TIME = None, NA... Its type is wrong. 2026-02-26 17:39
        first = self.df[Col.START_TIME].iloc[0]
        if pd.notna(first):  # ensure type doesn't change to datetime on fill.
            self.df[Col.START_TIME] = first
        self.df[Col.START_TIME] = pd.to_timedelta(
            self.df[Col.START_TIME], errors="coerce")  # pyright: ignore
        self.df[Col.FINISH_TIME] = pd.to_timedelta(
            self.df[Col.FINISH_TIME], errors="coerce")  # pyright: ignore
        self.df[Col.ELAPSED_TIME] = pd.to_timedelta(
            self.df[Col.ELAPSED_TIME], errors="coerce")  # pyright: ignore
        # ==============================================================
        # codes = self.df[Col.SCORING_CODE]
        penalties = self.df[Col.SCORING_PENALTY_OR_REDRESS]
        invalids: dict[str, dict] = {}

        # ==============================================================
        code = self.df[Col.SCORING_CODE]
        mask_invalid_code = (code.notna()
                             & ~code.isin(scoring_codes(is_RRS_only=False)))
        if mask_invalid_code.any():
            key = f"UNRECOGNISED"
            invalids[key] = {
                "issue": f'Unrecoginsed "{Col.SCORING_CODE}"!',
                "mask": mask_invalid_code,
                "report_cols": ([Col.SAIL_NO, Col.SCORING_CODE])
            }

        # Note: We expect Col.START_TIME has been filled!
        mask_valid_time = ((self.df[Col.FINISH_TIME].notna()
                            & self.df[Col.START_TIME].notna())
                           | self.df[Col.ELAPSED_TIME].notna())
        # ==============================================================
        # Check when matching values should be empty:
        mask_empty = (self.df[Col.SCORING_CODE].isna()
                      & self.df[Col.SCORING_PENALTY_OR_REDRESS].notna())
        if mask_empty.any():
            key = "BLANK_EXPECTED"
            invalids[key] = {
                "issue":
                f'If "{Col.SCORING_CODE}" is blank, "{Col.SCORING_PENALTY_OR_REDRESS}" should be blank too!',
                "mask":
                mask_empty,
                "report_cols": ([
                    Col.SAIL_NO, Col.SCORING_CODE,
                    Col.SCORING_PENALTY_OR_REDRESS
                ])
            }
        # ==============================================================
        # For each SCORING_CODE check if other data matches a valid entry:
        for code, spec in ALL_INPUT_CODE_SPECS.items():
            mask_code = self.df[Col.SCORING_CODE] == code

            if spec.scoring_penalty_req == ScoringPenaltyRequirement.NEGATIVE_REQUIRED:
                penalties_num = pd.Series(
                    pd.to_numeric(penalties, errors="coerce"))
                key = f"{code}_NEGATIVE_REQUIRED"
                invalids[key] = {
                    "issue":
                    f'"{code}" requires a negative "{Col.SCORING_PENALTY_OR_REDRESS}" value!',
                    "mask":
                    mask_code & (penalties_num.isna() | (penalties_num >= 0)),
                    "report_cols": ([
                        Col.SAIL_NO, Col.SCORING_CODE,
                        Col.SCORING_PENALTY_OR_REDRESS
                    ])
                }

            elif spec.scoring_penalty_req == ScoringPenaltyRequirement.POSITIVE_REQUIRED:
                penalties_num = pd.Series(
                    pd.to_numeric(penalties, errors="coerce"))
                key = f"{code}_POSITIVE_REQUIRED"
                invalids[key] = {
                    "issue":
                    f'"{code}" requires a positive "{Col.SCORING_PENALTY_OR_REDRESS}" value!',
                    "mask":
                    mask_code & (penalties_num.isna() |
                                 (penalties_num <= 0)),  # error condition.
                    "report_cols": ([
                        Col.SAIL_NO, Col.SCORING_CODE,
                        Col.SCORING_PENALTY_OR_REDRESS
                    ])
                }

            elif spec.scoring_penalty_req == ScoringPenaltyRequirement.NONE_ALLOWED:
                key = f"{code}_NONE_ALLOWED"
                invalids[key] = {
                    "issue":
                    f'"{Col.SCORING_PENALTY_OR_REDRESS}" should be empty for "{code}"!',
                    "mask":
                    mask_code & penalties.notna(),
                    "report_cols": ([
                        Col.SAIL_NO, Col.SCORING_CODE,
                        Col.SCORING_PENALTY_OR_REDRESS
                    ])
                }
            # ==============================================================
            if spec.times_req == ValidTimeRequirement.FORBIDDEN:
                key = f"{code}_FORBIDDEN"
                invalids[key] = {
                    "issue":
                    f'"{code}" requires blank "{Col.FINISH_TIME}" and "{Col.ELAPSED_TIME}" values!',
                    "mask":
                    mask_code &
                    (self.df[Col.FINISH_TIME].notna()
                     | self.df[Col.ELAPSED_TIME].notna()),  # error condition.
                    "report_cols": ([
                        Col.SAIL_NO, Col.FINISH_TIME, Col.ELAPSED_TIME,
                        Col.SCORING_CODE
                    ])
                }
            if spec.times_req == ValidTimeRequirement.REQUIRED:
                key = f"{code}_REQUIRED"
                invalids[key] = {
                    "issue":
                    f'"{code}" requires a proper "{Col.START_TIME}" and "{Col.FINISH_TIME}";\nOR "{Col.ELAPSED_TIME}" values!',
                    "mask":
                    mask_code & ~mask_valid_time,  # error condition.
                    "report_cols": ([
                        Col.SAIL_NO, Col.START_TIME, Col.FINISH_TIME,
                        Col.ELAPSED_TIME, Col.SCORING_CODE
                    ])
                }
        # Check Blank field for Col.SCORING_CODE has valid time data:
        mask_code = self.df[Col.SCORING_CODE].isna()
        key = f"NA"
        invalids[key] = {
            "issue":
            f'This entry requires a proper:\n'
            f'"{Col.START_TIME}" and "{Col.FINISH_TIME}"; OR "{Col.ELAPSED_TIME}";\nOR a "DNC", "DNF" or similar "{Col.SCORING_CODE}"!',
            "mask":
            mask_code & ~mask_valid_time,  # error condition.
            "report_cols": ([
                Col.SAIL_NO, Col.START_TIME, Col.FINISH_TIME, Col.ELAPSED_TIME,
                Col.SCORING_CODE, Col.SCORING_PENALTY_OR_REDRESS
            ])
        }
        # ==============================================================
        # Build an error dataframe for each category of error found:
        error_dfs = []

        for rule_key, rule in invalids.items():
            mask = rule["mask"]  # apply mask
            if not mask.any():
                continue  # skip rules with no violations
            df_invalids = self.df.loc[mask, rule["report_cols"]].copy()
            df_invalids["error_id"] = rule_key
            df_invalids[Col.ISSUE] = rule["issue"]
            error_dfs.append(df_invalids)

        if error_dfs:
            df_errors = pd.concat(error_dfs, ignore_index=True)
            ordered_cols = [
                col for col in self.df.columns if col in df_errors.columns
            ]
            if Col.ISSUE in df_errors.columns:
                ordered_cols.append(Col.ISSUE)
            df_errors = pd.DataFrame(df_errors[ordered_cols])
            logger.debug("Probable incorrect entries:\n")
            table_str, _ = issue_table(df_errors)
            raise SheetError(
                "Probable incorrect or conflicting race entry data:\n"
                "  Please fix and try again.\n" + table_str,
                workbook_name=self.workbook_name,
                sheet_name=self.sheet_name)
        else:
            df_errors = pd.DataFrame()  # no errors
        return

    def validate_race(self):
        """Try to do minimal validate and fast fail on error.
        Fixes types.
        Ensures we have a valid Elapsed Time if possible.
        Converts frame to multi-index for processing and combining with Competitors.
        This assumes all data is valid or None.
        Assume types etc are OK.
        """
        self.df = self.df.dropna(subset=[canonical(
            Col.SAIL_NO)]).copy()  # drop rows without sail numbers
        #logger.debug(f'df_race_raw \t= \n{df_race_raw}')

        # --------------------------------------------------------------
        # Initialise
        self.df[Col.VALID] = False
        self.df[Col.ELAPSED] = np.nan  # 0.0
        # logger.debug(f'self.df.types \t= \n{self.df.dtypes}')
        # with pd.option_context("display.max_rows", 10, "display.max_columns", None, "display.width", 0, "display.max_colwidth", None, "display.precision", 3, "display.expand_frame_repr", False): # yapf: disable
        #     logger.debug(f'self.df \t= \n{self.df}')
        # --------------------------------------------------------------
        # If FINISH_TIME and ELAPSED_TIME, data ELAPSED_TIME takes precedence:
        mask_finish = (self.df[Col.FINISH_TIME].notna()
                       & self.df[Col.START_TIME].notna()
                       & self.df[Col.ELAPSED_TIME].isna())
        # logger.debug(f'mask_finish \t= \n{mask_finish}')
        # with pd.option_context("display.max_rows", 10, "display.max_columns", None, "display.width", 0, "display.max_colwidth", None, "display.precision", 3, "display.expand_frame_repr", False): # yapf: disable
        #     logger.debug(f'self.df \t= \n{self.df}')
        # logger.debug(f'self.df.loc[mask_finish, Col.FINISH_TIME] \t= {self.df.loc[mask_finish, Col.FINISH_TIME]}')
        # logger.debug(f'self.df.loc[mask_finish, Col.START_TIME]) \t= {self.df.loc[mask_finish, Col.START_TIME]}')
        # logger.debug(f'{self.df[[Col.FINISH_TIME, Col.START_TIME, Col.ELAPSED_TIME]].dtypes}')

        self.df.loc[mask_finish, Col.ELAPSED_TIME] = (
            self.df.loc[mask_finish, Col.FINISH_TIME] -
            self.df.loc[mask_finish, Col.START_TIME])
        # self.df.loc[mask_finish, [Col.VALID, Col.STATUS]] = [True, "OK"]
        # --------------------------------------------------------------
        mask_elapsed_valid = self.df[
            Col.ELAPSED_TIME].notna() & ~self.df[Col.SCORING_CODE].isin(
                scoring_codes_selection(is_placing_penalty=False))
        self.df.loc[mask_elapsed_valid, Col.VALID] = True
        # logger.debug(f'mask_elapsed \t= \n{mask_elapsed}')
        # with pd.option_context("display.max_rows", None, "display.max_columns", None, "display.width", 0, "display.max_colwidth", None, "display.precision", 3, "display.expand_frame_repr", False): # yapf: disable
        #     logger.debug(f'self.df \t= \n{self.df}')
        # --------------------------------------------------------------
        mask_elapsed_and_start = (self.df[Col.ELAPSED_TIME].notna()
                                  & self.df[Col.START_TIME].notna())
        self.df.loc[mask_elapsed_and_start, Col.FINISH_TIME] = (
            self.df.loc[mask_elapsed_and_start, Col.START_TIME] +
            self.df.loc[mask_elapsed_and_start, Col.ELAPSED_TIME])
        # --------------------------------------------------------------
        mask_elapsed_present = self.df[Col.ELAPSED_TIME].notna()
        self.df.loc[mask_elapsed_present, Col.ELAPSED] = (
            self.df.loc[mask_elapsed_present,
                        Col.ELAPSED_TIME].dt.total_seconds())
        # --------------------------------------------------------------
        # Don't place score not registered boats:
        mask_not_registered = (
            self.df[Col.SCORING_CODE] == Code.DID_NOT_REGISTER)
        self.df.loc[mask_not_registered, Col.VALID] = False

        # ==============================================================
        # Multi-Index DataFrame with Columns in order
        self.df = create_unique_id_index(self.df,
                                         workbook_name=self.workbook_name,
                                         sheet_name=self.sheet_name)
        # Make an outer index of the race name:
        self.df[Col.RACE_NO] = self.race_no
        self.df[Col.SHEET] = self.sheet_name  # keep a record of this in the frame. yapf: disable
        # Fix column order...
        NEW_COLS = [Col.RACE_NO, Col.SHEET]
        cols = (NEW_COLS + [c for c in self.df if c not in NEW_COLS])
        self.df = pd.DataFrame(self.df[cols])
        # Create multi-index:
        self.df = (
            self.df.reset_index()  # ID becomes a column again
            .set_index([Col.RACE_NO, Col.ID])  # multi-index
            .sort_index()  # sort does some kind of tidy.
        )
        self.df = order_columns(self.df, race_cols_order)  # tidy
        # --------------------------------------------------------------
        # with pd.option_context("display.max_rows", None, "display.max_columns", None, "display.width", 0,  "display.max_colwidth", None, "display.precision", 2, "display.expand_frame_repr", False): # yapf: disable
        #     logger.debug(f'self.df  \t= \n{self.df}')
        #     logger.debug(f'self.df.types \t= \n{self.df.dtypes}')
        assert isinstance(self.df.index, pd.MultiIndex)
        return self.df

    def validate_race_competitors(self):
        """Validates the race in terms of competitors.
        Did we have unregistered visitors?
        Note: self.df is multi-index[Col.RACE_NO, Col.ID] with one race number.
        :returns: 

        """
        # Easy access to useful once-per-race data:
        df_races_meta = (
            self.df.reset_index()[[
                Col.RACE_NO, Col.SHEET, Col.RACE_NAME, Col.START_DATE,
                Col.START_TIME
            ]].drop_duplicates(subset=[Col.RACE_NO])  # pyright: ignore
            .set_index(Col.RACE_NO))
        # ==============================================================
        expected_ids = set(
            self.competitors.df.index[self.competitors.df[Col.REGISTERED]])
        all_known_ids = set(self.competitors.df.index)
        # present_ids = set(self.df.index)  # assuming ID is the index
        present_ids = set(self.df.index.get_level_values(Col.ID))
        #
        missing_ids = expected_ids - present_ids  # should be counted but missing from race.
        new_unknown_ids = present_ids - all_known_ids  # seen for the first time in this race.  Perhaps an error!
        non_counted_ids = present_ids - expected_ids  # These shouldn't be counted.

        # for x in present_ids ^ expected_ids:   # symmetric difference
        #     print(repr(x), type(x))
        # logger.debug(f'present_ids \t= ')
        # for x in present_ids:   # symmetric difference
        #     print(repr(x), type(x))
        # logger.debug(f'expected_ids \t=')
        # for x in expected_ids:   # symmetric difference
        #     print(repr(x), type(x))
        # logger.debug(f'all_known_ids \t= \n{all_known_ids}')
        # logger.debug(f'present_ids \t= \n{present_ids}')
        # logger.debug(f'non_counted_ids \t= \n{non_counted_ids}')
        # logger.warning('FIXME: Remove PDB!')
        # import pdb; pdb.set_trace()  #### FIXME PDB #### yapf: disable

        # ==============================================================
        if non_counted_ids:
            idx = pd.IndexSlice
            race_no = self.df.index.get_level_values(Col.RACE_NO)[0]
            self.df.loc[
                idx[race_no, list(non_counted_ids)], Col.VALID] = False
            # race_no = self.df.index.get_level_values(Col.RACE_NO)[0]
            # self.df.loc[list(non_counted_ids),
            #             (race_no, Col.STATUS)] = CODE_SPECS["NOT_REGISTERED"]  # Not Counted

        # ++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++
        if missing_ids:
            df_missing = (self.competitors.df.loc[list(missing_ids), :].assign(Issue="Missing from this race sheet!"))
            ERROR_COLS = [Col.SAIL_NO, Col.BOAT_NAME, Col.ISSUE]
            table_str, _ = issue_table(pd.DataFrame(df_missing[ERROR_COLS].sort_values(by=Col.SAIL_NO)))
            logger.warning(
                "Race %s: %d registered competitors missing:",
                self.race_no, len(df_missing))
            warnings.warn(
                SheetWarning(
                    f'Note: Entries for registered competitors are missing from Race {self.race_no}.\n'
                    f'  The {len(missing_ids)} missing competitor(s) are:\n{table_str}\n'
                    f'  They will be awarded "DNC" for this race.\n'
                    f'  Check the "{Col.SAIL_NO}s" entered in this race sheet are correct and match those of registered competitors.\n'
                    f'  If that is all OK, it\'s a good idea to add any missing competitors to this race.',
                    workbook_name=self.workbook_name, sheet_name=self.sheet_name),
                stacklevel=2,
            )
            # ==============================================================
            # Create race entry from competitor data for registered competitors missing from this race!
            # index = missing competitor IDs
            # Must be MultiIndex!!
            idx = self.competitors.df.index.intersection(missing_ids)
            # logger.debug(f'idx \t= \n{idx}')
            ids = self.competitors.df.loc[idx, Col.SAIL_NO.value].apply(sail_no_to_ID) # Series()
            sail_nos = self.competitors.df.loc[idx, Col.SAIL_NO.value].to_numpy()      # string list
            # build rows for df_races
            multi_idx = pd.MultiIndex.from_product(
                [[self.race_no], ids],  # Col.RACE_NO + competitor IDs
                names=[Col.RACE_NO, Col.ID]
            )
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
                    Col.START_TIME: race_meta[Col.START_TIME],
                    Col.SAIL_NO: sail_nos,
                    # For NaT to be right type do this trick:
                    Col.ELAPSED_TIME: pd.Series([pd.NaT]*len(sail_nos), dtype="timedelta64[ns]"), # trick to get NaTs.
                    Col.ELAPSED: np.nan,
                    Col.SCORING_CODE: RRS_CODE_SPECS["DNC"].code,
                    Col.VALID: False, # MUST BE SCALAR LIKE THIS TO BE CREATED CORRECTLY IN MULTI-INDEX.
                    Col.COMMENT: "Missing race entry for this registered competitor added!",
                },
                index=multi_idx
            )
            self.df = pd.concat([self.df, df_new_competitors_in_race])
            # with pd.option_context("display.max_rows", 10, "display.max_columns", None, "display.width", 0, "display.max_colwidth", None, "display.precision", 3, "display.expand_frame_repr", False): # yapf: disable
            #     logger.debug(f'df_new  \t= \n{df_new}')
            #     logger.debug(f'self.df \t= \n{self.df}')
            # logger.debug(f'self.df.types \t= \n{self.df.dtypes}') # or df.dtypes["A"]
            # ==============================================================
        # ++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++
        # Extra boats or not included boats are in this race.
        if new_unknown_ids:
            logger.debug(f'new_unknown_ids \t= \n{new_unknown_ids}')
            mask_unknown_ids = self.df.index.get_level_values(Col.ID).isin(new_unknown_ids)
            df_extras = (self.df.loc[mask_unknown_ids].assign(Issue="Unknown boat in this race sheet!"))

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
            self.df.loc[mask_unknown_ids, Col.SCORING_CODE] = Code.DID_NOT_REGISTER  # Not Registered so not counted
            self.df.loc[mask_unknown_ids, Col.VALID] = False
            # --------------------------------------------------------------
            # Create matching entry in self.competitors.df
            sail_nos = self.df.loc[mask_unknown_ids, Col.SAIL_NO]
            # Extract the IDs explicitly
            ids = sail_nos.index.get_level_values(Col.ID)
            df_new_competitors = pd.DataFrame(
                {
                    Col.SAIL_NO: sail_nos.values.astype(str),
                    Col.BOAT_NAME: "[Unknown CHECK YOUR DATA!]",
                    Col.HELM: "[Unknown CHECK YOUR DATA!]",
                    Col.CREW: "[Unknown CHECK YOUR DATA!]",
                    Col.CLUB: "[Unknown CHECK YOUR DATA!]",
                    Col.PRE_SERIES_HANDICAP: pd.Series([np.nan]*len(sail_nos), dtype=float),
                    Col.PRE_SERIES_HANDICAP_CONFIDENCE: "Zero",
                    Col.REGISTERED: False,
                    Col.COMMENT: f"Missing entry added from sheet {self.sheet_name}!",
                },
                index=ids,  # <--- THIS sets the correct ID for each new row
            )
            self.competitors.df = pd.concat([self.competitors.df, df_new_competitors])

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
        assert isinstance(self.df.index, pd.MultiIndex)
        return
