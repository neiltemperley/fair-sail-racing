from __future__ import annotations

import logging
import sys
from dataclasses import dataclass
from datetime import date
from typing import TYPE_CHECKING

import pandas as pd
from openpyxl import load_workbook
from openpyxl.comments import Comment
from openpyxl.utils import get_column_letter

from ...columns.semantic import canonical
from ...columns.canonical import Col
from ...utils import create_unique_id_index, SheetError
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

    def __post_init__(self):
        # logger.debug(f'self.df \t= \n{self.df}')
        super().__post_init__()  # do normalisation and validation
        self.process()

    @classmethod
    def from_workbook(cls, wb: ExcelWorkbook) -> CompetitorsSheet:
        df = wb.get_sheet(COMPETITORS.name)  # resolved canonical name
        return cls(df, wb.name, sheet_name=COMPETITORS.name, SPEC=COMPETITORS)

    def validate(self):
        super().validate()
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

    def process(self) -> pd.DataFrame:
        """Create index ready for matching to Race Sheets
            """
        # We'll use this to write back Post-Series Handicap to each competitor:
        self.df["_excel_row"] = range(2, 2 + len(self.df))
        # Remove rows with missing Sail No
        self.df = self.df.dropna(subset=[Col.SAIL_NO])
        self.df = create_unique_id_index(self.df,
                                         workbook_name=self.workbook_name,
                                         sheet_name=self.sheet_name)
        # with pd.option_context("display.max_rows", None, "display.max_columns", None, "display.width", 0, "display.max_colwidth", None,
        #                        "display.precision", 3, "display.expand_frame_repr", False): # yapf: disable
        #     logger.debug(f'Competitor self.df \t= \n{self.df}')
        # logger.debug(f'self.df.types \t= {self.df.dtypes}')
        logger.warning('FIXME: Kludge')
        # Ensure pandas is not fooled by contents:
        if Col.COMMENT in self.df.columns:
            self.df = self.df.astype({
                Col.COMMENT: str,  # coerce type
            })
        # with pd.option_context("display.max_rows", None, "display.max_columns", None, "display.width", 0, "display.max_colwidth", None,
        #                        "display.precision", 3, "display.expand_frame_repr", False): # yapf: disable
        #     logger.debug(f'Competitor self.df \t= \n{self.df}')
        # logger.debug(f'self.df.types \t= {self.df.dtypes}')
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
            "Calculated value at end of this series.\n"
            "Use this as input for the next (future) series and consider setting "
            "each corresponding \"Pre-Series Handicap Confidence\" = \"High\".",
            "sail_racing")

        # Write values (row index alignment assumed)
        for _, row in df_competitors.iterrows():
            excel_row = int(row["_excel_row"])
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
