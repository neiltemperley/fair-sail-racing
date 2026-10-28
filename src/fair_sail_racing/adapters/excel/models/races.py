from __future__ import annotations

import logging
import sys
import warnings
from dataclasses import dataclass, field
from types import CellType

import numpy as np
import pandas as pd
from fair_sail_racing.pipeline import (ALL_INPUT_CODE_SPECS,
                                       scoring_codes_selection)
from fair_sail_racing.pipeline.race.code_specs import SCORING_PENALTY_CODES, USER_CODE_SPECS
from fair_sail_racing.schema import YARDSTICK_REFERENCE, Code, Col, canonical, CompetitorStatus
from fair_sail_racing.utils import (SheetWarning, create_unique_id,
                                    issue_table, order_columns,
                                    race_cols_order, sail_no_to_ID)
from ..specs.base import ScoringPenaltyRequirement, ValidTimeRequirement
from ..specs.race import RACE
from ..validation.engine import run_validation
from ..validation.rules import ValidationRule
from ..validation.type_classifier import CellType, df_classify_cell_types
from ..validation.validation_issues import Severity, ValidationIssues
#from ..validation.id_audit import IDAudit
from ..workbook import ExcelWorkbook
from .competitors import CompetitorsSheet
from .sheet import Sheet

# ##############################################################
logger = logging.getLogger(__name__)
handler = logging.StreamHandler(sys.stdout)
formatter_str: str = '%(levelname)-8s:%(filename)-15s:%(lineno)4d: %(funcName)-12s: %(message)s'
formatter = logging.Formatter(formatter_str)
handler.setFormatter(formatter)
logger.addHandler(handler)
logger.setLevel(logging.DEBUG)  # DEBUG, INFO, WARNING, ERROR
# ##############################################################
COL_KNOWN_ID = "Known ID"
COL_FOUND = "Found"
COL_MISSING = "Missing"
COL_RACES_FOUND = "Races Found"
COL_RACES_MISSING = "Races Missing"
COL_RACES_FOUND_LIST = "Races Found List"

COL_RACES_LIST = "Race List"
COL_SHEETS_LIST = "Sheets List"


