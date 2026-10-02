from __future__ import annotations

import logging
import sys
from dataclasses import dataclass, field
from datetime import date
from typing import TYPE_CHECKING

from numpy import mask_indices
import pandas as pd
from fair_sail_racing.schema import (UNKNOWN_CLASS, YARDSTICK_REFERENCE, Col,
                                     Confidence, canonical)
from fair_sail_racing.utils import create_unique_id, order_columns
from openpyxl import load_workbook
from openpyxl.comments import Comment
from openpyxl.utils import get_column_letter

from ..normalisation import Normalisation
from ..specs.competitors import COMPETITORS
from ..validation.engine import run_validation
from ..validation.rules import FixRule, ValidationRule
from ..validation.type_classifier import CellType, df_classify_cell_types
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
        df = self.run_data_validatation_fns(df)
        df = self.validate_normalised_column_data(df)

        logger.warning(
            'FIXME: Should should be deprecated or should be removed!')
        # Blanks on normalisation of bool can create rows so do this
        # after self.df_data_rows(df):
        df = self.run_data_normalisation_fns(df)

        df = self.validate_extra(df)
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

        df_new_competitors = pd.DataFrame(
            {
                Col.ID: ids,
                Col.CLASS: UNKNOWN_CLASS,
                Col.SAIL_NO: s_sail_nos.astype(str).values,
                Col.BOAT_NAME: "[Unknown CHECK YOUR DATA!]",
                Col.HELM: "[Unknown CHECK YOUR DATA!]",
                Col.CREW: "[Unknown CHECK YOUR DATA!]",
                Col.CLUB: "[Unknown CHECK YOUR DATA!]",
                # Col.YARDSTICK: np.nan,
                Col.HANDICAP_PRE_SERIES: pd.Series(
                    [1.000] * len(ids), dtype=float
                ),
                Col.HANDICAP_CONFIDENCE_PRE_SERIES: Confidence.ZERO,
                Col.REGISTERED: False,
                Col.PARTICIPANT: True,
                Col.COMMENT: "New competitor added based on race participation!",
                Col.EXCEL_ROW_NO: pd.NA,  # FIXME 2026-10-02
            },
        )  # yapf: disable

        df_competitors = (
            pd.concat(
                [df_competitors, df_new_competitors],
                ignore_index=True,)
            .drop_duplicates())
        # logger.debug("New competitors added! df_new_competitors =\n%s", df_new_competitors.to_string(max_rows=14, float_format=lambda x: f"{x:.3f}",),) # yapf: disable
        return df_competitors

    # def add_competitors_JUNK(self,
    #                     df_races: pd.DataFrame,
    #                     unknown_ids: list[str]):
    #     """Add a new unknown, unregistered competitor found in a race to the
    #     competitors list.
    #     Append a newly discovered competitor to ``self.df_validated``.
    #     We do this if we find an Unknown boat in a race.
    #     :param unknown_ids: set of unknown unexpected participants.
    #     :returns: N/A
    #     """
    #     df_sail_nos = (
    #         df_races.loc[
    #             df_races[Col.ID].isin(unknown_ids), # type: ignore
    #             [Col.ID, Col.SAIL_NO],
    #         ]
    #         .drop_duplicates()
    #     )
    #     # Ideally this should be one sail number per ID.
    #     if df_sail_nos[Col.ID].duplicated().any():
    #         raise ValueError("A newly discovered competitor has multiple sail numbers.")

    #     s_sail_nos = df_sail_nos.set_index(Col.ID)[Col.SAIL_NO].reindex(unknown_ids)

    #     ids = sorted(unknown_ids)
    #     df_new_competitors = pd.DataFrame(
    #         {
    #             Col.ID: ids,
    #             Col.CLASS: UNKNOWN_CLASS,
    #             Col.SAIL_NO: s_sail_nos[ids].astype(str).values,
    #             Col.BOAT_NAME: "[Unknown CHECK YOUR DATA!]",
    #             Col.HELM: "[Unknown CHECK YOUR DATA!]",
    #             Col.CREW: "[Unknown CHECK YOUR DATA!]",
    #             Col.CLUB: "[Unknown CHECK YOUR DATA!]",
    #             # Col.YARDSTICK: np.nan,
    #             # Col.HANDICAP_PRE_SERIES: pd.Series([np.nan] * len(ids), dtype=float), # FIXME
    #             Col.HANDICAP_PRE_SERIES: pd.Series([1.000] * len(ids), dtype=float), # FIXME
    #             Col.HANDICAP_CONFIDENCE_PRE_SERIES: Confidence.ZERO,
    #             Col.REGISTERED: False,
    #             Col.PARTICIPANT: True,
    #             Col.COMMENT: f"Missing entry added from race participation!",
    #             Col.EXCEL_ROW_NO: pd.NA, # FIXME 2026-10-02 06:39
    #         }, ) # yapf: disable

    #     self.df_validated = (
    #         pd.concat([self.df_validated,
    #                    df_new_competitors]).drop_duplicates()  #
    #         .reset_index(drop=True))  # tidy index.

    #     logger.debug('New competitors added! df_new_competitors \t= \n%s', df_new_competitors.to_string(max_rows=14, float_format=lambda x: f"{x:.3f}")) # yapf: disable
    #     return

    # def add_competitors_OLD(self, df_new_competitors: pd.DataFrame) -> None:
    #     """Append a newly discovered competitor to ``self.df_validated``.
    #     We do this if we find an Unknown boat on a RaceSheet.
    #     :returns: N/A
    #     """

    #     self.df_validated = (
    #         pd.concat([self.df_validated,
    #                    df_new_competitors]).drop_duplicates()  #
    #         .reset_index(drop=True))  # tidy index.
    #     return

    def validate_normalised_column_data(self,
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
                    df[Col.HANDICAP_CONFIDENCE_PRE_SERIES].notna()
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
        col_post_race_handicap = canonical(Col.HANDICAP_POST_RACE)
        col_post_series_handicap = canonical(Col.HANDICAP_POST_SERIES)

        df_competitors = series.competitors.df_validated.copy()

        logger.warning('FIXME: INDEX REMOVAL')
        #last_race_no = series.race_results.handicap.df_for_analysis.df_races.index.get_level_values(Col.RACE_NO).max()
        last_race_no = series._race_results.handicap.df_for_analysis.df_races[
            Col.RACE_NO].max()

        post_race_handicaps = (series._race_results.handicap.df_for_analysis.xs(
            last_race_no, level=Col.RACE_NO)[col_post_race_handicap])

        post_series_handicap_with_date = f"{col_post_series_handicap} {date.today().isoformat()}"
        df_competitors[post_series_handicap_with_date] = (
            post_race_handicaps.reindex(df_competitors.index))

        # ==============================================================
        wb = load_workbook(series.race_series_workbook)
        ws = wb[COMPETITORS.name]

        # Decide where to append by counting headers:
        header_row = 1
        excel_col_index = 1
        while ws.cell(row=header_row,
                      column=excel_col_index).value not in (None, ""):
            excel_col_index += 1

        logger.debug(f'excel_col_index \t= {excel_col_index}')
        col_letter = get_column_letter(excel_col_index)

        # Write headers
        ws[f"{col_letter}1"].value = post_series_handicap_with_date
        ws[f"{col_letter}1"].comment = Comment(
            f"Date: {date.today().isoformat()}\n"
            "Calculated value at end of this series.\n"
            "Use this as input for the next (future) series and consider setting "
            f"each corresponding \"{Col.HANDICAP_CONFIDENCE_PRE_SERIES}\" = \"High\".",
            "FairSailRacing")

        # Write values (row index alignment assumed)
        for _, row in df_competitors.iterrows():
            excel_row = int(row[Col.EXCEL_ROW_NO])
            value = row[col_post_series_handicap]
            cell = ws[f"{col_letter}{excel_row}"]
            cell.value = value
            cell.number_format = "0.000"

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
        print(f"Saved temporary workbook as {new_file}")
        return

    def validate_extra(self, df: pd.DataFrame) -> pd.DataFrame:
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
            Col.TEAM,
            Col.HANDICAP_CONFIDENCE_PRE_SERIES,
            Col.COMMENT,
        ] # yapf: disable
        cols = [col for col in string_cols if col in df.columns]
        df[cols] = df[cols].astype("string")

        # logger.warning('FIXME: TODO: Put cols in preferred order.')
        # df_validated = order_columns(df_validated, )
        return df
