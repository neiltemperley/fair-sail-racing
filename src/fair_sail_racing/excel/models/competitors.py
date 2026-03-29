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
from ..validation.engine import run_cross_validation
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

        self.process()  # creates ID.

        self.group_tracker = GroupTracker()
        for group_col_spec in self.SPEC.group_columns:
            for col in self.df.columns:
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

    def validate_pre_normalisation(self):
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
        self.validate_with_rules(rules)
        return

    def validate(self):
        """Called by super().__post_init__()

        :returns: N/A

        """
        super().validate()
        #self.cross_validate()
        # if self.yardsticks:
        #     self.validate_yardsticks()
        self.validate_extra()

        # self.validate_pre_series_handicap_confidences()
        # logger.warning('FIXME: Temp ignored.')
        # include_mask = self.df[Col.REGISTERED] == True
        # if False and not include_mask.any():
        #     logger.error(
        #         f'No Competitors included!  Competitors = \n{self.df}')
        #     raise SheetError(
        #         f'No Competitors indicated as registered for this event in column "{Col.REGISTERED.value}"!'
        #         f'  Put a "Yes" in column "{Col.REGISTERED.value}" for every boat competing in this event.',
        #         workbook_name=self.workbook_name,
        #         sheet_name=self.sheet_name,
        #     )

    # def validate_yardsticks(self):

    #     logger.warning('FIXME: Replace this.')
    #     missing_classes = self.df[~self.df[Col.CLASS].isin(self.yardsticks.
    #                                                        df[Col.CLASS])]
    #     if not missing_classes.empty:
    #         logger.error(
    #             "WARNING: Competitor classes with no matching Yardstick:")
    #         logger.error(f"\n{missing_classes[[Col.CLASS]]}")
    #     else:
    #         logger.info("All Competitor classes have a matching Yardstick.")

    # def validate_pre_series_handicap_confidences_OLD(self):
    #     """Ensure the SCORING_CODE and SCORING_PENALTY_OR_REDRESS and
    #     Col.FINISH_TIME OR `Col.ELAPSED_TIME` are a valid match.
    #     Assumes codes are valid.
    #     """
    #     confidences = self.df[Col.PRE_SERIES_HANDICAP_CONFIDENCE]
    #     pre_series_handicaps = self.df[Col.PRE_SERIES_HANDICAP]
    #     # ++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++
    #     invalids: dict[str, dict] = {}
    #     # --------------------------------------------------------------
    #     mask_zero = (confidences == Confidence.ZERO)
    #     mask_blank = (mask_zero & pre_series_handicaps.isna())
    #     mask_invalid = (mask_zero & (pre_series_handicaps.notna()
    #                                  & (pre_series_handicaps != 1.0))
    #                     )  # brackets ensure precedence!
    #     if mask_invalid.any():
    #         key = Confidence.ZERO
    #         invalids[key] = {
    #             "issue": f'"{Confidence.ZERO}" requires blank "{Col.PRE_SERIES_HANDICAP}" or "{Col.PRE_SERIES_HANDICAP}" = 1.0!',
    #             "mask": mask_invalid,  # error condition.
    #             "report_cols": ([
    #                 Col.SAIL_NO, Col.BOAT_NAME, Col.PRE_SERIES_HANDICAP,
    #                 Col.PRE_SERIES_HANDICAP_CONFIDENCE
    #             ])
    #         }              # yapf: disable

    #     # Force PRE_SERIES_HANDICAP = 1.0 for Zero
    #     if mask_blank.any():
    #         self.df.loc[mask_blank, Col.PRE_SERIES_HANDICAP] = 1.0
    #         logger.warning('FIXME: Fix so warning doesn\'t halt code.')
    #         logger.warning(
    #             f'\n⚠️ Note: {Col.PRE_RACE_HANDICAP} set = 1.0 for these sail numbers:\n  {list(self.df.loc[mask_blank, Col.SAIL_NO])}'
    #         )
    #     # ==============================================================
    #     # Build an error dataframe for each category of error found:
    #     error_dfs = []

    #     for rule_key, rule in invalids.items():
    #         mask = rule["mask"]  # apply mask
    #         if not mask.any():
    #             continue  # skip rules with no violations
    #         df_invalids = self.df.loc[mask, rule["report_cols"]].copy()
    #         df_invalids["error_id"] = rule_key
    #         df_invalids[Col.ISSUE] = rule["issue"]
    #         error_dfs.append(df_invalids)

    #     if error_dfs:
    #         df_errors = pd.concat(error_dfs, ignore_index=True)
    #         ordered_cols = [
    #             col for col in self.df.columns if col in df_errors.columns
    #         ]
    #         if Col.ISSUE in df_errors.columns:
    #             ordered_cols.append(Col.ISSUE)
    #         df_errors = pd.DataFrame(df_errors[ordered_cols])
    #         logger.debug("Probable incorrect entries:\n")
    #         table_str, _ = issue_table(df_errors)
    #         raise SheetError(
    #             "Probable incorrect or conflicting competitor entry data:\n"
    #             "  Please fix and try again.\n" + table_str,
    #             workbook_name=self.workbook_name,
    #             sheet_name=self.sheet_name)
    #     else:
    #         df_errors = pd.DataFrame()  # no errors
    #     return

    def process(self) -> pd.DataFrame:
        """Create index ready for matching to Race Sheets
            """
        # We'll use this to write back Post-Series Handicap to each competitor:
        self.df[Col.EXCEL_ROW] = range(2, 2 + len(self.df))
        # Remove rows with missing Sail No
        self.df = self.df.dropna(subset=[Col.SAIL_NO])
        self.df = create_unique_id_index(self.df,
                                         workbook_name=self.workbook_name,
                                         sheet_name=self.sheet_name)
        self.validate_ID()  # double check!

        # Map yardsticks to competitors:
        if self.yardsticks:
            yardstick_map = self.yardsticks.df.set_index(
                Col.CLASS)[Col.YARDSTICK]
            self.df[Col.YARDSTICK] = self.df[Col.CLASS].map(
                yardstick_map)  # type: ignore

        return self.df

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

        df_competitors = series.competitors.df.copy()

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

    def validate_extra(self):
        """Use validation engine to report data problems to the user.
        :returns: 

        """
        logger.warning('FIXME: Temporary test.')
        # self.df = self.df.dropna(subset=[Col.SAIL_NO])
        self.df[Col.ID] = self.df[Col.SAIL_NO]  # apply(sail_no_to_ID)
        self.df = self.df.set_index(Col.ID)

        with pd.option_context("display.max_rows", 10, "display.max_columns", None, "display.width", 0, "display.max_colwidth", None, "display.precision", 3, "display.expand_frame_repr", False): # yapf: disable
            logger.debug(f'self.df \t= \n{self.df}')
        rules = []

        if self.yardsticks:
            # Cross-check against valid CLASS in yardsticks sheet:
            col = self.df[Col.CLASS]
            valid_classes = set(self.yardsticks.df[Col.CLASS])
            # mask = col.notna() & ~col.isin(valid_classes) # type: ignore
            mask = pd.Series(~col.isin(valid_classes)) # type: ignore
            if mask.any():
                # Check competitor and yardstick data is consistent.
                rules.append(
                    ValidationRule(
                        id="MISSING_YARDSTICK",
                        mask=lambda df: mask, # pyright: ignore 
                        issue=f'No yardstick found matching "{Col.CLASS}"\nin sheet "{self.yardsticks.sheet_name}".',
                        report_cols=[
                            Col.CLASS, Col.SAIL_NO, Col.BOAT_NAME
                        ],
                        severity=Severity.ERROR,
                    )
                )

        rules.extend([
            ValidationRule(
                id=Col.PRE_SERIES_HANDICAP_CONFIDENCE + " MISSING",
                mask=lambda df: pd.Series(df[Col.PRE_SERIES_HANDICAP_CONFIDENCE].isna()),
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
                mask=lambda df: (
                    df[Col.PRE_SERIES_HANDICAP].isna() &
                    (df[Col.PRE_SERIES_HANDICAP_CONFIDENCE] != Confidence.ZERO)
                ),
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
                mask=lambda df: not df[Col.REGISTERED].any(), # type: ignore 
                issue=
                f'No Competitors indicated as registered for this event in column "{Col.REGISTERED.value}"!\n'
                f'  Put a "Yes" in column "{Col.REGISTERED.value}" for every boat competing in this event.',
                report_cols=[],
                severity=Severity.ERROR, # program will crash later if we proceed.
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


        self.validate_with_rules(rules, fixes)
        return

    def validate_ID(self) -> None:
        """Must be done AFTER ID is created.
        This step should always succeed because Col.SAIL_NO is valid.
        :returns: N/A
        """
        rules = validate_ID_rules()
        self.validate_with_rules(rules)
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
