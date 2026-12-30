# Copyright (c) 2025-2026 Neil Temperley
# SPDX-License-Identifier: MIT
# See the LICENSE file in the project root for full license text.
# https://github.com/neiltemperley/fair-sail-racing

from __future__ import annotations

import logging
from dataclasses import dataclass
from datetime import date
from typing import TYPE_CHECKING

import pandas as pd
from fair_sail_racing.schema import (COMMENT_CHAR, Col, ColumnSpec, Confidence,
                                     Grp)
from fair_sail_racing.utils import SheetError
from openpyxl import load_workbook
from openpyxl.comments import Comment
# from openpyxl.styles import Alignment
from openpyxl.utils import get_column_letter

from ..normalisation import Normalisation
from ..specs.competitors import COMPETITORS
from ..validation.engine import run_validation
from ..validation.rules import FixRule, ValidationRule, yes_no_rule
from ..validation.validation_issues import Severity, ValidationIssues
from ..workbook import ExcelWorkbook
from .sheet import Sheet
from .yardsticks import YardsticksSheet
from fair_sail_racing.logging_setup import fixme

if TYPE_CHECKING:  # prevent circular reference
    from fair_sail_racing.series import Series

# ##############################################################
logger = logging.getLogger(__name__)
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
        self._check_one_team_column()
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
        df = self.validate_raw_data(df)
        df = self.run_raw_data_normalisation_fns(df)  # normalise
        df = self.validate_normalised_data(df)
        #
        self.issues.report()
        self.df_validated = self.process(df)
        # logger.debug('self.df_validated       \t= \n%s', self.df_validated.to_string(max_rows=14, float_format=lambda x: f"{x:.3f}")) # yapf: disable
        # logger.debug(f"self.df_validated.types\t=\n{self.df_validated.dtypes}")
        return

    def _check_one_team_column(self) -> None:
        """A boat can only be in one team, unlike divisions."""
        pattern = self.sheet_spec.columns[Col.TEAM_NAME].pattern
        names = [
            col for col in self.df_raw.columns
            if isinstance(col, str) and pattern.fullmatch(col.strip())
        ]
        if len(names) > 1:
            col_names = ", ".join(f'"{name}"' for name in names)
            raise SheetError(
                f"Only one team column is allowed but found {col_names}.\n"
                '  Put a "#" in front of the names of the others.',
                workbook_name=self.workbook_name,
                sheet_name=self.sheet_name)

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
                error_mask=lambda df: (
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
            yes_no_rule(
                Col.REGISTERED,
                report_cols=[
                    Col.ID, Col.DISPLAY_NO, Col.BOAT_NAME, Col.HELM, # Col.CREW, Col.CLUB,
                    Col.REGISTERED,
                ]),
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
            # mask = col.notna() & ~col.isin(valid_classes)
            mask = pd.Series(~col.isin(valid_classes))  # type: ignore
            if mask.any():
                # Check competitor and yardstick data is consistent.
                rules.append(
                    ValidationRule(
                        id="MISSING_YARDSTICK",
                        error_mask=lambda df: mask,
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
                error_mask=self._mask_duplicate_display_nos,
                issue=f'Beware duplicate "{Col.DISPLAY_NO}" may cause confusion in printouts.',
                report_cols=[
                    Col.ID, Col.ALIASES, Col.DISPLAY_NO, Col.BOAT_NAME, Col.HELM, Col.CREW, # Col.CLUB,
                    Col.REGISTERED
                ],
                severity=Severity.ERROR,
            ),
            ValidationRule(
                id=Col.DISPLAY_NO + " MISSING",
                error_mask=lambda df: (df[Col.DISPLAY_NO].isna()
                                       & df[Col.REGISTERED].eq(True)),
                issue=f'Missing "{Col.DISPLAY_NO}". This is needed for printouts.',
                report_cols=[
                    Col.ID, Col.ALIASES, Col.DISPLAY_NO, Col.BOAT_NAME, Col.HELM, Col.CREW, # Col.CLUB,
                    Col.REGISTERED
                ],
                severity=Severity.ERROR,
            ),
            ValidationRule(
                id=Col.ALIASES + " MISSING",
                error_mask=lambda df: ((df[Col.ALIASES] == ())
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
                error_mask=self._mask_duplicate_aliases,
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
                error_mask=lambda df: (df[Col.HANDICAP_PRE_SERIES].isna()
                                       & (df[Col.HANDICAP_CONFIDENCE_PRE_SERIES].ne(Confidence.ZERO))),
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
                error_mask=lambda df: (
                    (df[Col.HANDICAP_CONFIDENCE_PRE_SERIES].eq(Confidence.ZERO))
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

        def set_default_handicap(df: pd.DataFrame, mask: pd.Series) -> None:
            df.loc[mask, Col.HANDICAP_PRE_SERIES] = 1.0

        fixes = [
            FixRule(
                mask=lambda df: (
                    (df[Col.HANDICAP_CONFIDENCE_PRE_SERIES].eq(Confidence.ZERO))
                    & df[Col.HANDICAP_PRE_SERIES].isna()),
                apply=set_default_handicap,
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
        # Unregistered boats may not be in the last race.  Their handicap is unchanged.
        # Fill every row, so the whole column can be copied for the next series:
        df_competitors[Col.HANDICAP_POST_SERIES] = (
            df_competitors[Col.HANDICAP_POST_SERIES]
            .fillna(df_competitors[Col.HANDICAP_PRE_SERIES]))
        df_competitors[Col.VALID_COUNT] = df_competitors[Col.VALID_COUNT].fillna(0)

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

    def process(self, df: pd.DataFrame) -> pd.DataFrame:
        """Create index ready for matching to Race Sheets
        This is called after complete normalisation and validation
        so we don't need to check the data.
            """
        df = df.copy()
        fixme('Maybe check for possible incomplete line instead. See races.')
        df = df.dropna(subset=[Col.ID])

        #  Initialise SCORING_INCLUDE:
        df[Col.PARTICIPANT] = df[Col.REGISTERED]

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
        # df_validated = order_columns(df_validated, )
        return df

    @staticmethod
    def _mask_duplicate_display_nos(df_competitors: pd.DataFrame) -> pd.Series:
        """Identify registered competitors that share a display number.
        Unregistered competitors may share theirs with anyone."""
        display_nos = df_competitors[Col.DISPLAY_NO].astype("string").str.strip()
        # Leave out blanks, which have their own rule:
        display_nos = display_nos[df_competitors[Col.REGISTERED].eq(True)
                                  & display_nos.notna()]
        return (display_nos.duplicated(keep=False)
                .reindex(df_competitors.index, fill_value=False))

    def _mask_duplicate_aliases(
            self,
            df_competitors: pd.DataFrame,
    ) -> pd.Series:
        """Identify registered competitors that share an identifier.
        Unregistered competitors may share theirs with anyone."""
        alias_owners: dict[str, dict[object, int]] = {}
        is_registered = df_competitors[Col.REGISTERED].eq(True)

        for row_position, (_, row) in enumerate(df_competitors.iterrows()):
            if not is_registered.iloc[row_position]:
                continue
            competitor_id = row[Col.ID]
            aliases = row[Col.ALIASES]

            # if not isinstance(aliases, (tuple, list, set)):
            #     aliases = () if pd.isna(aliases) else (aliases,)

            for alias in (competitor_id, *aliases):
                if pd.isna(alias): # type: ignore
                    continue

                alias = str(alias).strip()
                if alias:
                    alias_owners.setdefault(alias, {})[competitor_id] = row_position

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
            for row_position in owners.values()
        }

        mask = pd.Series(
            [i in problem_rows for i in range(len(df_competitors))],
            index=df_competitors.index,
        )
        # from pprint import pformat
        # logger.debug(f'mask \t= \n{pformat(mask, width=140, sort_dicts=False)}') # yapf: disable
        return mask
