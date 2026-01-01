from __future__ import annotations

import logging
import re
import sys
import warnings
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pandas as pd

from ...utils import (SheetError, SheetWarning, check_headers,
                      create_unique_id_index, non_finish_codes,
                      normalize_sail_no)
from ..normalise import Normalise
from ..specs.race import RACE
from ..validation import Validator
from ..workbook import ExcelWorkbook
from .base import Sheet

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
class RaceSheets:
    races: list[RaceSheet]  # races in order

    @classmethod
    def from_workbook(cls, wb: ExcelWorkbook) -> RaceSheets:
        races_data = wb.get_race_sheets()
        races = [
            RaceSheet.from_df(df, i, wb.name, sheet_name=sheet_name)
            for i, sheet_name, df in races_data
        ]
        return cls(races)


@dataclass
class RaceSheet(Sheet):
    race_no: int  # 1...N races in order

    def __post_init__(self):
        super().__post_init__()  # do normalisation and validation
        self.process()

    @classmethod
    def from_df(cls, df: pd.DataFrame, race_no: int, workbook_name: str,
                sheet_name: str) -> RaceSheet:
        return cls(df,
                   workbook_name,
                   sheet_name=sheet_name,
                   SPEC=RACE,
                   race_no=race_no)

    def process(self):
        """Calculate elapsed times and related times.
        TODO: Deal with races that go overnight and Start Time is really a datetime.
        This assumes all data is valid or None.
            """
        self.df = self.df.dropna(subset=["Sail No"
                                         ])  # drop rows without sail numbers
        #logger.debug(f'df_race_raw \t= \n{df_race_raw}')
        # --------------------------------------------------------------
        # df_race = init_df_race()
        rows = []
        for _, row in self.df.iterrows():  # Row by row...
            start_time = self.df["Start Time"].iloc[0]
            elapsed_s: float = 0
            # --------------------------------------------------------------
            result = {
                "Sail No": row["Sail No"],
                "Start Date": self.df["Start Date"].iloc[0],
                "Start Time": start_time,
            }
            # --------------------------------------------------------------
            # If elapsed time data is provided it has priority.  Otherwise we use "Finish Time":
            if row["Elapsed Time"] is not None:
                if isinstance(row["Elapsed Time"], str):
                    #if pd.notna(elapsed_str) and elapsed_str not in {"", "NAN"}:
                    #if row["Elapsed Time"] in non_finish_codes:
                    result.update({
                        "Status": row["Elapsed Time"],
                        "Valid": False,
                        "Finish Time": pd.NaT,
                        "Elapsed Time": pd.NaT,
                        "Elapsed": np.nan
                    })
                else:
                    if row["Elapsed Time"].total_seconds() == 0:  # type: ignore yapf: disable
                        raise SheetError(
                            f'Can\'t have elapsed time of zero in column "Elapsed Time".',
                            workbook_name=self.workbook_name,
                            sheet_name=self.sheet_name,
                        )
                    result.update({
                        "Valid": True,
                        "Status": "OK",
                        "Finish Time": start_time + row["Elapsed Time"],
                        "Elapsed Time": row["Elapsed Time"],
                        "Elapsed": row["Elapsed Time"].total_seconds()  # type: ignore
                    }) # yapf: disable
            elif row["Finish Time"] is not None:
                if isinstance(row["Finish Time"], str):
                    result.update({
                        "Status": row["Finish Time"],
                        "Valid": False,
                        "Finish Time": pd.NaT,
                        "Elapsed Time": pd.NaT,
                        "Elapsed": np.nan
                    })
                else:
                    with pd.option_context("display.max_rows", None, "display.max_columns", None, "display.width", 0,
                                           "display.max_colwidth", None, "display.precision", 3,
                                           "display.expand_frame_repr", False): # yapf: disable
                        logger.debug(f'df_race_raw \t= \n{self.df}')
                    elapsed_time = row["Finish Time"] - start_time
                    result.update({
                        "Finish Time": row["Finish Time"],  #
                        "Elapsed Time": elapsed_time,
                        "Elapsed": elapsed_time.total_seconds()
                    })
                    if elapsed_s == 0:
                        raise SheetError(
                            f'Elapsed time is zero.  Check your Start and Finish Times.',
                            workbook_name=self.workbook_name,
                            sheet_name=self.sheet_name,
                        )
            else:
                raise SheetError(
                    f'No valid times provided.  Check Elapsed Time and Finish Time.',
                    workbook_name=self.workbook_name,
                    sheet_name=self.sheet_name,
                )
            # --------------------------------------------------------------
            # yardstick = competitor.get("Yardstick", None)
            # corrected = elapsed * 1000.0 / yardstick if yardstick else elapsed
            rows.append(result)
        # ==============================================================
        self.df = pd.DataFrame(rows)
        self.df = create_unique_id_index(self.df,
                                         workbook_name=self.workbook_name,
                                         sheet_name=self.sheet_name)
        # Make an outer index of the race name:
        self.df["Race No"] = self.race_no
        self.df[
            "Sheet"] = self.sheet_name  # keep a record of this in the frame.
        # Fix column order...
        NEW_COLS = ["Race No", "Sheet"]
        cols = (NEW_COLS + [c for c in self.df if c not in NEW_COLS])
        self.df = pd.DataFrame(self.df[cols])
        # Create multi-index:
        self.df = (self.df.set_index("Race No", append=True).reorder_levels(
            ["Race No", "ID"]).sort_index())  # sort does some kind of tidy.
        # --------------------------------------------------------------
        # with pd.option_context("display.max_rows", None, "display.max_columns", None, "display.width", 0, #
        #                        "display.max_colwidth", None, "display.precision", 2,
        #                        "display.expand_frame_repr", False): # yapf: disable
        #     logger.debug(f'df_race  \t= \n{self.df}')
        #     logger.debug(f'df.types \t= \n{self.df.dtypes}')
        return self.df
