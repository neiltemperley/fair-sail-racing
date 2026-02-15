from __future__ import annotations

import logging
import sys
import textwrap
import warnings
from dataclasses import dataclass

import numpy as np
import pandas as pd
from tabulate import tabulate

from ...code_specs import (ALL_INPUT_CODE_SPECS, RRS_CODE_SPECS,
                           USER_CODE_SPECS, scoring_codes,
                           scoring_codes_selection)
from ...columns.canonical import Col
from ...columns.semantic import canonical
from ...utils import (SheetError, SheetWarning, create_unique_id_index,
                      order_columns, race_cols_order, sail_no_to_ID)
from ..specs.base import ScoringPenaltyRequirement, ValidTimeRequirement
from ..specs.race import RACE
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


def issue_table(df_errors: pd.DataFrame) -> tuple[str, int]:
    """Create a nice ascii table to show errors from a DataFrame.
    :param df_errors: All errors in neat dataframe
    :returns: ascii table as string
    """
    # Get rid of NaNs NaTs for printing
    df_errors = df_errors.astype(object).fillna("")
    df_display = df_errors.copy()
    df_display.columns = [
        textwrap.fill(str(col), width=10) for col in df_display.columns
    ]
    table_str = tabulate(
        df_display,
        headers="keys",  # use column names
        tablefmt="grid",  # grid style with lines
        showindex=False)  # include row index
    table_str = "\n".join("  " + line for line in table_str.splitlines())
    return table_str, len(df_errors)