@dataclass
class RaceSheets:
    # All races in long format:
    df_races: pd.DataFrame
    df_competitors: pd.DataFrame
    df_missing_registered_competitors: pd.DataFrame = field(
        default_factory=pd.DataFrame)
    workbook_name: str = field(default="")

    def __post_init__(self):
        self.detect_data_entry_issues()

    @classmethod
    def from_workbook(
        cls,
        wb: ExcelWorkbook,
        competitors: CompetitorsSheet,
    ) -> RaceSheets:
        races_data = wb.get_race_sheets()
        df_races = []
        df_missing_registered_competitors = []

        for i, sheet_name, df in races_data:
            rs = RaceSheet.from_df(
                df,
                i,
                competitors,
                wb.name,
                sheet_name=sheet_name,
            )

            df_races.append(rs.df_validated)
            if not rs.df_missing_registered_competitors.empty:
                df_missing_registered_competitors.append(
                    rs.df_missing_registered_competitors)

        df_races_long: pd.DataFrame = pd.concat(df_races, ignore_index=True)
        return cls(
            df_races_long,
            competitors.df_validated,
            pd.concat(
                df_missing_registered_competitors,
                ignore_index=True,
            ) if df_missing_registered_competitors else pd.DataFrame(),
            wb.name,
        )

    def detect_data_entry_issues(self) -> None:
        # --------------------------------------------------------------

        df_races = self.df_races
        df_competitors = self.df_competitors
        registered_ids = set(df_competitors.loc[df_competitors[Col.REGISTERED],
                                                Col.ID])
        known_ids = set(df_competitors[Col.ID])

        # ==============================================================
        cols = [Col.SAIL_NO, Col.SHEET, Col.RACE_NAME, Col.EXCEL_ROW_NO]
        # Audit-relevant data from df_races. We don't include Col.ADDED_AUTOMATICALLY.
        df_audit = df_races.loc[
            ~df_races[Col.ADDED_AUTOMATICALLY],
            [Col.ID, Col.RACE_NO, *cols, Col.
             ADDED_AUTOMATICALLY]].drop_duplicates().copy()

        df_audit[Col.REGISTERED] = df_audit[Col.ID].isin(registered_ids) # type: ignore yapf: disable
        df_audit[COL_KNOWN_ID] = df_audit[Col.ID].isin(known_ids)        # type: ignore yapf: disable

        df_audit[Col.COMPETITOR_STATUS] = CompetitorStatus.REGISTERED
        df_audit.loc[
            ~df_audit[Col.REGISTERED] & df_audit[COL_KNOWN_ID],
            Col.COMPETITOR_STATUS,
        ] = CompetitorStatus.UNREGISTERED_KNOWN
        df_audit.loc[~df_audit[COL_KNOWN_ID],
                     Col.COMPETITOR_STATUS] = CompetitorStatus.UNKNOWN

        # ==============================================================
        # Audit missing entries for registered competitors
        race_nos = sorted(df_races[Col.RACE_NO].unique())
        df_expected = (
            df_competitors.loc[df_competitors[Col.REGISTERED],
                               [Col.ID]].drop_duplicates()  # 
            .merge(pd.DataFrame({Col.RACE_NO: race_nos}), how="cross")  #
            .merge(
                df_audit[[Col.ID, Col.RACE_NO, *cols]]  #
                .assign(  # type: ignore 
                    **{COL_FOUND: True}),
                on=[Col.ID, Col.RACE_NO],
                how="left",
                validate="one_to_one",
            ))

        df_expected[COL_FOUND] = df_expected[COL_FOUND].fillna(False).astype(
            bool)
        df_expected[COL_MISSING] = ~df_expected[COL_FOUND]

        df_expected_summary = df_expected.groupby(Col.ID).agg(
            **{
                COL_RACES_FOUND: (COL_FOUND, "sum"),
                COL_RACES_MISSING: (COL_MISSING, "sum"),
            })

        # Build missing-race lists separately, avoiding index-dependent masks.
        missing_races = (df_expected.loc[df_expected[COL_MISSING]].groupby(
            Col.ID)[Col.RACE_NO].agg(list))

        df_expected_summary[COL_RACES_LIST] = [
            missing_races.get(competitor_id, [])
            for competitor_id in df_expected_summary.index
        ]

        # ==============================================================
        # Identify unexpected IDs that may be typos
        n_races = df_races[Col.RACE_NO].nunique()
        df_unexpected_unknown = df_audit.loc[df_audit[Col.COMPETITOR_STATUS] ==
                                             CompetitorStatus.UNKNOWN].copy()
        df_unexpected_unknown[COL_RACES_FOUND] = (
            df_unexpected_unknown.groupby(
                Col.ID)[Col.RACE_NO].transform("nunique"))
        df_unexpected_unknown[Col.FEW_RACES_FOUND] = (
            (n_races == 1)
            | (df_unexpected_unknown[COL_RACES_FOUND] <= n_races / 2))

        # logger.debug('df_unexpected_unknown \t= \n%s', df_unexpected_unknown.to_string(max_rows=14, float_format=lambda x: f"{x:.3f}")) # yapf: disable

        # ==============================================================
        # These could also be typos though less likely:
        df_unexpected_known = df_audit.loc[(
            df_audit[Col.COMPETITOR_STATUS] == CompetitorStatus.UNREGISTERED_KNOWN)]

        # ==============================================================

        # logger.debug('df_audit \t= \n%s', df_audit.to_string(max_rows=50, float_format=lambda x: f"{x:.3f}")) # yapf: disable
        # logger.debug('df_expected \t= \n%s', df_expected.to_string(max_rows=50, float_format=lambda x: f"{x:.3f}")) # yapf: disable
        # logger.debug('df_expected_summary           \t= \n%s', df_expected_summary.to_string(max_rows=50, float_format=lambda x: f"{x:.3f}")) # yapf: disable
        # logger.debug('df_unexpected_unknown_summary \t= \n%s', df_unexpected_unknown_summary.to_string(max_rows=14, float_format=lambda x: f"{x:.3f}")) # yapf: disable
        # logger.debug('df_unexpected_known_summary   \t= \n%s', df_unexpected_known_summary.to_string(max_rows=14, float_format=lambda x: f"{x:.3f}")) # yapf: disable

        n_races = df_races[Col.RACE_NO].nunique()
        mask_unknown = df_races[Col.COMPETITOR_STATUS].eq(CompetitorStatus.UNKNOWN)
        df_races_unknown = df_races.loc[mask_unknown].copy()
        df_races_unknown[Col.FEW_RACES_FOUND] = (
            (n_races == 1)
            | (df_races_unknown.groupby(Col.ID)[Col.RACE_NO].transform("nunique") <= n_races / 2))

        self.report_expected_missing(df_races)
        self.report_unexpected_known(df_races)
        self.report_unexpected_unknown_possible_typos(df_races_unknown)
        self.report_unexpected_unknown_possible_visitors(df_races_unknown)
        return

    def report_expected_missing(self, df_races: pd.DataFrame):
        """Report registered competitors that are missing from race(s).
        This is a summary report, because a detailed report per race is too long.
        Note: Since the boat is missing there is little to report.
        :param df_expected: contains a MISSING column.
        :returns: None
        """
        df_expected_missing_new = df_races.loc[df_races[Col.ADDED_AUTOMATICALLY]] # yapf: disable
        df = pd.DataFrame(
            df_expected_missing_new
            .drop_duplicates()  #
            .groupby(Col.ID, as_index=False)
            .agg(
                **{
                    Col.SAIL_NO: (Col.SAIL_NO, "first"),
                    COL_RACES_LIST: (Col.RACE_NO, list),
                    COL_SHEETS_LIST: (Col.SHEET, list),
                }))

        #logger.debug('df \t= \n%s', df.to_string(max_rows=14, float_format=lambda x: f"{x:.3f}")) # yapf: disable

        # --------------------------------------------------------------
        df[Col.ISSUE] = (f"Registered competitor missing from race(s) listed.\n"
                         # "- First check for recording or data entry errors.\n"
                         # "- Then consider adding this competitor to race(s) listed to silence this warning!\n"
                         "Check for recording or data entry errors.\n"
                         f"To silence this warning add this competitor to race(s) listed with appropriate \"{Col.SCORING_CODE}\".\n"
                         f"This competitor is awarded \"{Code.DID_NOT_COMPETE}\" in race(s) shown.")
        df[Col.SEVERITY] = Severity.WARNING
        error_cols = [
            Col.SAIL_NO,
            COL_RACES_LIST,
            COL_SHEETS_LIST,
            Col.ISSUE,
            Col.SEVERITY,
        ]
        table_str, _ = issue_table(df[error_cols].sort_values( # type: ignore 
            by=[Col.SAIL_NO]))
        logger.debug(f"\n{table_str}") # yapf: disable

    def report_unexpected_known(self, df_races: pd.DataFrame):
        logger.warning('FIXME: Put in competitor sheet name.')
        df = df_races[df_races[Col.COMPETITOR_STATUS].eq(CompetitorStatus.UNREGISTERED_KNOWN)].copy()
        df[Col.ISSUE] = (
            f"Unexpected, unregistered known competitor!\n"
            f"Check the \"{Col.REGISTERED}\" column in \"Competitors\" sheet is correct for this competitor.")
        df[Col.SEVERITY] = Severity.WARNING
        error_cols = [
            Col.SHEET,
            Col.RACE_NO,
            Col.RACE_NAME,
            Col.EXCEL_ROW_NO,
            Col.SAIL_NO,
            Col.ISSUE,
            Col.SEVERITY,
        ]
        table_str, _ = issue_table(df[error_cols].sort_values( # type: ignore 
            by=[Col.SAIL_NO, Col.RACE_NO]))
        logger.debug(f"\n{table_str}") # yapf: disable

    def report_unexpected_unknown_possible_typos(self, df_races_unknown: pd.DataFrame):
        """Report unexpected (unregistered) unknown competitors which appear in 50% or
        less of all races.
        Note: That boats that appear in more than 50% of races may be unknown visitors.
        Unknown means no match in the Competitors sheet against ID.
        These are high likelihood typo candidates.
        :param df_unexpected_unknown: 
        :returns: None
        """
        df: pd.DataFrame = df_races_unknown.loc[df_races_unknown[Col.FEW_RACES_FOUND].eq(True)].copy()
        df[Col.ISSUE] = (f"Unrecognised \"{Col.SAIL_NO}\"!\n"
                         "Possible race recording or typing error.")
        df[Col.SEVERITY] = Severity.ERROR
        error_cols = [
            Col.SHEET,
            Col.RACE_NO,
            Col.RACE_NAME,
            Col.EXCEL_ROW_NO,
            Col.SAIL_NO,
            Col.ISSUE,
            Col.SEVERITY,
        ]
        table_str, _ = issue_table(df[error_cols].sort_values(
            by=[Col.SAIL_NO, Col.RACE_NO]))  # type: ignore
        logger.debug(f"\n{table_str}") # yapf: disable

    def report_unexpected_unknown_possible_visitors(self, df_races_unknown: pd.DataFrame):
        """Report unexpected (unregistered) unknown competitors which appear in more than 50% of all races.
        Unknown means no match in the Competitors sheet against ID.
        These are most likely visitors than consistent data errors.
        :param df_unexpected_unknown: 
        :returns: None
        """
        df: pd.DataFrame = df_races_unknown.loc[df_races_unknown[Col.FEW_RACES_FOUND].eq(False)].copy()

        # Add summary column:
        df = (df.groupby(Col.ID, as_index=False) # type: ignore 
              .agg(
                  **{
                      Col.SAIL_NO: (Col.SAIL_NO, "first"),
                      COL_RACES_LIST: (Col.RACE_NO, list),
                      COL_SHEETS_LIST: (Col.SHEET, list),
                  }))

        df[Col.ISSUE] = (f"Unrecognised competitor in race(s) listed!\n"
                         "Possible visitor, but could be a repeated race recording or typing error.\n"
                         f"To silence this warning set column \"{Col.SCORING_CODE}\" = {Code.DID_NOT_REGISTER} ({USER_CODE_SPECS[Code.DID_NOT_REGISTER].full_name}) "
                         f"OR register this competitor in sheet \"Competitors\".\n"
                         )
        df[Col.SEVERITY] = Severity.WARNING
        error_cols = [
            Col.SAIL_NO,
            COL_RACES_LIST,
            COL_SHEETS_LIST,
            Col.ISSUE,
            Col.SEVERITY,
        ]
        table_str, _ = issue_table(df[error_cols].sort_values(
            by=[Col.SAIL_NO]))  # type: ignore
        logger.debug(f"\n{table_str}") # yapf: disable

    def report_missing_registered_competitors(self):
        """Report registered competitors that didn't appear in one or more races.
        Run this after all races have been read.
        
        :param df_races: long form of all races.
        :returns: N/A
        """
        if self.df_missing_registered_competitors.empty:
            return
        n_missing = self.df_missing_registered_competitors[Col.ID].nunique()
        # logger.debug('self.df_missing_registered_competitors \t= \n%s', self.df_missing_registered_competitors.to_string(max_rows=14, float_format=lambda x: f"{x:.3f}")) # yapf: disable
        error_cols = [
            Col.SHEET,
            Col.RACE_NO,
            Col.RACE_NAME,
            Col.SAIL_NO,
            Col.BOAT_NAME,
            Col.SCORING_CODE,
            Col.ISSUE,
            Col.SEVERITY,
        ]
        table_str, _ = issue_table(self.df_missing_registered_competitors[error_cols].sort_values(
            by=[Col.RACE_NO, Col.SAIL_NO]))  # type: ignore
        logger.debug(f"{n_missing} registered competitor(s) missing from race(s).") # yapf: disable
        warnings.warn(
            SheetWarning(
                f"Note: {n_missing} registered competitor(s) missing from race(s) shown.\n"
                f"{table_str}\n"
                f'  They will be awarded "{Code.DID_NOT_COMPETE}" for the relevant races.\n'
                f'  Check the "{Col.SAIL_NO}s" entered in each race '
                f"sheet are correct and match those of expected competitors.\n"
                f"  Have you missed someone?",
                workbook_name=self.workbook_name,
                sheet_name=None,
            ),
            stacklevel=2,
        )

    def calc_yardstick_times(self, df_races: pd.DataFrame,
                             df_competitors: pd.DataFrame) -> pd.DataFrame:
        """Calc Col.TIME_YARDSTICK
        If no yardsticks where provided all yardsticks = YARDSTICK_REFERENCE so
        Col.RACE_YARDSTICK_CORRECTED_ELAPSED = Col.TIME_ELAPSED
        Final processing specific to race sheet ready for calculating, placings and performance etc.
            """
        df = df_races.copy()

        assert Col.YARDSTICK not in df.columns, "Yardstick already in DataFrame!"
        # Copy across class and yardsticks:
        df = df.merge(
            df_competitors[[Col.ID, Col.REGISTERED, Col.CLASS, Col.YARDSTICK]],
            on=Col.ID,
            how="left",
            validate="many_to_one",
        )
        # logger.debug('df \t= \n%s', df.to_string(max_rows=14, float_format=lambda x: f"{x:.3f}")) # yapf: disable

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

