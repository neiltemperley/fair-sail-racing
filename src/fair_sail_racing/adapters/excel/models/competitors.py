from __future__ import annotations

import logging
import sys
from dataclasses import dataclass
from datetime import date
from typing import TYPE_CHECKING

import pandas as pd
from fair_sail_racing.schema import (COMMENT_CHAR, Col, ColumnSpec, Confidence,
                                     Grp)
from openpyxl import load_workbook
from openpyxl.comments import Comment
# from openpyxl.styles import Alignment
from openpyxl.utils import get_column_letter

from ..normalisation import Normalisation
from ..specs.competitors import COMPETITORS
from ..validation.engine import run_validation
from ..validation.rules import FixRule, ValidationRule
from ..validation.type_classifier import df_classify_cell_types
# from ..validation.validation import validate_ID_rules
from ..validation.validation_issues import Severity, ValidationIssues
from ..workbook import ExcelWorkbook
from .sheet import Sheet
from .yardsticks import YardsticksSheet

if TYPE_CHECKING:  # prevent circular reference
    from fair_sail_racing.series import Series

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
class CompetitorsSheet(Sheet):
    """Note: When RaceSheets are parsed any unknown competitors are appended
    to ``self.df_validated``."""
    yardsticks: YardsticksSheet | None

    def __post_init__(self):
        # NOTE: Can't simply call super().__post_init__() because
        # of extra group-related validations...
        # ==============================================================
        df = self.initialise_and_clean()
        # # --------------------------------------------------------------
        # # For diagnositcs and writeback, we use as index
        # # to Excel raw sheet:
        # self.df_raw[Col.EXCEL_ROW_NO] = self.df_raw.index + 2
        # --------------------------------------------------------------
        df = self.normalise_to_canonical_column_names(self.df_raw)
        df = Normalisation.to_canonical_group_names(
            df,
            group_col_specs=COMPETITORS.group_columns,
            workbook_name=self.workbook_name,
            sheet_name=self.sheet_name)
        df = self.validate_column_schema(df)
        # ==============================================================
        # Initialise issues after column name changes:
        self.issues = ValidationIssues(
            self.workbook_name, self.sheet_name, self.df_raw,
            self.map_raw_to_normalised_column_names(df))
        # --------------------------------------------------------------
        # Data:
        df = self.run_create_missing_optional_col_fns(df)
        df = df.replace(r"^\s*$", pd.NA, regex=True)  # tidy empty strings
        df = self.run_raw_data_validatation_fns_DEPRECATED(df)
        #
        df = self.validate_raw_data(df)
        df = self.run_raw_data_normalisation_fns(df)  # normalise
        df = self.validate_normalised_data(df)
        #
        self.issues.report()
        #
        self.df_validated = self.process(df)
        # logger.debug('self.df_validated       \t= \n%s', self.df_validated.to_string(max_rows=14, float_format=lambda x: f"{x:.3f}")) # yapf: disable
        # logger.debug(f"self.df_validated.types\t=\n{self.df_validated.dtypes}")
        return

    @classmethod
    def from_workbook(cls, wb: ExcelWorkbook,
                      yardsticks: YardsticksSheet | None,
                      ) -> CompetitorsSheet:
        df = wb.get_sheet(COMPETITORS.name)
        if df is None:
            df = pd.DataFrame()
        return cls(df,
                   wb.name,
                   sheet_name=COMPETITORS.name,
                   sheet_spec=COMPETITORS,
                   yardsticks=yardsticks)


    def validate_raw_data(self,
                                        df: pd.DataFrame) -> pd.DataFrame:
        """Basic validation of the sheet BEFORE data normalisation.
        Data is raw not normalised, e.g. "bools" are still "Yes"/"No"
        """
        # Classify the data types in each cell of a race sheet.
        # df_types = df_classify_cell_types(df, self.sheet_spec)

        # df with junk rows and columns ignored:
        df = self.df_data_rows(df)


        # ==============================================================
        # Rules on raw data. Note: e.g. "bools" are still "Yes"/"No"
        rules = [
            # --------------------------------------------------------------
            # Check for unique values:
            ValidationRule(
                id=Col.ID + " DUPLICATE",
                error_mask=lambda df: (df[Col.ID].astype("string").str.strip().
                                       duplicated(keep=False)),
                issue=f'Duplicate "{Col.ID}".',
                report_cols=[
                    Col.ID, Col.DISPLAY_NO
                    , Col.BOAT_NAME, Col.HELM, Col.CREW, # Col.CLUB,
                    Col.REGISTERED
                ],
                severity=Severity.ERROR,
            ),
            # --------------------------------------------------------------
            ValidationRule(
                id=Col.ID + " MISSING",
                error_mask=lambda df: ( # type: ignore 
                    df[Col.ID].isna()),
                issue=(f'"{Col.ID}" value missing.\n'
                       "Create a unique id, e.g. from helm and crew intials, and sail number thus - "
                       "\"NTDT-1234\"."),
                report_cols=[
                    Col.ID, Col.DISPLAY_NO, Col.BOAT_NAME, Col.HELM, Col.CREW, # Col.CLUB,
                ],
                severity=Severity.ERROR,
            ),
            # --------------------------------------------------------------
            # Must have matching entries for these columns.
            ValidationRule(
                id=Col.REGISTERED + " MISSING",
                error_mask=lambda df: (
                    df[Col.REGISTERED].isna()
                    & df[Col.ID].notna()
                ),
                issue=(f'"{Col.REGISTERED}" value missing.\n'
                "Value should be \"Yes\" or \"No\"."),
                report_cols=[
                    Col.ID, Col.DISPLAY_NO, Col.BOAT_NAME, Col.HELM, # Col.CREW, Col.CLUB,
                    Col.REGISTERED,
                ],
                severity=Severity.ERROR,
            ),
            ValidationRule(
                id=Col.REGISTERED + " UNRECOGNISED",
                error_mask=lambda df: ( #
                    df[Col.REGISTERED].notna()
                    & ~df[Col.REGISTERED]
                    .astype("string") #
                    .str.upper()
                    .isin(["YES", "NO"])), # type: ignore 
                issue=
                f'Unrecognised "{Col.REGISTERED}".\n'
                f'Value should be "Yes" or "No".',
                report_cols=[
                    Col.ID, Col.DISPLAY_NO, Col.BOAT_NAME, Col.HELM, # Col.CREW, Col.CLUB,
                    Col.REGISTERED,
                ],
                severity=Severity.ERROR,
            ),
            # Pre-Series Handicap:
            ValidationRule(
                id=Col.HANDICAP_PRE_SERIES + " MISSING",
                error_mask=lambda df: (
                    df[Col.HANDICAP_PRE_SERIES].isna() &
                    ~df[Col.HANDICAP_CONFIDENCE_PRE_SERIES].eq(Confidence.ZERO)
                ),
                issue=f'"{Col.HANDICAP_PRE_SERIES}" value missing.',
                report_cols=[
                    Col.ID, Col.DISPLAY_NO, Col.BOAT_NAME, Col.HELM, # Col.CREW, Col.CLUB,
                    Col.HANDICAP_PRE_SERIES, Col.HANDICAP_CONFIDENCE_PRE_SERIES,
                ],
                severity=Severity.ERROR,
            ),
            ValidationRule(
                id=Col.HANDICAP_CONFIDENCE_PRE_SERIES + " MISSING",
                error_mask=lambda df: (
                    df[Col.HANDICAP_CONFIDENCE_PRE_SERIES].isna() &
                    df[Col.HANDICAP_PRE_SERIES].notna()
                ),
                issue=f'"{Col.HANDICAP_CONFIDENCE_PRE_SERIES}" value missing.',
                report_cols=[
                    Col.ID, Col.DISPLAY_NO, Col.BOAT_NAME, Col.HELM, # Col.CREW, Col.CLUB,
                    Col.HANDICAP_PRE_SERIES, Col.HANDICAP_CONFIDENCE_PRE_SERIES,
                ],
                severity=Severity.ERROR,
            ),
            # --------------------------------------------------------------
        ] # yapf: disable
        return run_validation(self, df, rules)


    def validate_normalised_data(self, df: pd.DataFrame) -> pd.DataFrame:
        """Use validation engine to report data problems to the user.
        e.g. bools are True/False not raw data "Yes"/"No"
        e.g. Col.ALIASES are a tuple of strings not a raw string.
        :returns: 

        """
        df_validated = df.copy()
        rules = []

        if self.yardsticks:
            # Cross-check against valid CLASS in yardsticks sheet:
            col = df_validated[Col.CLASS]
            valid_classes = set(self.yardsticks.df_validated[Col.CLASS])
            # mask = col.notna() & ~col.isin(valid_classes) # type: ignore
            mask = pd.Series(~col.isin(valid_classes))  # type: ignore
            if mask.any():
                # Check competitor and yardstick data is consistent.
                rules.append(
                    ValidationRule(
                        id="MISSING_YARDSTICK",
                        error_mask=lambda df: mask,  # pyright: ignore 
                        issue=
                        f'No yardstick found matching "{Col.CLASS}"\nin sheet "{self.yardsticks.sheet_name}".',
                        report_cols=[Col.CLASS, Col.DISPLAY_NO, Col.BOAT_NAME],
                        severity=Severity.ERROR,
                    ))

        # Rules after normalisation, e.g. bools are True/False not "Yes"/"No"
        rules.extend([
            # Check duplicate DISPLAY_NO amoung registered competitors:
            ValidationRule(
                id=Col.DISPLAY_NO + " DUPLICATE",
                error_mask=lambda df: (df[Col.DISPLAY_NO].astype("string").str.strip().
                                       duplicated(keep=False)
                                       & df[Col.REGISTERED].eq(True)
                                       ),
                issue=f'Beware duplicate "{Col.DISPLAY_NO}" may cause confusion in printouts.',
                report_cols=[
                    Col.ID, Col.ALIASES, Col.DISPLAY_NO, Col.BOAT_NAME, Col.HELM, Col.CREW, # Col.CLUB,
                    Col.REGISTERED
                ],
                severity=Severity.ERROR,
            ),
            ValidationRule(
                id=Col.DISPLAY_NO + " MISSING",
                error_mask=lambda df: (df[Col.DISPLAY_NO].astype("string").str.strip().
                                       duplicated(keep=False)
                                       & df[Col.REGISTERED].eq(True)
                                       ),
                issue=f'Missing "{Col.DISPLAY_NO}". This is needed for printouts.',
                report_cols=[
                    Col.ID, Col.ALIASES, Col.DISPLAY_NO, Col.BOAT_NAME, Col.HELM, Col.CREW, # Col.CLUB,
                    Col.REGISTERED
                ],
                severity=Severity.ERROR,
            ),
            ValidationRule(
                id=Col.ALIASES + " MISSING",
                error_mask=lambda df: (
                    (df[Col.ALIASES] == ())
                    & df[Col.REGISTERED].eq(True)),
                issue=(f'"{Col.ALIASES}" value missing.\n'
                'Must have at least one valid alias per registered competitor. '
                'One alias must match the competitor\'s sail/bow/etc number used in race sheets.'),
                report_cols=[
                    Col.ID, Col.ALIASES, Col.DISPLAY_NO, Col.BOAT_NAME, Col.HELM, # Col.CREW, Col.CLUB,
                    Col.REGISTERED
                ],
                severity=Severity.ERROR,
            ),
            ValidationRule(
                id=Col.ALIASES + " DUPLICATE",
                error_mask=lambda df: (
                    self.mask_duplicate_aliases(df)
                    & df[Col.REGISTERED].eq(True)),
                issue=(f'Duplicate "{Col.ALIASES}" found.\n'),
                report_cols=[
                    Col.ID, Col.ALIASES, Col.DISPLAY_NO, Col.BOAT_NAME, Col.HELM, # Col.CREW, Col.CLUB,
                    Col.REGISTERED
                ],
                severity=Severity.ERROR,
            ),
            ValidationRule(
                id=Col.HANDICAP_CONFIDENCE_PRE_SERIES + " MISSING",
                error_mask=lambda df: pd.Series(df[
                    Col.HANDICAP_CONFIDENCE_PRE_SERIES].isna()),
                issue=f'Missing "{Col.HANDICAP_CONFIDENCE_PRE_SERIES}". '
                f'If "{Col.HANDICAP_PRE_SERIES}" is unknown:\n'
                f'set "{Col.HANDICAP_PRE_SERIES}" = \'1.0\' and "{Col.HANDICAP_PRE_SERIES}" = \'Zero\'.',
                report_cols=[
                    Col.ID, Col.DISPLAY_NO, Col.BOAT_NAME, Col.HANDICAP_PRE_SERIES,
                    Col.HANDICAP_CONFIDENCE_PRE_SERIES
                ],
                severity=Severity.ERROR,
            ),
            ValidationRule(
                id=Col.HANDICAP_PRE_SERIES + " MISSING",
                error_mask=lambda df:
                (df[Col.HANDICAP_PRE_SERIES].isna() &
                 (df[Col.HANDICAP_CONFIDENCE_PRE_SERIES] != Confidence.ZERO)),
                issue=f'Missing "{Col.HANDICAP_PRE_SERIES}".\n'
                f'This is your confidence in the validity of "{Col.HANDICAP_PRE_SERIES}".\n'
                'If boat is unknown:\n'
                f'set "{Col.HANDICAP_PRE_SERIES}" = \'1.0\' and "{Col.HANDICAP_PRE_SERIES}" = \'Zero\'.',
                report_cols=[
                    Col.ID, Col.DISPLAY_NO, Col.BOAT_NAME, Col.HANDICAP_PRE_SERIES,
                    Col.HANDICAP_CONFIDENCE_PRE_SERIES
                ],
                severity=Severity.ERROR,
            ),
            ValidationRule(
                id=Confidence.ZERO,
                error_mask=lambda df:
                ((df[Col.HANDICAP_CONFIDENCE_PRE_SERIES] == Confidence.ZERO)
                 & df[Col.HANDICAP_PRE_SERIES].notna()
                 & (df[Col.HANDICAP_PRE_SERIES] != 1.0)),
                issue=
                f'"{Confidence.ZERO}" requires a blank "{Col.HANDICAP_PRE_SERIES}" or = 1.0!',
                report_cols=[
                    Col.ID, Col.DISPLAY_NO, Col.BOAT_NAME, Col.HANDICAP_PRE_SERIES,
                    Col.HANDICAP_CONFIDENCE_PRE_SERIES
                ],
                severity=Severity.ERROR,
            ),
            ValidationRule(
                id="SUSPICIOUS_HIGH_HANDICAP",
                error_mask=lambda df: df[Col.HANDICAP_PRE_SERIES] > 1.2,
                issue="Unusually high handicap value.",
                report_cols=[
                    Col.ID, Col.DISPLAY_NO, Col.BOAT_NAME, Col.HANDICAP_PRE_SERIES
                ],
                severity=Severity.WARNING,
            ),

            # Sheet-level validation rule.
            ValidationRule(
                id="NO_REGISTERED_COMPETITORS",
                # Single bool indicates for whole sheet, True if no registered competitors:
                error_mask=lambda df: not df[Col.REGISTERED].any(
                ),  # type: ignore 
                issue=
                f'No Competitors indicated as registered for this event in column "{Col.REGISTERED.value}"!\n'
                f'  Put a "Yes" in column "{Col.REGISTERED.value}" for every boat competing in this event.',
                report_cols=[],
                severity=Severity.
                ERROR,  # program will crash later if we proceed.
            ),
        ])

        fixes = [
            FixRule(
                mask=lambda df: (
                    (df[Col.HANDICAP_CONFIDENCE_PRE_SERIES] == Confidence.ZERO)
                    & df[Col.HANDICAP_PRE_SERIES].isna()),
                # Trick to set a value using lambda:
                apply=lambda df, mask: df.loc[mask, Col.HANDICAP_PRE_SERIES
                                              ].__setitem__(slice(None), 1.0),
                message=
                f'{Col.HANDICAP_PRE_SERIES} set to 1.0 for ZERO confidence.',
            ),
        ]

        # self.validate_pre_series_handicap_confidences()

        return run_validation(self, df_validated, rules, fixes)

    @staticmethod
    def update_workbook(
        series: "Series",
        write_back: bool = True,
        is_create_new_write_back_file: bool = False,
    ) -> None:
        """
        Write Post-Series Handicap back to workbook sheet "Competitors.
        TODO Only keeps essential columns to avoid bloating the sheet.

        Args:
            write_back: If True, update the workbook. If False, do nothing.
        """
        if not write_back or not series.competitors:
            return
        # ==============================================================
        df_competitors = series.competitor_data.df
        excel_last_col_index = len(series.competitors.df_raw.columns) + 1
        df_races = series.race_results.handicap.df_for_analysis
        # --------------------------------------------------------------
        last_date = df_races[Col.START_DATE].max().strftime("%Y-%m-%d")
        last_race_no = df_races[Col.RACE_NO].max()
        # ==============================================================
        WRITE_BACK_COLSPECS: dict[Col, ColumnSpec] = {
            Col.HANDICAP_PRE_SERIES:
            ColumnSpec(Grp.COMPETITOR,
                       f"{COMMENT_CHAR} {Col.HANDICAP_PRE_SERIES} {last_date}",
                       kind="float",
                       fmt="0.000",
                       description=(f"Date: {date.today().isoformat()}\n"
                                    "Value used at the beginning of this series.\n\n"
                                    "This can form a useful historical reference when selecting handicaps for the next series.\n\n"
                                    f"{series.event.description}")),
            Col.HANDICAP_CONFIDENCE_PRE_SERIES:
            ColumnSpec(Grp.COMPETITOR,
                       f"{COMMENT_CHAR} {Col.HANDICAP_CONFIDENCE_PRE_SERIES} {last_date}",
                       kind="string",
                       fmt="@", # Excel string.
                       description=(f"Date: {date.today().isoformat()}\n"
                                    "Values used at the beginning of this series.\n\n"
                                    "This can form a useful historical reference when selecting handicaps for the next series.\n\n"
                                    f"{series.event.description}")),
            Col.HANDICAP_POST_SERIES:
            ColumnSpec(Grp.COMPETITOR,
                       f"{COMMENT_CHAR} {Col.HANDICAP_POST_SERIES} {last_date}",
                       kind="float",
                       fmt="0.000",
                       description=(f"Date: {date.today().isoformat()}\n"
                                    "Calculated value at end of this series.\n\n"
                                    f"Use these values as input \"{Col.HANDICAP_PRE_SERIES}\" for the next (future) series. "
                                    "Also, for those with valid handicaps, consider setting "
                                    f"each corresponding \"{Col.HANDICAP_CONFIDENCE_PRE_SERIES}\" = \"{Confidence.HIGH}\".\n\n"
                                    f"{series.event.description}")),
            Col.VALID_COUNT:
            ColumnSpec(Grp.COMPETITOR, f"{COMMENT_CHAR} Valid Race Count {last_date}",
                       kind="int",
                       fmt="0",
                       description=(f"Date: {date.today().isoformat()}\n"
                                    f"Number of races with valid finishing times that contributed to the \"{Col.HANDICAP_POST_SERIES}\".\n\n"
                                    "A higher number warrants a higer confidence in the result when applying it to the next series.\n\n"
                                    f"This is an indicator of the pedigree and quality of the \"{Col.HANDICAP_POST_SERIES}\"."
                                    "For high quality handicaps consider setting setting "
                                    f"each corresponding \"{Col.HANDICAP_CONFIDENCE_PRE_SERIES}\" = \"{Confidence.HIGH}\" for the next series.\n\n"
                                    f"{series.event.description}")),
        } # yapf: disable

        # ==============================================================
        # Make a df with post series competitor data of interest:
        df_post_series = df_races.loc[
            df_races[Col.RACE_NO] == last_race_no,
            [Col.ID, Col.HANDICAP_POST_SERIES, Col.VALID_COUNT],
        ]
        #logger.debug('df_post_series \t= \n%s', df_post_series.to_string(max_rows=14, float_format=lambda x: f"{x:.3f}")) # yapf: disable

        # Extend df_competitors with extra data we want to add to the spreadsheet.
        df_competitors = df_competitors.merge(
            df_post_series[[Col.ID, Col.HANDICAP_POST_SERIES, Col.VALID_COUNT]],
            on=Col.ID,
            how="left",
            validate="one_to_one",
        )

        # logger.debug('df_races       \t= \n%s', df_races .to_string(max_rows=16, float_format=lambda x: f"{x:.3f}")) # yapf: disable
        # logger.debug('df_competitors \t= \n%s', df_competitors.to_string(max_rows=14, float_format=lambda x: f"{x:.3f}")) # yapf: disable

        # ++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++
        def write_excel_column_header(excel_col_index: int, heading: str, comment: str):
            """Helper to write an Excel column with description.
            :param excel_col_index: 
            :param heading: 
            :param comment: 
            """
            excel_col_letter = get_column_letter(excel_col_index)
            cell = ws[f"{excel_col_letter}1"]
            cell.value = heading
            cell.comment = Comment(comment, author="FairSailRacing")
            cell.alignment = cell.alignment.copy(wrap_text=True)
            return

        def write_excel_column_data(row, column: str, excel_col_index: int, excel_fmt: str = ""):
            """Helper to write an Excel column with description.
            :param excel_col_index: 
            """
            excel_row = row[Col.EXCEL_ROW_NO]
            excel_col_letter = get_column_letter(excel_col_index)
            if bool(pd.isna(excel_row)):
                # Skip Unknown competitors with no entry in original sheet.
                return
            assert not bool(pd.isna(excel_row)), "Must have a valid row number for Excel!"
            value = row[column]
            cell = ws[f"{excel_col_letter}{excel_row}"]
            cell.value = value
            cell.number_format = excel_fmt # e.g. "0.000"
            return

        def write_excel_column(df: pd.DataFrame, column: str, excel_col_index: int, heading: str, comment: str, excel_fmt: str = ""):
            write_excel_column_header(excel_col_index, heading, comment)
            for _, row in df.iterrows():
                write_excel_column_data(row, column, excel_col_index, excel_fmt=excel_fmt)
        # ++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++

        # ==============================================================
        wb = load_workbook(series.race_series_workbook)
        ws = wb[COMPETITORS.name]
        #  Start appending columns from list:
        columns: list[Col]   = [Col.HANDICAP_PRE_SERIES, Col.HANDICAP_CONFIDENCE_PRE_SERIES,
                                Col.HANDICAP_POST_SERIES, Col.VALID_COUNT]
        for col in columns:
            if col in WRITE_BACK_COLSPECS.keys():
                write_excel_column(df_competitors, col, excel_last_col_index,
                                   WRITE_BACK_COLSPECS[col].display_name,
                                   WRITE_BACK_COLSPECS[col].description, # type: ignore 
                                   WRITE_BACK_COLSPECS[col].fmt)         # type: ignore
                excel_last_col_index += 1
            else:
                raise ValueError(f'Missing ColumSpec for column  = {col!r}')

        # ==============================================================
        original_file = series.race_series_workbook
        # Determine next available filename
        folder = original_file.parent
        stem = original_file.stem  # "SeriesWorkbook"
        ext = original_file.suffix  # ".xlsx"

        new_file = original_file
        if is_create_new_write_back_file:
            i = 1
            while True:
                new_file = folder / f"{stem}_{i:02d}{ext}"
                if not new_file.exists():
                    break
                i += 1

        # Save workbook to new file
        wb.save(new_file)
        logger.info(f"\n❗ Post Series Handicaps have been written back to the \"{COMPETITORS.name}\" "
        f"sheet of workbook \"{new_file}\".\n"
        "These values can be used as Pre-Series Handicaps for your next event.\n"
        f"❗ Reload \"{new_file}\" to see the changes!")
        return

    # def validate_ID_DEPRECATED(self, df_validated: pd.DataFrame) -> pd.DataFrame:
    #     """Must be done AFTER ID is created.
    #     :returns: N/A
    #     """
    #     logger.warning('FIXME: Check needed!')
    #     rules = validate_ID_rules()
    #     return run_validation(self, df_validated, rules)

    def process(self, df: pd.DataFrame) -> pd.DataFrame:
        """Create index ready for matching to Race Sheets
        This is called after complete normalisation and validation
        so we don't need to check the data.
            """
        df = df.copy()
        # We'll use this to write back Post-Series Handicap to each competitor:
        df[Col.EXCEL_ROW_NO] = range(2, 2 + len(df))
        # Remove rows with missing ID:
        logger.warning('FIXME: Maybe check for possible incomplete line instead. See races.')
        df = df.dropna(subset=[Col.ID])
        # logger.warning('FIXME: CHECK THIS IS OK. Who checks for missing or duplicate IDs!!!!!')
        # df[Col.ID] = df[Col.ID]
        #logger.debug('df \t= \n%s', df.to_string(max_rows=14, float_format=lambda x: f"{x:.3f}")) # yapf: disable

        # self.validate_ID_DEPRECATED(df)  # double check!

        #  Initialise SCORING_INCLUDE:
        df[Col.PARTICIPANT] = df[Col.REGISTERED]

        # Tidy:
        # col = df.pop(Col.YARDSTICK)
        # col_no = df.columns.get_loc(Col.CLASS)
        # df.insert(col_no + 1, Col.YARDSTICK, col)  # type: ignore

        # Set some types:
        string_cols = [
            Col.ID, Col.DISPLAY_NO, Col.BOAT_NAME,
            Col.CLASS, Col.HELM, Col.CREW, Col.CLUB,
            Col.TEAM_NAME,
            Col.HANDICAP_CONFIDENCE_PRE_SERIES,
            Col.COMMENT,
        ] # yapf: disable
        cols = [col for col in string_cols if col in df.columns]
        df[cols] = df[cols].astype("string")

        # logger.warning('FIXME: TODO: Put cols in preferred order.')
        # df_validated = order_columns(df_validated, )
        return df

    def mask_duplicate_aliases(
            self,
            df_competitors: pd.DataFrame,
    ) -> pd.Series:
        """Identify duplicate competitor identifiers."""
        alias_owners: dict[str, dict[object, tuple[bool, int]]] = {}

        for row_position, (_, row) in enumerate(df_competitors.iterrows()):
            competitor_id = row[Col.ID]
            is_registered = row[Col.REGISTERED]
            aliases = row[Col.ALIASES]

            # if not isinstance(aliases, (tuple, list, set)):
            #     aliases = () if pd.isna(aliases) else (aliases,)

            for alias in (competitor_id, *aliases):
                if pd.isna(alias): # type: ignore
                    continue

                alias = str(alias).strip()
                if alias:
                    alias_owners.setdefault(alias, {})[competitor_id] = ( # type: ignore 
                        is_registered,
                        row_position,
                    )

        # Identify conflicting identifiers.
        conflicts = {
            alias: owners
            for alias, owners in alias_owners.items()
            if len(owners) > 1
        }

        # Mark every row involved in a conflict.
        problem_rows = {
            row_position
            for owners in conflicts.values()
            for _, (_, row_position) in owners.items()
        }

        mask = pd.Series(
            [i in problem_rows for i in range(len(df_competitors))],
            index=df_competitors.index,
        )
        # from pprint import pformat
        # logger.debug(f'mask \t= \n{pformat(mask, width=140, sort_dicts=False)}') # yapf: disable
        return mask