def issue_table_OLD(df: pd.DataFrame, mask, error_cols: list[Col],
                    issue: str) -> tuple[str, int]:
    """Create a nice ascii table to show errors from a DataFrame.
    :param df: dataframe
    :param mask: 
    :param error_cols: cols in df to include in error table
    :param issue: issue to report
    :returns: ascii table as string
    """
    df_bad = df.loc[mask, :].assign(Issue=issue)
    error_strcols = [col.value for col in error_cols] + ["Issue"]
    df_bad = df_bad[error_strcols]
    table_str = tabulate(
        df_bad,
        headers="keys",  # use column names
        tablefmt="grid",  # grid style with lines
        showindex=False)  # include row index
    table_str = "\n".join("  " + line for line in table_str.splitlines())
    return table_str, len(df_bad)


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
        super().__post_init__()  # do normalisation and validation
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

    def validate(self):
        super().validate()
        self.validate_scoring_codes_penalties_times()
        self.validate_race()
        # with pd.option_context("display.max_rows", 10, "display.max_columns", None, "display.width", 0, "display.max_colwidth", None, "display.precision", 3, "display.expand_frame_repr", False): # yapf: disable
        #     logger.debug(f'self.df \t= \n{self.df}')
        self.validate_race_competitors()
        # with pd.option_context("display.max_rows", 10, "display.max_columns", None, "display.width", 0, "display.max_colwidth", None, "display.precision", 3, "display.expand_frame_repr", False): # yapf: disable
        #     logger.debug(f'self.df \t= \n{self.df}')
        # logger.debug(f'self.df.types \t= \n{self.df.dtypes}') # or df.dtypes["A"]


    def validate_scoring_codes_penalties_times(self):
        """Ensure the SCORING_CODE and SCORING_PENALTY_OR_REDRESS and
        Col.FINISH_TIME OR `Col.ELAPSED_TIME` are a valid match.
        Assumes codes are valid.
        """
        # codes = self.df[Col.SCORING_CODE]
        penalties  = self.df[Col.SCORING_PENALTY_OR_REDRESS]
        # ++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++
        invalids: dict[str, dict] = {}

        # ==============================================================
        code = self.df[Col.SCORING_CODE]
        mask_invalid_code = (code.notna() & ~code.isin(scoring_codes(is_RRS_only=False)))
        if mask_invalid_code.any():
            key = f"UNRECOGNISED"
            invalids[key] = {
                "issue": f'Unrecoginsed "{Col.SCORING_CODE}"!',
                "mask": mask_invalid_code,
                "report_cols": ([Col.SAIL_NO, Col.SCORING_CODE])
            }
        # ==============================================================
        # For each SCORING_CODE check if other data matches a valid entry:
        for code, spec in ALL_INPUT_CODE_SPECS.items():
            mask_code = self.df[Col.SCORING_CODE] == code

            if spec.scoring_penalty_req == ScoringPenaltyRequirement.NEGATIVE_REQUIRED:
                key = f"{code}_NEGATIVE_REQUIRED"
                invalids[key] = {
                    "issue": f'"{code}" requires a negative "{Col.SCORING_PENALTY_OR_REDRESS}" value!',
                    "mask": mask_code & (penalties.isna() | (penalties >= 0)),
                    "report_cols": ([Col.SAIL_NO, Col.SCORING_CODE, Col.SCORING_PENALTY_OR_REDRESS])
                }

            elif spec.scoring_penalty_req == ScoringPenaltyRequirement.POSITIVE_REQUIRED:
                key = f"{code}_POSITIVE_REQUIRED"
                invalids[key] = {
                    "issue": f'"{code}" requires a positive "{Col.SCORING_PENALTY_OR_REDRESS}" value!',
                    "mask": mask_code & (penalties.isna() | (penalties <= 0)), # error condition.
                    "report_cols": ([Col.SAIL_NO, Col.SCORING_CODE, Col.SCORING_PENALTY_OR_REDRESS])
                }

            elif spec.scoring_penalty_req == ScoringPenaltyRequirement.NONE_ALLOWED:
                key = f"{code}_NONE_ALLOWED"
                invalids[key] = {
                    "issue": f'"{Col.SCORING_PENALTY_OR_REDRESS}" should be empty for "{code}"!',
                    "mask": mask_code & penalties.notna(),
                    "report_cols": ([Col.SAIL_NO, Col.SCORING_CODE, Col.SCORING_PENALTY_OR_REDRESS])
                }
            # ==============================================================
            if spec.times_req == ValidTimeRequirement.FORBIDDEN:
                key = f"{code}_FORBIDDEN"
                invalids[key] = {
                    "issue": f'"{code}" requires blank "{Col.FINISH_TIME}" and "{Col.ELAPSED_TIME}" values!',
                    "mask": mask_code & (self.df[Col.FINISH_TIME].notna() |
                                         self.df[Col.ELAPSED_TIME].notna()), # error condition.
                    "report_cols": ([Col.SAIL_NO, Col.FINISH_TIME, Col.ELAPSED_TIME, Col.SCORING_CODE])
                }
            if spec.times_req == ValidTimeRequirement.REQUIRED:
                key = f"{code}_REQUIRED"
                invalids[key] = {
                    "issue": f'"{code}" requires a proper "{Col.START_TIME}" and "{Col.FINISH_TIME}";\nOR "{Col.ELAPSED_TIME}" values!',
                    "mask": mask_code & ((self.df[Col.FINISH_TIME].isna() |
                                          self.df[Col.START_TIME].isna()) &
                                         self.df[Col.ELAPSED_TIME].isna()), # error condition.
                    "report_cols": ([Col.SAIL_NO, Col.START_TIME, Col.FINISH_TIME, Col.ELAPSED_TIME, Col.SCORING_CODE])
                }
        # Check Blank field for Col.SCORING_CODE has valid time data:
        mask_code = self.df[Col.SCORING_CODE].isna()
        key = f"NA"
        invalids[key] = {
            "issue": f'Requires a proper: "{Col.START_TIME}" and "{Col.FINISH_TIME}"; OR "{Col.ELAPSED_TIME}";\nOR a "DNC", "DNF" or similar "{Col.SCORING_CODE}"!',
            "mask": mask_code & ((self.df[Col.FINISH_TIME].isna() |
                                          self.df[Col.START_TIME].isna()) &
                                         self.df[Col.ELAPSED_TIME].isna()), # error condition.
            "report_cols": ([Col.SAIL_NO, Col.FINISH_TIME, Col.ELAPSED_TIME, Col.SCORING_CODE])
        }
        # ==============================================================
        # Build an error dataframe for each category of error found:
        error_dfs = []

        for rule_key, rule in invalids.items():
            mask = rule["mask"] # apply mask
            if not mask.any():
                continue  # skip rules with no violations
            df_invalids = self.df.loc[mask, rule["report_cols"]].copy()
            df_invalids["error_id"] = rule_key
            df_invalids["Issue"] = rule["issue"]
            error_dfs.append(df_invalids)

        if error_dfs:
            df_errors = pd.concat(error_dfs, ignore_index=True)
            ordered_cols = [
                col for col in self.df.columns
                if col in df_errors.columns
            ]
            if "Issue" in df_errors.columns:
                ordered_cols.append("Issue")
            df_errors = pd.DataFrame(df_errors[ordered_cols])
        else:
            df_errors = pd.DataFrame() # no errors
            # ==============================================================
        if len(df_errors):
            logger.debug("Probable incorrect entries:\n")
            table_str, _ = issue_table(df_errors)
            raise SheetError(
                "Probable incorrect or conflicting race entry data:\n"
                "  Please fix and try again.\n"+ table_str,
                workbook_name=self.workbook_name, sheet_name=self.sheet_name)
        return

    # def validate_scoring_code_and_penalty_OLD(self):
    #     """Ensure the SCORING_CODE and SCORING_PENALTY_OR_REDRESS are a valid match.
    #     Assumes codes are valid.
    #     """
    #     codes = self.df[Col.SCORING_CODE]
    #     penalties  = self.df[Col.SCORING_PENALTY_OR_REDRESS]
    #     # ==============================================================
    #     # Col.SCORING_PENALTY_REDRESS should be blank if code is not one of SCORING_PENALTY_CODES
    #     # At this point code should be valid.
    #     mask_invalid = codes.notna() & ~codes.isin(SCORING_PENALTY_CODES)
    #     if mask_invalid.any():
    #         logger.debug("Rows where penalty should be blank:")
    #         logger.debug(self.df.loc[mask_invalid,
    #                      [Col.SCORING_CODE, Col.SCORING_PENALTY_OR_REDRESS]])
    #         table_str, _ = issue_table_OLD(self.df, mask_invalid, [Col.SAIL_NO, Col.SCORING_CODE, Col.SCORING_PENALTY_OR_REDRESS],
    #                                 f"\"{Col.SCORING_PENALTY_OR_REDRESS}\" should be empty/blank for this be \"{Col.SCORING_CODE}\"!")
    #         raise SheetError(
    #             f"Possible incorrect \"{Col.SCORING_CODE}\" AND/OR incorrect \"{Col.SCORING_PENALTY_OR_REDRESS}\":\n" + table_str,
    #             workbook_name=self.workbook_name, sheet_name=self.sheet_name)
    #     # ==============================================================
    #     # RDG requires a negative scoring code.
    #     rule1_violation = (codes.isin(NEGATIVE_SCORING_PENALTY_CODES) & (penalties.isna() | (penalties >= 0)))
    #     if rule1_violation.any():
    #         logger.debug(f"Incorrect \"{Col.SCORING_CODE}\" AND/OR incorrect/missing \"{Col.SCORING_PENALTY_OR_REDRESS}\":")
    #         table_str, _ = issue_table_OLD(self.df, rule1_violation, [Col.SAIL_NO, Col.SCORING_CODE, Col.SCORING_PENALTY_OR_REDRESS],
    #                                 f"\"{Col.SCORING_CODE}\" requires a negative \"{Col.SCORING_PENALTY_OR_REDRESS}\" value!")
    #         raise SheetError(
    #             f"Incorrect \"{Col.SCORING_CODE}\" AND/OR incorrect/missing \"{Col.SCORING_PENALTY_OR_REDRESS}\":\n" + table_str,
    #             workbook_name=self.workbook_name, sheet_name=self.sheet_name)
    #     # ==============================================================
    #     rule2_violation = (codes.isin(POSITIVE_SCORING_PENALTY_CODES) & (penalties.isna() | (penalties <= 0)))
    #     if rule2_violation.any():
    #         table_str, _ = issue_table_OLD(self.df, rule2_violation, [Col.SAIL_NO, Col.SCORING_CODE, Col.SCORING_PENALTY_OR_REDRESS],
    #                                    f"\"{Col.SCORING_CODE}\" requires a positive \"{Col.SCORING_PENALTY_OR_REDRESS}\" value!")
    #         raise SheetError(
    #             f"Incorrect \"{Col.SCORING_CODE}\" AND/OR incorrect/missing \"{Col.SCORING_PENALTY_OR_REDRESS}\":\n" + table_str,
    #             workbook_name=self.workbook_name, sheet_name=self.sheet_name)
    #     return

    def validate_race(self):
        """Try to do minimal validate and fast fail on error.
        Fixes types.
        Ensures we have a valid Elapsed Time if possible.
        Converts frame to multi-index for processing and combining with Competitors.
        This assumes all data is valid or None.
        """
        self.df = self.df.dropna(subset=[canonical(Col.SAIL_NO)
                                         ]).copy()  # drop rows without sail numbers
        #logger.debug(f'df_race_raw \t= \n{df_race_raw}')

        # --------------------------------------------------------------
        # logger.debug(f'self.df.types \t= \n{self.df.dtypes}')
        # Fix types and initialise:
        self.df[Col.START_DATE] = self.df[Col.START_DATE].iloc[0]         # force fill whole column.
        first = self.df[Col.START_TIME].iloc[0]
        if pd.notna(first):     # ensure type doesn't change to datetime on fill.
            self.df[Col.START_TIME] = first
        self.df[Col.START_TIME] = pd.to_timedelta(self.df[Col.START_TIME], errors="coerce") # pyright: ignore
        self.df[Col.FINISH_TIME] = pd.to_timedelta(self.df[Col.FINISH_TIME], errors="coerce") # pyright: ignore
        self.df[Col.ELAPSED_TIME] = pd.to_timedelta(self.df[Col.ELAPSED_TIME], errors="coerce") # pyright: ignore
        self.df[Col.SCORING_CODE] = self.df[Col.SCORING_CODE].str.upper()
        self.df[Col.VALID] = False
        self.df[Col.STATUS] = "Unknown"
        self.df[Col.ELAPSED] = np.nan # 0.0
        # logger.debug(f'self.df.types \t= \n{self.df.dtypes}')
        # with pd.option_context("display.max_rows", 10, "display.max_columns", None, "display.width", 0, "display.max_colwidth", None, "display.precision", 3, "display.expand_frame_repr", False): # yapf: disable
        #     logger.debug(f'self.df \t= \n{self.df}')
        # --------------------------------------------------------------
        # If FINISH_TIME and ELAPSED_TIME, data ELAPSED_TIME takes precedence:
        mask_finish = (self.df[Col.FINISH_TIME].notna() &
                       self.df[Col.START_TIME].notna() &
                       self.df[Col.ELAPSED_TIME].isna())
        # logger.debug(f'mask_finish \t= \n{mask_finish}')
        # with pd.option_context("display.max_rows", 10, "display.max_columns", None, "display.width", 0, "display.max_colwidth", None, "display.precision", 3, "display.expand_frame_repr", False): # yapf: disable
        #     logger.debug(f'self.df \t= \n{self.df}')
        # logger.debug(f'self.df.loc[mask_finish, Col.FINISH_TIME] \t= {self.df.loc[mask_finish, Col.FINISH_TIME]}')
        # logger.debug(f'self.df.loc[mask_finish, Col.START_TIME]) \t= {self.df.loc[mask_finish, Col.START_TIME]}')
        # logger.debug(f'{self.df[[Col.FINISH_TIME, Col.START_TIME, Col.ELAPSED_TIME]].dtypes}')

        self.df.loc[mask_finish, Col.ELAPSED_TIME] = (self.df.loc[mask_finish, Col.FINISH_TIME]
                                                      - self.df.loc[mask_finish, Col.START_TIME])
        self.df.loc[mask_finish, [Col.VALID, Col.STATUS]] = [True, "OK"]
        # --------------------------------------------------------------
        mask_elapsed = self.df[Col.ELAPSED_TIME].notna() & ~self.df[Col.SCORING_CODE].isin(scoring_codes_selection(is_placing_penalty=False))
        self.df.loc[mask_elapsed, [Col.VALID, Col.STATUS]] = [True, "OK"]
        # logger.debug(f'mask_elapsed \t= \n{mask_elapsed}')
        # with pd.option_context("display.max_rows", None, "display.max_columns", None, "display.width", 0, "display.max_colwidth", None, "display.precision", 3, "display.expand_frame_repr", False): # yapf: disable
        #     logger.debug(f'self.df \t= \n{self.df}')
        # --------------------------------------------------------------
        mask_elapsed_and_start = (self.df[Col.ELAPSED_TIME].notna() &
                        self.df[Col.START_TIME].notna())
        self.df.loc[mask_elapsed_and_start, Col.FINISH_TIME] = (self.df.loc[mask_elapsed_and_start, Col.START_TIME]
                                                      + self.df.loc[mask_elapsed_and_start, Col.ELAPSED_TIME])
        # --------------------------------------------------------------
        mask_not_registered = (self.df[Col.SCORING_CODE] == "NR")
        self.df.loc[mask_not_registered, [Col.VALID, Col.STATUS]] = [False, "NR"]
        # --------------------------------------------------------------

        # for code, spec in ALL_CODE_SPECS.items():
        #     if not spec.score_code_placer_fn:
        #         continue

        #     mask = self.df[Col.SCORING_CODE] == spec.code
        #     if mask.any():
        #         self.df.loc[mask] = (
        #             self.df.loc[mask]
        #             .apply(spec.score_code_placer_fn, axis=1)
        #         )



        # for spec in ALL_CODE_SPECS.values():
        #     if not spec.score_code_placer_fn:
        #         continue
        #     try:
        #         mask_scoring_code = self.df[Col.SCORING_CODE] == spec.code
        #         self.df.loc[mask_scoring_code] = self.df.loc[mask_scoring_code].map(
        #             partial(
        #                 spec.score_code_placer_fn,))  # pyright: ignore
        #     except Exception as exc:
        #         # with pd.option_context("display.max_rows", 10, "display.max_columns", None, "display.width", 0, "display.max_colwidth", None, "display.precision", 3, "display.expand_frame_repr", False): # yapf: disable
        #         logger.error(f'self.df \t= \n{self.df}.\nException: {exc}')
        # raise SheetError(
        #     f"Failed to validate column"
        #     f"Columns \t = \n{self.df.columns}",
        #     workbook_name=self.workbook_name,
        #     sheet_name=self.sheet_name)
        # raise TypeError(f"\n❌ Failed to validate data in column:\n"
        #                 f"  Spec   \t= {spec}\n"
        #                 f"  Note:\n"
        #                 f"  Columns\t= {self.df.columns!r}\n") from exc






        # mask_invalid = (self.df[Col.ELAPSED_TIME].isna() &
        #                 self.df[Col.SCORING_CODE].isna())
        # if mask_invalid.any():
        #     table_str, n_rows = issue_table_OLD(self.df, mask_invalid, [Col.SAIL_NO, Col.ELAPSED_TIME, Col.SCORING_CODE],
        #                                      f"Missing \"{Col.FINISH_TIME}\", \"{Col.ELAPSED_TIME}\" OR \"{Col.SCORING_CODE}\"!")
        #     raise SheetError(
        #         f"No valid times provided AND no \"{Col.SCORING_CODE}\" in {n_rows} row(s):\n" + table_str,
        #         workbook_name=self.workbook_name, sheet_name=self.sheet_name)
        # --------------------------------------------------------------
        mask_elapsed_present = self.df[Col.ELAPSED_TIME].notna()
        self.df.loc[mask_elapsed_present, Col.ELAPSED] = (self.df.loc[mask_elapsed_present, Col.ELAPSED_TIME]
                                                          .dt.total_seconds())
        # --------------------------------------------------------------
        # mask_invalid_code = (
        #     self.df[Col.SCORING_CODE].notna() &
        #     ~self.df[Col.SCORING_CODE].isin(scoring_codes(is_RRS_only=True))
        # )
        # if mask_invalid_code.any():
        #     table_str, n_rows = issue_table_OLD(self.df, mask_invalid_code, [Col.SAIL_NO, Col.SCORING_CODE],
        #                                      f"Unrecognised \"{Col.SCORING_CODE}\"!")
        #     raise SheetError(
        #         f"Invalid \"{Col.SCORING_CODE}\" in {n_rows} row(s):\n" + table_str,
        #         workbook_name=self.workbook_name, sheet_name=self.sheet_name)
        # --------------------------------------------------------------
        logger.warning('FIXME: Not correct for RDG etc.')
        mask_valid_code = (
            self.df[Col.SCORING_CODE].notna() &
            self.df[Col.SCORING_CODE].isin(scoring_codes(is_RRS_only=True))
        )
        # self.df.loc[mask_valid_code, [Col.VALID, Col.STATUS]] = [False, self.df.loc[mask_valid_code, Col.SCORING_CODE]]
        self.df.loc[mask_valid_code, Col.STATUS] = self.df.loc[mask_valid_code, Col.SCORING_CODE]
        self.df.loc[mask_valid_code, Col.VALID] = False

        # ==============================================================
        # Multi-Index DataFrame with Columns in order
        self.df = create_unique_id_index(self.df,
                                         workbook_name=self.workbook_name,
                                         sheet_name=self.sheet_name)
        # Make an outer index of the race name:
        self.df["Race No"] = self.race_no
        self.df["Sheet"] = self.sheet_name  # keep a record of this in the frame. yapf: disable
        # Fix column order...
        NEW_COLS = ["Race No", "Sheet"]
        cols = (NEW_COLS + [c for c in self.df if c not in NEW_COLS])
        self.df = pd.DataFrame(self.df[cols])
        # Create multi-index:
        self.df = (
            self.df
            .reset_index()          # ID becomes a column again
            .set_index(["Race No", "ID"]) # multi-index
            .sort_index() # sort does some kind of tidy.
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

        :returns: 

        """
        include_mask = self.competitors.df[Col.REGISTERED] == True
        # ==============================================================
        expected_ids = set(
            self.competitors.df.index[self.competitors.df[Col.REGISTERED]])
        all_known_ids = set(self.competitors.df.index)
        # present_ids = set(self.df.index)  # assuming ID is the index
        present_ids = set(self.df.index.get_level_values("ID"))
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
            race_no = self.df.index.get_level_values("Race No")[0]
            self.df.loc[
                idx[race_no, list(non_counted_ids)], Col.STATUS] = USER_CODE_SPECS["NR"].code
            self.df.loc[
                idx[race_no, list(non_counted_ids)], Col.VALID] = False
            # race_no = self.df.index.get_level_values("Race No")[0]
            # self.df.loc[list(non_counted_ids),
            #             (race_no, Col.STATUS)] = CODE_SPECS["NOT_REGISTERED"]  # Not Counted

        # ++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++
        if missing_ids:
            df_missing = (self.competitors.df.loc[list(missing_ids), :].assign(Issue="Missing from this race sheet!"))
            ERROR_COLS = [Col.SAIL_NO, Col.BOAT_NAME, "Issue"]
            df_missing = df_missing[ERROR_COLS]
            table_str = tabulate(
                df_missing,
                headers="keys",    # use column names
                tablefmt="grid", showindex=False)
            table_str = "\n".join("  " + line for line in table_str.splitlines())
            logger.warning(
                "Race %s: %d expected competitors missing:",
                self.race_no, len(df_missing))
            warnings.warn(
                SheetWarning(
                    f'Expected competitors are missing from Race {self.race_no}.\n'
                    f'  The {len(missing_ids)} missing competitor(s) are:\n{table_str}\n'
                    f'  They will be awarded "DNC" for this race.',
                    workbook_name=self.workbook_name,
                    sheet_name=self.sheet_name,
                ),
                stacklevel=2,
            )
            # ==============================================================
            # Create race entry from competitor data!
            # index = missing competitor IDs
            # Must be MultiIndex!!
            idx = self.competitors.df.index.intersection(missing_ids)
            # logger.debug(f'idx \t= \n{idx}')
            ids = self.competitors.df.loc[idx, Col.SAIL_NO.value].apply(sail_no_to_ID) # Series()
            sail_nos = self.competitors.df.loc[idx, Col.SAIL_NO.value].to_numpy()      # string list
            # build rows for df_races
            multi_idx = pd.MultiIndex.from_product(
                [[self.race_no], ids],  # Race No + competitor IDs
                names=["Race No", "ID"]
            )
            # --------------------------------------------------------------
            # logger.debug(f'idx \t= \n{idx}')
            # logger.debug(f'multi_idx \t= \n{multi_idx}')
            # BEWARE!: WRONG TYPES HERE WILL CRASH THE CODE!
            df_new = pd.DataFrame(
                {
                    Col.SAIL_NO: sail_nos,
                    # For NaT to be right type do this trick:
                    Col.ELAPSED_TIME: pd.Series([pd.NaT]*len(ids), dtype="timedelta64[ns]"), # trick to get NaTs.
                    Col.ELAPSED: np.nan,
                    Col.SCORING_CODE: RRS_CODE_SPECS["DNC"].code,
                    Col.STATUS: RRS_CODE_SPECS["DNC"].code,
                    Col.VALID: False, # MUST BE SCALAR LIKE THIS TO BE CREATED CORRECTLY IN MULTI-INDEX.
                    Col.COMMENT: "Missing entry for this competitor added!",
                },
                index=multi_idx
            )
            self.df = pd.concat([self.df, df_new])
            # with pd.option_context("display.max_rows", 10, "display.max_columns", None, "display.width", 0, "display.max_colwidth", None, "display.precision", 3, "display.expand_frame_repr", False): # yapf: disable
            #     logger.debug(f'df_new  \t= \n{df_new}')
            #     logger.debug(f'self.df \t= \n{self.df}')
            # logger.debug(f'self.df.types \t= \n{self.df.dtypes}') # or df.dtypes["A"]
            # ==============================================================
        # ++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++
        # Extra boats or not included boats are in this race.
        if new_unknown_ids:
            extra_sailnos = list(self.df.loc[list(new_unknown_ids),
                                             canonical(Col.SAIL_NO)])
            logger.warning(
                "Race %s: %d unrecognised competitors present: %s",
                self.race_no,
                len(new_unknown_ids),
                sorted(new_unknown_ids),
            )
            warnings.warn(
                SheetWarning(
                    f'Extra unrecognised competitors participated in Race {self.race_no}.\n'
                    # f'  The {len(extra_ids)} extra competitor(s) IDs are: {sorted(extra_ids)}.\n'
                    f'  The {len(new_unknown_ids)} extra competitor(s) Sail Nos are: {extra_sailnos}.',
                    workbook_name=self.workbook_name,
                    sheet_name=self.sheet_name,
                ),
                stacklevel=2,
            )
            # Score as Not Counted.
            self.df.loc[list(new_unknown_ids), Col.STATUS] = RRS_CODE_SPECS["NR"].code  # Not Registered so not counted
            self.df.loc[list(new_unknown_ids), Col.VALID] = False
            # self.df.loc[list(new_unknown_ids),
            #             canonical(Col.ELAPSED_TIME)] = CODE_SPECS["NOT_REGISTERED"]  # Not Registered so not counted
            # self.df.loc[list(new_unknown_ids), Col.VALID] = False
            # Create matching entry in self.competitors.df
            idx = list(new_unknown_ids)
            ids = self.df.loc[idx, canonical(Col.SAIL_NO)]
            df_new = pd.DataFrame(
                {
                    Col.SAIL_NO: pd.Series(ids, dtype=str),
                    Col.BOAT_NAME: pd.Series(["[Unknown CHECK YOUR DATA!]"]*len(ids), dtype=str),
                    Col.HELM: pd.Series(["[Unknown CHECK YOUR DATA!]"]*len(ids), dtype=str),
                    Col.CREW: pd.Series(["[Unknown CHECK YOUR DATA!]"]*len(ids), dtype=str),
                    Col.CLUB: pd.Series(["[Unknown CHECK YOUR DATA!]"]*len(ids), dtype=str),
                    Col.PRE_SERIES_HANDICAP: pd.Series([1.0]*len(ids), dtype=float),
                    Col.PRE_SERIES_HANDICAP_CONFIDENCE: pd.Series(["Zero"]*len(ids), dtype=str),
                    Col.REGISTERED: pd.Series([False]*len(ids), dtype=bool),
                    # Col.MEMBER: pd.Series([False]*len(ids), dtype=bool),
                    Col.COMMENT: pd.Series([f"Missing entry for this competitor added from sheet {self.sheet_name}!"]*len(ids), dtype=str),
                },
                index=idx,  # type: ignore
            )               # yapf: disable
            # df_new = pd.DataFrame(
            #     {
            #         Col.SAIL_NO: sail_nos,
            #         Col.BOAT_NAME: "[Unknown CHECK YOUR DATA!]",
            #         Col.HELM: "[Unknown CHECK YOUR DATA!]",
            #         Col.CREW: "[Unknown CHECK YOUR DATA!]",
            #         Col.CLUB: "[Unknown CHECK YOUR DATA!]",
            #         Col.PRE_SERIES_HANDICAP: 1.0,
            #         Col.PRE_SERIES_HANDICAP_CONFIDENCE: "Zero",
            #         Col.INCLUDE: False,
            #         Col.MEMBER: False,
            #         Col.COMMENT:
            #         f"Missing entry for this competitor added from sheet {self.sheet_name}!",
            #     },
            #     index=idx,  # type: ignore
            # )               # yapf: disable
            self.competitors.df = pd.concat([self.competitors.df, df_new])

            # with pd.option_context("display.max_rows", 10, "display.max_columns", None, "display.width", 0, "display.max_colwidth", None, "display.precision", 3, "display.expand_frame_repr", False): # yapf: disable
            #     logger.debug(f'self.df \t= \n{self.df}')
            #     logger.debug(f'self.competitors.df \t= \n{self.competitors.df}')
            #     logger.debug(f'extra_ids \t= {extra_ids}')

        # logger.debug(f'missing_ids \t= \n{missing_ids}')
        # ==============================================================
        # with pd.option_context("display.max_rows", 10, "display.max_columns", None, "display.width", 0, "display.max_colwidth", None, "display.precision", 3, "display.expand_frame_repr", False): # yapf: disable
        #     logger.debug(f'self.competitors.df \t= \n{self.competitors.df}')
        #     logger.debug(f'extra_ids \t= {new_unknown_ids}')
        #     logger.debug(f'self.df \t= \n{self.df}')
        #     logger.debug(f'missing_ids \t= \n{missing_ids}')
        # with pd.option_context("display.max_rows", 10, "display.max_columns", None, "display.width", 0, "display.max_colwidth", None, "display.precision", 3, "display.expand_frame_repr", False): # yapf: disable
        #     logger.debug(f'self.df \t= \n{self.df}')
        # logger.debug(f'self.df.types \t= \n{self.df.dtypes}') # or df.dtypes["A"]
        assert isinstance(self.df.index, pd.MultiIndex)
        return