@dataclass
class RaceSheet(Sheet):
    """Read and verify a worksheet containing one race.
    Core scratch data is calculated: e.g Elapsed Times, and Yardstick Times.
    Note that competitor data may be updated from race data, i.e. when a new competitor ID is found
    in the race sheet.
    """
    race_no: int  # 1...N races in order
    competitors: CompetitorsSheet
    df_missing_registered_competitors: pd.DataFrame = field(default_factory=pd.DataFrame)

    def __post_init__(self):
        # NOTE: Can't simply call super().__post_init__() because
        # of extra steps and validations...
        # --------------------------------------------------------------
        # For error reporting and writeback to Excel if required.
        self.df_raw[Col.EXCEL_ROW_NO] = self.df_raw.index + 2
        # We update this later in validated version:
        # self.df_raw[Col.COMPETITOR_STATUS] = pd.Series(
        #     pd.NA, index=self.df_raw.index, dtype="string")
        # --------------------------------------------------------------
        df = self.normalise_to_canonical_column_names(self.df_raw)
        df = self.validate_column_schema(df)
        #
        # For later audit indicate not added by software.
        self.df_raw[Col.ADDED_AUTOMATICALLY] = False
        df[Col.ADDED_AUTOMATICALLY] = False
        #
        # Do this after column name changes:
        self.issues = ValidationIssues(
            self.workbook_name, self.sheet_name, self.df_raw,
            self.map_raw_to_normalised_column_names(df))
        # Data:
        df = self.add_extra_columns(df)
        df = df.replace(r"^\s*$", pd.NA, regex=True)  # tidy empty strings

        # --------------------------------------------------------------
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
        # --------------------------------------------------------------
        # Initial issues:
        df = self.validate_normalised_column_data(df)
        self.issues.report()

        # --------------------------------------------------------------
        # More complex cross-column validation:
        # Data should be valid now:
        df = self.normalise_types(df)
        df = self.fill_column(df)
        df = self.validate_extra(df)
        self.issues.report()

        # Integrate with competitors and yardsticks:
        self.df_validated = self.process(df)

        # logger.debug(f'========== RACE NO. {self.race_no}: self.df_validated       \t= \n%s', self.df_validated.to_string(max_rows=14, float_format=lambda x: f"{x:.3f}")) # yapf: disable
        # logger.debug(f"## RACE NO. {self.race_no}: self.df_validated.types\t=\n{self.df_validated.dtypes}") # yapf: disable
        return

    def set_competitor_status_column(self, df: pd.DataFrame) -> pd.DataFrame:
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
                workbook_name: str,
                sheet_name: str) -> RaceSheet:
        return cls(df,
                   workbook_name,
                   sheet_name=sheet_name,
                   sheet_spec=RACE,
                   race_no=race_no,
                   competitors=competitors)

    def validate_normalised_column_data(self,
                                        df: pd.DataFrame) -> pd.DataFrame:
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
            # Basic check because unique ID is built on SAIL_NO:
            ValidationRule(
                id=Col.SAIL_NO + " DUPLICATE",
                # error_mask=lambda df: (df[Col.SAIL_NO].astype(str).str.strip().
                #                        duplicated(keep=False)),
                error_mask=lambda df: (
                    df[Col.SAIL_NO].notna() &
                    df[Col.SAIL_NO].astype(str).str.strip() #
                    .duplicated(keep=False)),
                issue=f'Duplicate "{Col.SAIL_NO}".',
                report_cols=[Col.SAIL_NO],
                severity=Severity.ERROR,
            ),
            ValidationRule(
                id=Col.SAIL_NO + " MISSING",
                error_mask=lambda df: (
                    df[Col.SAIL_NO].isna()
                    & (df[Col.TIME_FINISH_HMS].notna() |
                       df[Col.TIME_ELAPSED_HMS].notna())
                    #     df_types[Col.TIME_FINISH_HMS].eq(CellType.TIME)
                    #     | df_types[Col.TIME_FINISH_HMS].eq(CellType.TIME_STR)
                    #     | df_types[Col.TIME_ELAPSED_HMS].eq(CellType.TIME)
                    #     | df_types[Col.TIME_ELAPSED_HMS].eq(CellType.TIME_STR)
                    # )
                ),
                issue=f'Missing "{Col.SAIL_NO}".',
                report_cols=[
                    Col.SAIL_NO,
                    #Col.TIME_FINISH_HMS, Col.TIME_ELAPSED_HMS,
                    #Col.SCORING_CODE, Col.SCORING_PENALTY_OR_REDRESS
                ],
                severity=Severity.ERROR,
            ),
            # --------------------------------------------------------------
            # Scoring code found in wrong column:
            ValidationRule(
                id=Col.SCORING_CODE + " WRONG COLUMN FINISH",
                error_mask=lambda df: (
                    df_types[Col.TIME_FINISH_HMS].eq(CellType.SCORING_CODE) # type: ignore 
                ),
                issue=f'"{Col.SCORING_CODE}" found in "{Col.TIME_FINISH_HMS}" column!\n'
                f'Should be a single code in the "{Col.SCORING_CODE}" column.',
                report_cols=[
                    Col.SAIL_NO, Col.SCORING_CODE,
                    Col.TIME_FINISH_HMS
                ],
                severity=Severity.ERROR,
            ),
            ValidationRule(
                id=Col.SCORING_CODE + " WRONG COLUMN ELAPSED",
                error_mask=lambda df: (
                    df_types[Col.TIME_ELAPSED_HMS].eq(CellType.SCORING_CODE) # type: ignore 
                ),
                issue=f'"{Col.SCORING_CODE}" found in "{Col.TIME_ELAPSED_HMS}" column!\n'
                f'Should be a single code in the "{Col.SCORING_CODE}" column.',
                report_cols=[
                    Col.SAIL_NO, Col.SCORING_CODE,
                    Col.TIME_ELAPSED_HMS
                ],
                severity=Severity.ERROR,
            ),
            ValidationRule(
                id=Col.SCORING_CODE + " WRONG COLUMN REDRESS",
                error_mask=lambda df: (
                    df_types[Col.SCORING_PENALTY_OR_REDRESS].eq(CellType.SCORING_CODE) # type: ignore 
                ),
                issue=f'"{Col.SCORING_CODE}" found in "{Col.SCORING_PENALTY_OR_REDRESS}" column!\n'
                f'Should be a single code in the "{Col.SCORING_CODE}" column.',
                report_cols=[
                    Col.SAIL_NO, Col.SCORING_CODE,
                    Col.SCORING_PENALTY_OR_REDRESS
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
                    Col.SAIL_NO,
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
                    Col.SAIL_NO,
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
                    Col.SAIL_NO,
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
                    Col.SAIL_NO,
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
                    Col.SAIL_NO, Col.SCORING_CODE,
                ],
                severity=Severity.ERROR,
            ),
            ValidationRule(
                id=Col.SCORING_PENALTY_OR_REDRESS + " UNRECOGNISED",
                error_mask=lambda df: (
                    ~(df_types[Col.SCORING_PENALTY_OR_REDRESS].isna()
                      | df_types[Col.SCORING_PENALTY_OR_REDRESS].eq(CellType.FLOAT)
                      | df_types[Col.SCORING_PENALTY_OR_REDRESS].eq(CellType.FLOAT_STR)
                      | df_types[Col.SCORING_PENALTY_OR_REDRESS].eq(CellType.INT)
                      | df_types[Col.SCORING_PENALTY_OR_REDRESS].eq(CellType.INT_STR)
                      # | df_types[Col.SCORING_PENALTY_OR_REDRESS].eq(CellType.FLOAT_STR)
                      )
                ),
                issue=f'Unrecognised value found in "{Col.SCORING_PENALTY_OR_REDRESS}" column!\n'
                f'Must be a number.',
                report_cols=[
                    Col.SAIL_NO, Col.SCORING_PENALTY_OR_REDRESS,
                ],
                severity=Severity.ERROR,
            ),
            ValidationRule(
                id=Col.SCORING_PENALTY_OR_REDRESS + " BLANK_EXPECTED",
                error_mask=lambda df:
                (df[Col.SCORING_CODE].isna()
                 & df[Col.SCORING_PENALTY_OR_REDRESS].notna()),
                issue=
                f'If "{Col.SCORING_CODE}" is blank, "{Col.SCORING_PENALTY_OR_REDRESS}" should be blank too!',
                report_cols=[
                    Col.SAIL_NO, Col.SCORING_CODE,
                    Col.SCORING_PENALTY_OR_REDRESS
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
            Col.ID, Col.RACE_NAME, Col.SAIL_NO, Col.SCORING_CODE, Col.COMMENT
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

        df[Col.SCORING_PENALTY_OR_REDRESS] = pd.to_numeric(
            df[Col.SCORING_PENALTY_OR_REDRESS]).astype("Float64")  # type: ignore # yapf: disable

        # logger.debug('df \t= \n%s', df.to_string(max_rows=14, float_format=lambda x: f"{x:.3f}")) # yapf: disable
        # logger.debug(f'df.types \t= \n{df.dtypes}')  # or df.dtypes["A"]
        return df

    def fill_column(self, df: pd.DataFrame) -> pd.DataFrame:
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

        # df[Col.TIME_START_HMS] = pd.to_timedelta(
        #     df[Col.TIME_START_HMS],  # type: ignore
        #     errors="coerce")
        # if Col.TIME_FINISH_HMS in df.columns:
        #     df[Col.TIME_FINISH_HMS] = pd.to_timedelta(
        #         df[Col.TIME_FINISH_HMS],  # type: ignore
        #         errors="coerce")
        # if Col.TIME_ELAPSED_HMS in df.columns:
        #     df[Col.TIME_ELAPSED_HMS] = pd.to_timedelta(
        #         df[Col.TIME_ELAPSED_HMS],  # type: ignore
        #         errors="coerce")

        return df

    def validate_extra(self, df: pd.DataFrame) -> pd.DataFrame:
        """Extra validation specific to this Sheet

        :returns: updated df
        """
        # --------------------------------------------------------------
        df = df.copy()
        df = self.validate_scoring_codes_penalties_times(df)
        df = self.validate_race(df)
        df = self.validate_race_competitors(df)
        return df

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
            error_mask=lambda df, scoring_code=scoring_code, req=req: self.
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
        # # A fully empty column is NaN not pd.NA so we ensure pd.NAs:
        # df_validated[Col.SCORING_CODE] = df_validated[Col.SCORING_CODE].astype(
        #     "string")
        # ==============================================================
        # Check Col.SCORING_PENALTY_OR_REDRESS values make sense:
        rules = [
            self.make_penalty_rule(code, spec.scoring_penalty_req)
            for code, spec in ALL_INPUT_CODE_SPECS.items()
        ]

        # ==============================================================
        for code, spec in ALL_INPUT_CODE_SPECS.items():
            if spec.times_req == ValidTimeRequirement.FORBIDDEN:
                rules.append(
                    ValidationRule(
                        id=f"{code}_FORBIDDEN_TIME",
                        error_mask=lambda df, code=code: (
                            df[Col.SAIL_NO].notna() & ((df[Col.SCORING_CODE] == code)
                            & (df[Col.TIME_FINISH_HMS].notna()
                               | df[Col.TIME_ELAPSED_HMS].notna()))),
                        issue=
                        f'"{code}" requires a blank "{Col.TIME_FINISH_HMS}" and "{Col.TIME_ELAPSED_HMS}"!',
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
                        error_mask=lambda df, code=code: (
                            df[Col.SAIL_NO].notna() & (df[Col.SCORING_CODE] == code)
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
                error_mask=lambda df: (df[Col.SAIL_NO].notna() & (df[Col.SCORING_CODE].isna()
                                       & ~self.valid_time(df))),
                issue=f'This entry requires a proper:\n'
                f'"{Col.TIME_START_HMS}" and "{Col.TIME_FINISH_HMS}"; OR "{Col.TIME_ELAPSED_HMS}";\nOR a "{Code.DID_NOT_COMPETE}", "{Code.DID_NOT_FINISH}" or similar "{Col.SCORING_CODE}"!',
                report_cols=[
                    Col.SAIL_NO, Col.TIME_START_HMS, Col.TIME_FINISH_HMS,
                    Col.TIME_ELAPSED_HMS, Col.SCORING_CODE,
                    Col.SCORING_PENALTY_OR_REDRESS
                ],
                severity=Severity.WARNING,
            ))

        # ==============================================================

        return run_validation(self, df_validated, rules)

    def validate_race(self, df_validated: pd.DataFrame):
        """Calc and validate complex time relationships.
        Fixes types.
        Ensures we have a valid Elapsed Time if possible.
        Converts frame to multi-index for processing and combining with Competitors.
        This assumes all data is valid or NA.
        """
        df_validated = df_validated.dropna(subset=[canonical(
            Col.SAIL_NO)]).copy()  # drop rows without sail numbers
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
        # 2026-08-24 08:02: Putting Code.DID_NOT_REGISTER in a column is DEPRECATED.
        mask_not_registered = (
            df_validated[Col.SCORING_CODE] == Code.DID_NOT_REGISTER)
        # df_validated.loc[mask_not_registered, Col.VALID_PLACING_TIME] = False

        # ==============================================================
        df_validated = create_unique_id(df_validated,
                                        workbook_name=self.workbook_name,
                                        sheet_name=self.sheet_name)
        # Add key cols:
        df_validated[Col.RACE_NO] = self.race_no
        df_validated[Col.SHEET] = self.sheet_name  # keep a record of this in the frame. yapf: disable
        df_validated = self.set_competitor_status_column(df_validated)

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
        :returns: races df_validated

        """
        logger.warning('FIXME: Rethink code.  Creating entry upsets detect_data_entry_issues(). Reconcile!')
        expected_ids = set(self.competitors.df_validated.loc[
            self.competitors.df_validated[Col.REGISTERED], Col.ID])
        present_ids = set(df_race_validated[Col.ID])
        missing_ids = list(expected_ids - present_ids)  # should be counted but missing from race.

        if missing_ids:
            self.df_missing_registered_competitors = (
                self.competitors.df_validated.loc[
                    self.competitors.df_validated[Col.ID].isin(
                        missing_ids)
                ].assign(**{
                    Col.RACE_NO: df_race_validated.iloc[0][Col.RACE_NO],
                    Col.SHEET: self.sheet_name,
                    Col.RACE_NAME: df_race_validated.iloc[0][Col.RACE_NAME],
                    Col.SCORING_CODE: Code.DID_NOT_COMPETE,
                    Col.ISSUE: "Missing from this race sheet!",
                    Col.SEVERITY: Severity.WARNING,
                }))
            # ==============================================================
            # Create race entry from competitor data for registered competitors missing from this race!

            mask_missing = self.competitors.df_validated[Col.ID].isin(
                missing_ids)  # type: ignore
            ids = self.competitors.df_validated.loc[
                mask_missing,
                Col.SAIL_NO.value].apply(sail_no_to_ID).to_numpy()
            s_sail_nos = self.competitors.df_validated.loc[
                mask_missing, Col.SAIL_NO.value].to_numpy()  # string list

            # BEWARE!: WRONG TYPES HERE WILL CRASH THE CODE!
            df_new_competitors_in_race = pd.DataFrame(
                {
                    Col.RACE_NO: self.race_no,
                    Col.ID: ids,
                    Col.SHEET: df_race_validated[Col.SHEET].iloc[0],
                    Col.RACE_NAME: df_race_validated[Col.RACE_NAME].iloc[0],
                    Col.START_DATE: df_race_validated[Col.START_DATE].iloc[0],
                    Col.TIME_START_HMS: df_race_validated[Col.TIME_START_HMS].iloc[0],
                    Col.SAIL_NO: s_sail_nos,
                    # For NaT to be the right type do this trick:
                    Col.TIME_ELAPSED_HMS: pd.Series([pd.NaT] * len(ids),
                              dtype="timedelta64[ns]"),  # trick to get timedelta NaTs.
                    Col.SCORING_CODE: Code.DID_NOT_COMPETE,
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
        string_cols = [col for col in [Col.RACE_NAME, Col.SHEET, Col.SAIL_NO, Col.COMMENT, Col.ID]
                       if col in df.columns]
        df[string_cols] = df[string_cols].astype("string")

        #logger.debug('df \t= \n%s', df.to_string(max_rows=14, float_format=lambda x: f"{x:.3f}")) # yapf: disable
        # logger.debug(f'df.types \t= \n{df.dtypes}')
        return df
