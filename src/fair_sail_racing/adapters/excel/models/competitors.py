from __future__ import annotations

import logging
import sys
from dataclasses import dataclass
from datetime import date
from typing import TYPE_CHECKING

import pandas as pd
from fair_sail_racing.schema import (COMMENT_CHAR, UNKNOWN_CLASS,
                                     YARDSTICK_REFERENCE, Col, ColumnSpec,
                                     Confidence, Grp, canonical)
from fair_sail_racing.utils import create_unique_id
from openpyxl import load_workbook
from openpyxl.comments import Comment
# from openpyxl.styles import Alignment
from openpyxl.utils import get_column_letter

from ..normalisation import Normalisation
from ..specs.competitors import COMPETITORS
from ..validation.engine import run_validation
from ..validation.rules import FixRule, ValidationRule
from ..validation.type_classifier import df_classify_cell_types
from ..validation.validation import validate_ID_rules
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
        # of extra group related validations...
        # --------------------------------------------------------------
        # For diagnositcs and writeback, we can use as a default index
        # to Excel raw sheet if required.
        self.df_raw[Col.EXCEL_ROW_NO] = self.df_raw.index + 2
        # --------------------------------------------------------------
        df = self.normalise_to_canonical_column_names(self.df_raw)
        df = Normalisation.to_canonical_group_names(
            df,
            group_col_specs=COMPETITORS.group_columns,
            workbook_name=self.workbook_name,
            sheet_name=self.sheet_name)
        df = self.validate_column_schema(df)
        # Do this after column name changes:
        self.issues = ValidationIssues(
            self.workbook_name, self.sheet_name, self.df_raw,
            self.map_raw_to_normalised_column_names(df))
        # --------------------------------------------------------------
        # Data:
        df = self.add_extra_columns(df)
        df = df.replace(r"^\s*$", pd.NA, regex=True)  # tidy empty strings
        df = self.run_data_validatation_fns_DEPRECATED(df)
        #
        df = self.validate_raw_column_data(df)
        # Run after raw validation:
        df = self.run_raw_data_normalisation_fns(df)
        logger.warning('FIXME: Maybe move elsewhere... competitor data.')
        map, df_issues = self.build_id_alias_map(df)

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
                      yardsticks: YardsticksSheet | None) -> CompetitorsSheet:
        df = wb.get_sheet(COMPETITORS.name)
        if df is None:
            df = pd.DataFrame()
        return cls(df,
                   wb.name,
                   sheet_name=COMPETITORS.name,
                   sheet_spec=COMPETITORS,
                   yardsticks=yardsticks)


    def mask_duplicate_aliases(
            self,
            df_competitors: pd.DataFrame,
    ) -> pd.Series:
        """Identify duplicate competitor identifiers and build a lookup map."""

        # Map identifiers to their owning competitors.
        # Value: identifier -> competitor ID -> (is_registered, row_position)
        alias_owners: dict[str, dict[object, tuple[bool, int]]] = {}

        for row_position, (_, row) in enumerate(df_competitors.iterrows()):
            competitor_id = row[Col.COMPETITOR_ID]
            is_registered = row[Col.REGISTERED]
            excel_row_no = row[Col.EXCEL_ROW_NO]
            aliases = row[Col.ALIASES]

            # if not isinstance(aliases, (tuple, list, set)):
            #     aliases = () if pd.isna(aliases) else (aliases,)

            for alias in (competitor_id, *aliases):
                if pd.isna(alias):
                    continue

                alias = str(alias).strip()
                if alias:
                    alias_owners.setdefault(alias, {})[competitor_id] = (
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
        from pprint import pformat
        logger.debug(f'mask \t= \n{pformat(mask, width=140, sort_dicts=False)}') # yapf: disable
        return mask


    def mask_invalid_aliasesXX(
        self,
        df_competitors: pd.DataFrame,
    ) -> tuple[dict[str, object], pd.DataFrame]:
        """Validate competitor IDs and aliases and build a lookup map.
        Note: Registered Competitors should have aliases.
        """

        # Map identifiers to their owning competitors.
        # Value: competitor ID -> (is_registered, excel_row_no)
        identifier_owners: dict[str, dict[object, tuple[bool, int]]] = {}
        logger.debug('df_competitors \t= \n%s', df_competitors.to_string(max_rows=14, float_format=lambda x: f"{x:.3f}")) # yapf: disable
        for _, row in df_competitors.iterrows():
            competitor_id = row[Col.COMPETITOR_ID]
            is_registered = row[Col.REGISTERED]
            # excel_row_no = row[Col.EXCEL_ROW_NO]
            aliases = row[Col.ALIASES]
            for identifier in (competitor_id, *aliases):
                identifier = str(identifier).strip()
                if identifier:
                    identifier_owners.setdefault(identifier, {})[competitor_id] = (
                        is_registered,
                        excel_row_no,
                    )



        # Identify conflicting identifiers.
        conflicts = {
            identifier: owners
            for identifier, owners in identifier_owners.items()
            if len(owners) > 1
        }
        return

    def build_id_alias_map(
        self,
        df_competitors: pd.DataFrame,
        ) -> tuple[dict[str, object], pd.DataFrame]:
        """Validate competitor IDs and aliases and build a lookup map.
        Note: Registered Competitors should have aliases.
        """

        # Map identifiers to their owning competitors.
        # Value: competitor ID -> (is_registered, excel_row_no)
        identifier_owners: dict[str, dict[object, tuple[bool, int]]] = {}
        issue_records: list[dict] = []
        logger.debug('df_competitors \t= \n%s', df_competitors.to_string(max_rows=14, float_format=lambda x: f"{x:.3f}")) # yapf: disable
        for _, row in df_competitors.iterrows():
            competitor_id = row[Col.COMPETITOR_ID]
            is_registered = row[Col.REGISTERED]
            excel_row_no = row[Col.EXCEL_ROW_NO]
            aliases = row[Col.ALIASES]
            for identifier in (competitor_id, *aliases):
                identifier = str(identifier).strip()
                if identifier:
                    identifier_owners.setdefault(identifier, {})[competitor_id] = (
                        is_registered,
                        excel_row_no,
                    )



        # Identify conflicting identifiers.
        conflicts = {
            identifier: owners
            for identifier, owners in identifier_owners.items()
            if len(owners) > 1
        }

        # Build lookup map, excluding ambiguous identifiers.
        identifier_to_id = {
            identifier: next(iter(owners))
            for identifier, owners in identifier_owners.items()
            if len(owners) == 1
        }

        # Build validation report.
        issue_records: list[dict] = []

        for identifier, owners in conflicts.items():
            severity = (
                Severity.ERROR
                if all(is_registered for is_registered, _ in owners.values())
                else Severity.WARNING
            )

            competitors = ", ".join(str(competitor_id) for competitor_id in owners)

            for competitor_id, (_, excel_row_no) in owners.items():
                issue_records.append(
                    {
                        Col.EXCEL_ROW_NO: excel_row_no,
                        Col.COMPETITOR_ID: competitor_id,
                        Col.ALIASES: identifier,
                        Col.ISSUE: (
                            f"Identifier {identifier!r} is shared by competitors: "
                            f"{competitors}."
                        ),
                        Col.SEVERITY: severity,
                    }
                )

        df_issues = pd.DataFrame(
            issue_records,
            columns=[
                Col.EXCEL_ROW_NO,
                Col.COMPETITOR_ID,
                Col.ALIASES,
                Col.ISSUE,
                Col.SEVERITY,
            ],
        )
        logger.debug('df_issues \t= \n%s', df_issues.to_string(max_rows=14, float_format=lambda x: f"{x:.3f}")) # yapf: disable
        # from pprint import pformat
        # logger.debug(f'identifier_to_id \t= \n{pformat(identifier_to_id, width=140, sort_dicts=False)}') # yapf: disable
        return identifier_to_id, df_issues



    def update_participants(
        self,
        df_competitors: pd.DataFrame,
        known_unregistered_ids: list[str],
    ) -> pd.DataFrame:
        """Update competitors to indicate unregistered boats that participated.
        :param known_unregistered_ids: IDs of known, unregistered participants.
        :returns: N/A
        """
        # logger.debug('df_competitors \t= \n%s', df_competitors.to_string(max_rows=14, float_format=lambda x: f"{x:.3f}")) # yapf: disable
        mask_ids = df_competitors[Col.ID].isin(known_unregistered_ids)
        df_competitors.loc[mask_ids, Col.PARTICIPANT] = True
        # logger.debug('New participants: self.df_validated.loc[mask_ids] \t= \n%s', self.df_validated.loc[mask_ids].to_string(max_rows=14, float_format=lambda x: f"{x:.3f}")) # yapf: disable
        return df_competitors

    def add_competitors(
        self,
        df_races: pd.DataFrame,
        df_competitors: pd.DataFrame,
        unknown_ids: list[str],
    ) -> pd.DataFrame:
        """Add new unknown competitors found in race(s) to the
        competitors list.

        Append newly discovered competitors to ``self.df_validated``.
        We do this if we find an unknown boat in a race.

        :param unknown_ids: IDs of unknown participants.
        :returns: N/A
        """
        # logger.debug(f'Participated but unknown, i.e.  without competitor entries: unknown_ids \t= \n{unknown_ids}') # yapf: disable

        ids = sorted(unknown_ids)
        df_sail_nos = (
            df_races.loc[
                df_races[Col.ID].isin(ids),
                [Col.ID, Col.SAIL_NO],
            ]
            .drop_duplicates()
        )
        # Ideally this should be one sail number per ID.
        if df_sail_nos[Col.ID].duplicated().any():
            raise ValueError("A newly discovered competitor has multiple sail numbers.")

        # logger.debug('df_sail_nos \t= \n%s', df_sail_nos.to_string(max_rows=14, float_format=lambda x: f"{x:.3f}")) # yapf: disable
        s_sail_nos = (df_sail_nos.set_index(Col.ID)[Col.SAIL_NO].reindex(ids))

        logger.warning('FIXME: Fix Aliases, ID, etc.')
        next_excel_row = df_competitors[Col.EXCEL_ROW_NO].max() + 1
        df_new_competitors = pd.DataFrame(
            {
                Col.ID: ids,
                Col.COMPETITOR_ID: ids,
                # Empty tuple per competitor:
                Col.ALIASES: pd.Series([()] * len(ids), dtype=object),
                Col.CLASS: UNKNOWN_CLASS,
                Col.DISPLAY_NO: s_sail_nos.astype(str).values,
                Col.SAIL_NO: s_sail_nos.astype(str).values,
                Col.BOAT_NAME: "[Unknown CHECK YOUR DATA!]",
                Col.HELM: "[Unknown CHECK YOUR DATA!]",
                Col.CREW: "[Unknown CHECK YOUR DATA!]",
                Col.CLUB: "[Unknown CHECK YOUR DATA!]",
                # Col.YARDSTICK: np.nan,
                Col.HANDICAP_PRE_SERIES: pd.Series([1.000] * len(ids), dtype=float),
                Col.HANDICAP_CONFIDENCE_PRE_SERIES: Confidence.ZERO,
                Col.REGISTERED: False,
                Col.PARTICIPANT: True,
                Col.COMMENT: "New competitor added based on race participation!",
                Col.EXCEL_ROW_NO: pd.NA, # indice not sourced from spreadsheet.
                # Col.EXCEL_ROW_NO: range(
                #     next_excel_row,
                #     next_excel_row + len(ids),
                # ),
            },
        )  # yapf: disable

        df_competitors = (
            pd.concat(
                [df_competitors, df_new_competitors],
                ignore_index=True,)
            .drop_duplicates())
        # logger.debug("New competitors added! df_new_competitors =\n%s", df_new_competitors.to_string(max_rows=14, float_format=lambda x: f"{x:.3f}",),) # yapf: disable
        return df_competitors


    def validate_raw_column_data(self,
                                        df: pd.DataFrame) -> pd.DataFrame:
        """Basic validation of the sheet BEFORE normalisation.
        e.g. check SAIL_NO data is correct for ID creation.
        """
        # Classify the data types in each cell of a race sheet.
        df_types = df_classify_cell_types(df, self.sheet_spec)

        # df with junk rows and columns ignored:
        df = self.df_data_rows(df)


        # ==============================================================
        rules = [
            # --------------------------------------------------------------
            # Basic check because unique ID is built on SAIL_NO:
            ValidationRule(
                id=Col.SAIL_NO + " DUPLICATE",
                error_mask=lambda df: (df[Col.SAIL_NO].astype(str).str.strip().
                                       duplicated(keep=False)),
                issue=f'Duplicate "{Col.SAIL_NO}".',
                report_cols=[
                    Col.SAIL_NO, Col.BOAT_NAME, Col.HELM, Col.CREW, Col.CLUB,
                    Col.REGISTERED
                ],
                severity=Severity.ERROR,
            ),
            ValidationRule(
                id=Col.SAIL_NO + " MISSING",
                error_mask=lambda df: (pd.Series(df[Col.SAIL_NO].isna())),
                issue=f'Missing "{Col.SAIL_NO}".',
                report_cols=[
                    Col.SAIL_NO, Col.BOAT_NAME, Col.HELM, Col.CREW, Col.CLUB,
                    Col.REGISTERED
                ],
                severity=Severity.ERROR,
            ),
            # --------------------------------------------------------------
            ValidationRule(
                id=Col.COMPETITOR_ID + " MISSING",
                error_mask=lambda df: ( # type: ignore 
                    df[Col.COMPETITOR_ID].isna()),
                issue=f'"{Col.COMPETITOR_ID}" value missing.',
                report_cols=[
                    Col.SAIL_NO, Col.BOAT_NAME, Col.HELM, # Col.CREW, Col.CLUB,
                    Col.COMPETITOR_ID,
                ],
                severity=Severity.ERROR,
            ),
            # --------------------------------------------------------------
            # Must have matching entries for these columns.
            ValidationRule(
                id=Col.REGISTERED + " MISSING",
                error_mask=lambda df: (
                    df[Col.REGISTERED].isna() &
                    df[Col.SAIL_NO].notna()
                ),
                issue=f'"{Col.REGISTERED}" value missing.',
                report_cols=[
                    Col.SAIL_NO, Col.BOAT_NAME, Col.HELM, # Col.CREW, Col.CLUB,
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
                    Col.SAIL_NO, Col.BOAT_NAME, Col.HELM, # Col.CREW, Col.CLUB,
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
                    Col.SAIL_NO, Col.BOAT_NAME, Col.HELM, # Col.CREW, Col.CLUB,
                    Col.HANDICAP_PRE_SERIES, Col.HANDICAP_CONFIDENCE_PRE_SERIES,
                ],
                severity=Severity.ERROR,
            ),
            # --------------------------------------------------------------
        ] # yapf: disable
        return run_validation(self, df, rules)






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

    def validate_normalised_data(self, df: pd.DataFrame) -> pd.DataFrame:
        """Use validation engine to report data problems to the user.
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
                        report_cols=[Col.CLASS, Col.SAIL_NO, Col.BOAT_NAME],
                        severity=Severity.ERROR,
                    ))

        rules.extend([
            ValidationRule(
                id=Col.ALIASES + " MISSING",
                error_mask=lambda df: (
                    (df[Col.ALIASES] == ()) &
                    df[Col.REGISTERED].eq(True)),
                issue=(f'"{Col.ALIASES}" value missing.\n'
                'Must have at least one valid alias per registered competitor. '
                'Alias must match the competitor\'s sail/bow/etc number used in race sheets.'),
                report_cols=[
                    Col.COMPETITOR_ID, Col.SAIL_NO, Col.BOAT_NAME, Col.HELM, # Col.CREW, Col.CLUB,
                ],
                severity=Severity.ERROR,
            ),
            ValidationRule(
                id=Col.ALIASES + " DUPLICATE",
                error_mask=lambda df: (
                    self.mask_duplicate_aliases(df)),
                issue=(f'Duplicate "{Col.ALIASES}" found.\n'),
                report_cols=[
                    Col.COMPETITOR_ID, Col.SAIL_NO, Col.BOAT_NAME, Col.HELM, Col.ALIASES, # Col.CREW, Col.CLUB,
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
                    Col.SAIL_NO, Col.BOAT_NAME, Col.HANDICAP_PRE_SERIES,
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
                    Col.SAIL_NO, Col.BOAT_NAME, Col.HANDICAP_PRE_SERIES,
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
                    Col.SAIL_NO, Col.BOAT_NAME, Col.HANDICAP_PRE_SERIES,
                    Col.HANDICAP_CONFIDENCE_PRE_SERIES
                ],
                severity=Severity.ERROR,
            ),
            ValidationRule(
                id="SUSPICIOUS_HIGH_HANDICAP",
                error_mask=lambda df: df[Col.HANDICAP_PRE_SERIES] > 1.2,
                issue="Unusually high handicap value.",
                report_cols=[
                    Col.SAIL_NO, Col.BOAT_NAME, Col.HANDICAP_PRE_SERIES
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

    def validate_ID(self, df_validated: pd.DataFrame) -> pd.DataFrame:
        """Must be done AFTER ID is created.
        This step should always succeed because Col.SAIL_NO is valid.
        :returns: N/A
        """
        rules = validate_ID_rules()
        return run_validation(self, df_validated, rules)

    def process(self, df: pd.DataFrame) -> pd.DataFrame:
        """Create index ready for matching to Race Sheets
        This is called after complete normalisation and validation
        so we don't need to check the data.
            """
        df = df.copy()
        # We'll use this to write back Post-Series Handicap to each competitor:
        df[Col.EXCEL_ROW_NO] = range(2, 2 + len(df))
        # Remove rows with missing Sail No
        df = df.dropna(subset=[Col.SAIL_NO])
        df = create_unique_id(df,
                              workbook_name=self.workbook_name,
                              sheet_name=self.sheet_name)
        self.validate_ID(df)  # double check!
        # mask = (df_validated[Col.REGISTERED] == True)  # Note: NA == False
        # Map yardsticks to competitors:
        if self.yardsticks:
            yardstick_map = (self.yardsticks.df_validated.set_index(
                self.yardsticks.df_validated[Col.CLASS].str.upper())[
                    Col.YARDSTICK])
            df[Col.YARDSTICK] = (df[Col.CLASS].str.upper().map(yardstick_map))
        else:
            df[Col.YARDSTICK] = YARDSTICK_REFERENCE

        #  Initialise SCORING_INCLUDE:
        df[Col.PARTICIPANT] = df[Col.REGISTERED]

        # Tidy:
        col = df.pop(Col.YARDSTICK)
        col_no = df.columns.get_loc(Col.CLASS)
        df.insert(col_no + 1, Col.YARDSTICK, col)  # type: ignore

        # Set some types:
        string_cols = [
            Col.ID, Col.SAIL_NO, Col.BOAT_NAME,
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
