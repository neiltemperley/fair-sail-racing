from __future__ import annotations

import logging
import sys
from dataclasses import dataclass, field
from datetime import date
from typing import TYPE_CHECKING

import pandas as pd
from openpyxl import load_workbook
from openpyxl.comments import Comment
from openpyxl.utils import get_column_letter

from ...columns.canonical import Col, Confidence, YARDSTICK_REFERENCE
from ...columns.semantic import canonical
from ...group import GroupTracker
from ...utils import create_unique_id_index
from ..specs.competitors import COMPETITORS
from ..validation.engine import run_validation
from ..validation.rules import FixRule, Severity, ValidationRule
from ..validation.validation import validate_ID_rules
from ..workbook import ExcelWorkbook
from .base import Sheet
from .yardsticks import YardsticksSheet

if TYPE_CHECKING:  # prevent circular reference
    from ...series import Series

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
    yardsticks: YardsticksSheet | None
    group_tracker: GroupTracker = field(init=False)

    def __post_init__(self):
        # logger.debug(f'self.df \t= \n{self.df}')
        self.validate_pre_normalisation()
        # Do basic normalisation and validation
        super().__post_init__()
        self.df_validated = self.validate_extra()
        self.df_validated = self.process()

        self.group_tracker = GroupTracker()
        for group_col_spec in self.SPEC.group_columns:
            for col in self.df_validated.columns:
                if group_col_spec.pattern.fullmatch(str(col)):
                    # if re.fullmatch(group_col_spec.pattern, col):
                    self.group_tracker.add_found_group(
                        col, group_col_spec.group_type)  # type: ignore
        # Optional: view as DataFrame
        # df_found = tracker.to_dataframe(self.series.df)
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
                   SPEC=COMPETITORS,
                   yardsticks=yardsticks)

    def validate_pre_normalisation(self) -> None:
        """Basic validation of the sheet BEFORE normalisation.
        e.g. check SAIL_NO data is correct for ID creation.
        """
        rules = [
            # Basic check because unique ID is built on SAIL_NO:
            ValidationRule(
                id=Col.SAIL_NO + " DUPLICATE",
                mask=lambda df: (df[Col.SAIL_NO].astype(str).str.strip().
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
                mask=lambda df: (pd.Series(df[Col.SAIL_NO].isna())),
                issue=f'Missing "{Col.SAIL_NO}".',
                report_cols=[
                    Col.SAIL_NO, Col.BOAT_NAME, Col.HELM, Col.CREW, Col.CLUB,
                    Col.REGISTERED
                ],
                severity=Severity.ERROR,
            ),
        ]
        run_validation(self, self.df_raw, rules)
        return None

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
        post_race_handicap = canonical(Col.HANDICAP_POST_RACE)
        post_series_handicap = canonical(Col.HANDICAP_POST_SERIES)

        df_competitors = series.competitors.df_validated.copy()

        last_race_no = series.races.handicap.df_core.df_races.index.get_level_values(
            Col.RACE_NO).max()

        post_race_handicaps = (series.races.handicap.df_core.xs(
            last_race_no, level=Col.RACE_NO)[post_race_handicap])

        post_series_handicap_with_date = f"{post_series_handicap} {date.today().isoformat()}"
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
            excel_row = int(row[Col.EXCEL_ROW])
            value = row[post_series_handicap]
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

    def validate_extra(self) -> pd.DataFrame:
        """Use validation engine to report data problems to the user.
        :returns: 

        """
        df_validated = self.df_validated.copy()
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
                        mask=lambda df: mask,  # pyright: ignore 
                        issue=
                        f'No yardstick found matching "{Col.CLASS}"\nin sheet "{self.yardsticks.sheet_name}".',
                        report_cols=[Col.CLASS, Col.SAIL_NO, Col.BOAT_NAME],
                        severity=Severity.ERROR,
                    ))

        rules.extend([
            ValidationRule(
                id=Col.HANDICAP_CONFIDENCE_PRE_SERIES + " MISSING",
                mask=lambda df: pd.Series(df[Col.HANDICAP_CONFIDENCE_PRE_SERIES
                                             ].isna()),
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
                mask=lambda df:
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
                mask=lambda df:
                ((df[Col.HANDICAP_CONFIDENCE_PRE_SERIES] == Confidence.ZERO)
                 & df[Col.HANDICAP_PRE_SERIES].notna()
                 & (df[Col.HANDICAP_PRE_SERIES] != 1.0)),
                issue=
                f'"{Confidence.ZERO}" requires blank "{Col.HANDICAP_PRE_SERIES}" or = 1.0!',
                report_cols=[
                    Col.SAIL_NO, Col.BOAT_NAME, Col.HANDICAP_PRE_SERIES,
                    Col.HANDICAP_CONFIDENCE_PRE_SERIES
                ],
                severity=Severity.ERROR,
            ),
            ValidationRule(
                id="SUSPICIOUS_HIGH_HANDICAP",
                mask=lambda df: df[Col.HANDICAP_PRE_SERIES] > 1.2,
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
                mask=lambda df: not df[Col.REGISTERED].any(),  # type: ignore 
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
        run_validation(self, df_validated, rules, fixes)
        return df_validated

    def validate_ID(self, df_validated: pd.DataFrame) -> None:
        """Must be done AFTER ID is created.
        This step should always succeed because Col.SAIL_NO is valid.
        :returns: N/A
        """
        rules = validate_ID_rules()
        run_validation(self, df_validated, rules)
        return

    def process(self) -> pd.DataFrame:
        """Create index ready for matching to Race Sheets
        This is called after complete normalisation and validation
        so we don't need to check the data.
            """
        df_validated = self.df_validated.copy()
        # We'll use this to write back Post-Series Handicap to each competitor:
        df_validated[Col.EXCEL_ROW] = range(2, 2 + len(df_validated))
        # Remove rows with missing Sail No
        df_validated = df_validated.dropna(subset=[Col.SAIL_NO])
        df_validated = create_unique_id_index(df_validated,
                                              workbook_name=self.workbook_name,
                                              sheet_name=self.sheet_name)
        self.validate_ID(df_validated)  # double check!

        logger.warning('FIXME: Tidy later. Maybe move?')
        df_validated["Division: Fleet"] = pd.NA
        mask = (df_validated[Col.REGISTERED] == True)  # Note: NA == False
        df_validated.loc[mask, "Division: Fleet"] = "All"

        # Map yardsticks to competitors:
        if self.yardsticks:
            yardstick_map = (self.yardsticks.df_validated.set_index(
                self.yardsticks.df_validated[Col.CLASS].str.upper())[
                    Col.YARDSTICK])
            df_validated[Col.YARDSTICK] = (
                df_validated[Col.CLASS].str.upper().map(yardstick_map))
        else:
            df_validated[Col.YARDSTICK] = YARDSTICK_REFERENCE

        return df_validated
