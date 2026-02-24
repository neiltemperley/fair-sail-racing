from __future__ import annotations

import logging
import re
import sys
from dataclasses import dataclass, field
from datetime import date
from typing import TYPE_CHECKING

import pandas as pd
from openpyxl import load_workbook
from openpyxl.comments import Comment
from openpyxl.utils import get_column_letter

from sail_racing import series

from ...columns.canonical import Col, Confidence
from ...columns.semantic import canonical
from ...group import GroupTracker
from ...utils import SheetError, create_unique_id_index, issue_table
from ..specs.competitors import COMPETITORS
from ..workbook import ExcelWorkbook
from .base import Sheet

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
    group_tracker: GroupTracker = field(init=False)

    def __post_init__(self):
        # logger.debug(f'self.df \t= \n{self.df}')
        super().__post_init__()  # do normalisation and validation
        self.process()
        self.group_tracker = GroupTracker()
        for group_col_spec in self.SPEC.group_columns:
            for col in self.df.columns:
                if group_col_spec.pattern.fullmatch(str(col)):
                    # if re.fullmatch(group_col_spec.pattern, col):
                    self.group_tracker.add_found_group(
                        col, group_col_spec.group_type)
        # Optional: view as DataFrame
        # df_found = tracker.to_dataframe(self.series.df)

    @classmethod
    def from_workbook(cls, wb: ExcelWorkbook) -> CompetitorsSheet:
        df = wb.get_sheet(COMPETITORS.name)
        return cls(df, wb.name, sheet_name=COMPETITORS.name, SPEC=COMPETITORS)

    def validate(self):
        super().validate()
        self.validate_pre_series_handicap_confidences()
        include_mask = self.df[Col.REGISTERED] == True
        if not include_mask.any():
            logger.error(
                f'No Competitors included!  Competitors = \n{self.df}')
            raise SheetError(
                f'No Competitors indicated as registered for this event in column "{Col.REGISTERED.value}"!'
                f'  Put a "Yes" in column "{Col.REGISTERED.value}" for every boat competing in this event.',
                workbook_name=self.workbook_name,
                sheet_name=self.sheet_name,
            )

    def validate_pre_series_handicap_confidences(self):
        """Ensure the SCORING_CODE and SCORING_PENALTY_OR_REDRESS and
        Col.FINISH_TIME OR `Col.ELAPSED_TIME` are a valid match.
        Assumes codes are valid.
        """
        confidences = self.df[Col.PRE_SERIES_HANDICAP_CONFIDENCE]
        pre_series_handicaps = self.df[Col.PRE_SERIES_HANDICAP]
        # ++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++
        invalids: dict[str, dict] = {}
        # --------------------------------------------------------------
        mask_zero = confidences == Confidence.ZERO
        mask_blank = (mask_zero & pre_series_handicaps.isna())
        mask_invalid = (mask_zero & (pre_series_handicaps.notna()
                                     & (pre_series_handicaps != 1.0))
                        )  # brackets ensure precedence!
        if mask_invalid.any():
            key = Confidence.ZERO
            invalids[key] = {
                "issue": f'"{Confidence.ZERO}" requires blank "{Col.PRE_SERIES_HANDICAP}" or "{Col.PRE_SERIES_HANDICAP}" = 1.0!',
                "mask": mask_invalid,  # error condition.
                "report_cols": ([
                    Col.SAIL_NO, Col.BOAT_NAME, Col.PRE_SERIES_HANDICAP,
                    Col.PRE_SERIES_HANDICAP_CONFIDENCE
                ])
            }              # yapf: disable

        # Force PRE_SERIES_HANDICAP = 1.0 for Zero
        if mask_blank.any():
            # key = Confidence.ZERO_FIX
            # invalids[key] = {
            #     "issue": f'"{Confidence.ZERO}" requires blank "{Col.PRE_SERIES_HANDICAP}" or "{Col.PRE_SERIES_HANDICAP}" = 1.0!',
            #     "mask": mask_invalid,  # error condition.
            #     "report_cols": ([
            #         Col.SAIL_NO, Col.BOAT_NAME, Col.PRE_SERIES_HANDICAP,
            #         Col.PRE_SERIES_HANDICAP_CONFIDENCE
            #     ])
            # }              # yapf: disable
            #
            self.df.loc[mask_blank, Col.PRE_SERIES_HANDICAP] = 1.0
            logger.warning('FIXME: Fix so warning doesn\'t halt code.')
            logger.warning(
                f'\n⚠️ Note: {Col.PRE_RACE_HANDICAP} set = 1.0 for these sail numbers:\n  {list(self.df.loc[mask_blank, Col.SAIL_NO])}'
            )
            # raise SheetWarning(
            #     f' Note: "{Col.PRE_SERIES_HANDICAP_CONFIDENCE}" is "{Confidence.ZERO}" so we set "{Col.PRE_RACE_HANDICAP}" = 1.0 for these sail numbers:\n'
            #     f'{list(self.df.loc[mask_blank, Col.SAIL_NO])}',
            #     workbook_name=self.workbook_name,
            #     sheet_name=self.sheet_name)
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
                "Probable incorrect or conflicting competitor entry data:\n"
                "  Please fix and try again.\n" + table_str,
                workbook_name=self.workbook_name,
                sheet_name=self.sheet_name)
        else:
            df_errors = pd.DataFrame()  # no errors
        return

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
        if not write_back:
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
            "sail_racing")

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
