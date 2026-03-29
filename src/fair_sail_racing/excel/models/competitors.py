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

from ...columns.canonical import Col, Confidence
from ...columns.semantic import canonical
from ...group import GroupTracker
from ...utils import SheetError, create_unique_id_index, issue_table
from ..specs.competitors import COMPETITORS
from ..validation.engine import run_cross_validation, run_validation
from ..validation.rules import CrossRule, FixRule, Severity, ValidationRule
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
    yardsticks: YardsticksSheet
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

    @classmethod
    def from_workbook(cls, wb: ExcelWorkbook,
                      yardsticks: YardsticksSheet) -> CompetitorsSheet | None:
        df = wb.get_sheet(COMPETITORS.name)
        if df is None:
            return None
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

    def process(self) -> pd.DataFrame:
        """Create index ready for matching to Race Sheets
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

        # Map yardsticks to competitors:
        if self.yardsticks:
            yardstick_map = self.yardsticks.df_validated.set_index(
                Col.CLASS)[Col.YARDSTICK]
            df_validated[Col.YARDSTICK] = df_validated[Col.CLASS].map(
                yardstick_map)  # type: ignore

        return df_validated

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
        post_race_handicap = canonical(Col.POST_RACE_HANDICAP)
        post_series_handicap = canonical(Col.POST_SERIES_HANDICAP)

        df_competitors = series.competitors.df_validated.copy()

        last_race_no = series.df_races.index.get_level_values(
            Col.RACE_NO).max()

        post_race_handicaps = (series.df_races.xs(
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
            f"each corresponding \"{Col.PRE_SERIES_HANDICAP_CONFIDENCE}\" = \"High\".",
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
        logger.warning('FIXME: Temporary test.')
        # self.df = self.df.dropna(subset=[Col.SAIL_NO])
        df_validated[Col.ID] = df_validated[
            Col.SAIL_NO]  # apply(sail_no_to_ID)
        df_validated = df_validated.set_index(Col.ID)

        with pd.option_context("display.max_rows", 10, "display.max_columns", None, "display.width", 0, "display.max_colwidth", None, "display.precision", 3, "display.expand_frame_repr", False): # yapf: disable
            logger.debug(f'self.df \t= \n{df_validated}')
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
                id=Col.PRE_SERIES_HANDICAP_CONFIDENCE + " MISSING",
                mask=lambda df: pd.Series(df[Col.PRE_SERIES_HANDICAP_CONFIDENCE
                                             ].isna()),
                issue=f'Missing "{Col.PRE_SERIES_HANDICAP_CONFIDENCE}". '
                f'If "{Col.PRE_SERIES_HANDICAP}" is unknown:\n'
                f'set "{Col.PRE_SERIES_HANDICAP}" = \'1.0\' and "{Col.PRE_SERIES_HANDICAP}" = \'Zero\'.',
                report_cols=[
                    Col.SAIL_NO, Col.BOAT_NAME, Col.PRE_SERIES_HANDICAP,
                    Col.PRE_SERIES_HANDICAP_CONFIDENCE
                ],
                severity=Severity.ERROR,
            ),
            ValidationRule(
                id=Col.PRE_SERIES_HANDICAP + " MISSING",
                mask=lambda df:
                (df[Col.PRE_SERIES_HANDICAP].isna() &
                 (df[Col.PRE_SERIES_HANDICAP_CONFIDENCE] != Confidence.ZERO)),
                issue=f'Missing "{Col.PRE_SERIES_HANDICAP}".\n'
                f'This is your confidence in the validity of "{Col.PRE_SERIES_HANDICAP}".\n'
                'If boat is unknown:\n'
                f'set "{Col.PRE_SERIES_HANDICAP}" = \'1.0\' and "{Col.PRE_SERIES_HANDICAP}" = \'Zero\'.',
                report_cols=[
                    Col.SAIL_NO, Col.BOAT_NAME, Col.PRE_SERIES_HANDICAP,
                    Col.PRE_SERIES_HANDICAP_CONFIDENCE
                ],
                severity=Severity.ERROR,
            ),
            ValidationRule(
                id=Confidence.ZERO,
                mask=lambda df:
                ((df[Col.PRE_SERIES_HANDICAP_CONFIDENCE] == Confidence.ZERO)
                 & df[Col.PRE_SERIES_HANDICAP].notna()
                 & (df[Col.PRE_SERIES_HANDICAP] != 1.0)),
                issue=
                f'"{Confidence.ZERO}" requires blank "{Col.PRE_SERIES_HANDICAP}" or = 1.0!',
                report_cols=[
                    Col.SAIL_NO, Col.BOAT_NAME, Col.PRE_SERIES_HANDICAP,
                    Col.PRE_SERIES_HANDICAP_CONFIDENCE
                ],
                severity=Severity.ERROR,
            ),
            ValidationRule(
                id="SUSPICIOUS_HIGH_HANDICAP",
                mask=lambda df: df[Col.PRE_SERIES_HANDICAP] > 1.2,
                issue="Unusually high handicap value.",
                report_cols=[
                    Col.SAIL_NO, Col.BOAT_NAME, Col.PRE_SERIES_HANDICAP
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
                    (df[Col.PRE_SERIES_HANDICAP_CONFIDENCE] == Confidence.ZERO)
                    & df[Col.PRE_SERIES_HANDICAP].isna()),
                # Trick to set a value using lambda:
                apply=lambda df, mask: df.loc[mask, Col.PRE_SERIES_HANDICAP
                                              ].__setitem__(slice(None), 1.0),
                message=
                f'{Col.PRE_SERIES_HANDICAP} set to 1.0 for ZERO confidence.',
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


# #     def missing_yardsticks_rule(
# #         self,
# #         competitors: CompetitorsSheet,
# #         yardsticks: YardsticksSheet,
# #     ) -> pd.DataFrame | None:
# #         """Rule to detect competitors with classes missing from yardsticks."""

# #         if yardsticks is None:
# #             return None  # feature disabled

# #         df = competitors.df
# #         col = df[Col.CLASS]
# #         valid_classes = set(yardsticks.df[Col.CLASS])
# #         # mask = col.notna() & ~col.isin(valid_classes) # type: ignore
# #         mask = ~col.isin(valid_classes) # type: ignore
# #         if not mask.any():
# #             return None
# #         return df.loc[mask, [
# #             Col.SAIL_NO,
# #             Col.BOAT_NAME,
# #             Col.CLASS,
# #         ]]

# # # def missing_yardsticks_rule(self, competitors: CompetitorsSheet, yardsticks: YardsticksSheet,) -> pd.Series | None:
# # #         """Rule to detect missing yardsticks in competitors.

# # #         :param competitors:
# # #         :param yardsticks:
# # #         :returns:

# # #         """
# # #         if yardsticks is None:
# # #             return None  # feature disabled
# # #         valid_classes = list(yardsticks.df[Col.CLASS])
# # #         mask = ~competitors.df[Col.CLASS].isin(valid_classes)
# # #         if not mask.any():
# # #             return None
# # #         return competitors.df.loc[mask, [
# # #             Col.SAIL_NO,
# # #             Col.BOAT_NAME,
# # #             Col.CLASS,
# # #         ]]

#     def cross_validate(self):
#         """Check competitor and yardstick data is consistent.
#         :returns:
#         """
#         context: dict[str, Sheet] = {
#             "competitors": self,
#             "yardsticks": self.yardsticks,
#         }

#         rules = []
#         # if self.yardsticks:
#         #     # Check competitor and yardstick data is consistent.
#         #     rules.append(
#         #         CrossRule(
#         #             id="MISSING_YARDSTICK",
#         #             check=self.missing_yardsticks_rule,
#         #             issue="No yardstick found for competitor class.",
#         #         )
#         #     )
#         run_cross_validation(context, rules)
#         return
