from __future__ import annotations

import logging
import sys
from dataclasses import dataclass
import warnings
from tabulate import tabulate

import numpy as np
import pandas as pd
from pandas.io.stata import _pad_bytes

from ...utils import (SheetError, SheetWarning, create_unique_id_index,
                      order_columns, race_cols_order)
from ...code_specs import scoring_codes, CODE_SPECS
from ..specs.race import RACE
from ..workbook import ExcelWorkbook
from .base import Sheet
from .competitors import CompetitorsSheet
from ...columns.semantic import canonical
from ...columns.canonical import Col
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
    # Need competitors to validate race participants!

    @classmethod
    def from_workbook(cls, wb: ExcelWorkbook,
                      competitors: CompetitorsSheet) -> RaceSheets:
        races_data = wb.get_race_sheets()
        races = [
            RaceSheet.from_df(df,
                              i,
                              competitors,
                              wb.name,
                              sheet_name=sheet_name)
            for i, sheet_name, df in races_data
        ]
        return cls(races)


@dataclass
class RaceSheet(Sheet):
    race_no: int  # 1...N races in order
    competitors: CompetitorsSheet

    def __post_init__(self):
        super().__post_init__()  # do normalisation and validation
        # self.process()

    @classmethod
    def from_df(cls, df: pd.DataFrame, race_no: int,
                competitors: CompetitorsSheet, workbook_name: str,
                sheet_name: str) -> RaceSheet:
        return cls(df,
                   workbook_name,
                   sheet_name=sheet_name,
                   SPEC=RACE,
                   race_no=race_no,
                   competitors=competitors)

    def validate(self):
        super().validate()
        self.validate_race()
        # with pd.option_context("display.max_rows", 10, "display.max_columns", None, "display.width", 0, "display.max_colwidth", None, "display.precision", 3, "display.expand_frame_repr", False): # yapf: disable
        #     logger.debug(f'self.df \t= \n{self.df}')
        self.validate_race_competitors()


    # def validate_OLD(self):
    #     super().validate()
    #     self.df = create_unique_id_index(self.df,
    #                                      workbook_name=self.workbook_name,
    #                                      sheet_name=self.sheet_name)
    #     include_mask = self.competitors.df["Include"] == True
    #     logger.warning('FIXME: This belongs elsewhere.')
    #     # logger.debug(f'include_mask  \t= \n{include_mask }')
    #     if not include_mask.any():
    #         logger.error(
    #             f'No Competitors included!  Competitors = \n{self.df}')
    #     # ==============================================================
    #     expected_ids = set(
    #         self.competitors.df.index[self.competitors.df[canonical(
    #             Col.INCLUDE)]])
    #     all_known_ids = set(self.competitors.df.index)
    #     present_ids = set(self.df.index)  # assuming ID is the index
    #     #
    #     missing_ids = expected_ids - present_ids  # should be counted but missing from race.
    #     new_unknown_ids = present_ids - all_known_ids  # seen for the first time in this race.  Perhaps an error!
    #     non_counted_ids = present_ids - expected_ids  # These shouldn't be counted.

    #     # ==============================================================
    #     if non_counted_ids:
    #         # Score as Not Counted.
    #         # self.df.loc[list(non_counted_ids),
    #         #             canonical(Col.ELAPSED_TIME)] = CODE["NOT_REGISTERED"]  # Not Counted
    #         self.df.loc[list(non_counted_ids),
    #                     canonical(Col.STATUS)] = CODE["NOT_REGISTERED"]  # Not Counted
    #         logger.warning('FIXME: This fails??')
    #         self.df.loc[list(non_counted_ids), Col.VALID] = False  # Not Counted

    #     # ==============================================================
    #     if missing_ids:
    #         logger.warning(
    #             "Race %s: %d expected competitors missing: %s",
    #             self.race_no,
    #             len(missing_ids),
    #             sorted(missing_ids),
    #         )
    #         warnings.warn(
    #             SheetWarning(
    #                 f'Expected competitors are missing from Race {self.race_no}.\n'
    #                 f'  The {len(missing_ids)} missing competitor(s) are: {sorted(missing_ids)}.\n'
    #                 f'  They will be awarded "DNC" for this race.',
    #                 workbook_name=self.workbook_name,
    #                 sheet_name=self.sheet_name,
    #             ),
    #             stacklevel=2,
    #         )
    #         # --------------------------------------------------------------
    #         # Create race entry from competitor data!
    #         # index = missing competitor IDs
    #         idx = self.competitors.df.index.intersection(missing_ids)
    #         # logger.debug(f'idx \t= \n{idx}')
    #         # sail numbers indexed by ID
    #         sail_nos = self.competitors.df.loc[idx, canonical(Col.SAIL_NO)]
    #         # build rows for df_races
    #         df_new = pd.DataFrame(
    #             {
    #                 canonical(Col.SAIL_NO):
    #                 sail_nos,
    #                 canonical(Col.ELAPSED_TIME):
    #                 "DNC",
    #                 canonical(Col.COMMENT):
    #                 "Missing entry for this competitor added!",
    #             },
    #             index=idx,
    #         )
    #         self.df = pd.concat([self.df, df_new])

    #     # ==============================================================
    #     # Extra boats or not included boats are in this race.
    #     if new_unknown_ids:
    #         extra_sailnos = list(self.df.loc[list(new_unknown_ids),
    #                                          canonical(Col.SAIL_NO)])
    #         logger.warning(
    #             "Race %s: %d unrecognised competitors present: %s",
    #             self.race_no,
    #             len(new_unknown_ids),
    #             sorted(new_unknown_ids),
    #         )
    #         warnings.warn(
    #             SheetWarning(
    #                 f'Extra unrecognised competitors participated in Race {self.race_no}.\n'
    #                 # f'  The {len(extra_ids)} extra competitor(s) IDs are: {sorted(extra_ids)}.\n'
    #                 f'  The {len(new_unknown_ids)} extra competitor(s) Sail Nos are: {extra_sailnos}.',
    #                 workbook_name=self.workbook_name,
    #                 sheet_name=self.sheet_name,
    #             ),
    #             stacklevel=2,
    #         )
    #         # Score as Not Scored:
    #         self.df.loc[list(new_unknown_ids), Col.STATUS] = CODE["NOT_REGISTERED"]  # Not Counted
    #         self.df.loc[list(new_unknown_ids), Col.VALID] = False
    #         # self.df.loc[list(new_unknown_ids),
    #         #             canonical(Col.ELAPSED_TIME)] = CODE["NOT_REGISTERED"]  # Not Counted
    #         # Create matching entry in self.competitors.df
    #         idx = list(new_unknown_ids)
    #         sail_nos = self.df.loc[idx, canonical(Col.SAIL_NO)]
    #         df_new = pd.DataFrame(
    #             {
    #                 canonical(Col.SAIL_NO): sail_nos,
    #                 canonical(Col.BOAT_NAME): "[Unknown CHECK YOUR DATA!]",
    #                 canonical(Col.HELM): "[Unknown CHECK YOUR DATA!]",
    #                 canonical(Col.CREW): "[Unknown CHECK YOUR DATA!]",
    #                 canonical(Col.CLUB): "[Unknown CHECK YOUR DATA!]",
    #                 canonical(Col.PRE_SERIES_HANDICAP): 1.0,
    #                 canonical(Col.PRE_SERIES_HANDICAP_CONFIDENCE): "Zero",
    #                 canonical(Col.INCLUDE): False,
    #                 canonical(Col.MEMBER): False,
    #                 canonical(Col.COMMENT):
    #                 f"Missing entry for this competitor added from sheet {self.sheet_name}!",
    #             },
    #             index=idx,  # type: ignore
    #         )               # yapf: disable
    #         self.competitors.df = pd.concat([self.competitors.df, df_new])

    #         # with pd.option_context("display.max_rows", 10, "display.max_columns", None, "display.width", 0, "display.max_colwidth", None, "display.precision", 3, "display.expand_frame_repr", False): # yapf: disable
    #         #     logger.debug(f'self.df \t= \n{self.df}')
    #         #     logger.debug(f'self.competitors.df \t= \n{self.competitors.df}')
    #         #     logger.debug(f'extra_ids \t= {extra_ids}')

    #     # logger.debug(f'missing_ids \t= \n{missing_ids}')
    #     # ==============================================================
    #     # with pd.option_context("display.max_rows", 10, "display.max_columns", None, "display.width", 0, "display.max_colwidth", None, "display.precision", 3, "display.expand_frame_repr", False): # yapf: disable
    #     #     logger.debug(f'self.competitors.df \t= \n{self.competitors.df}')
    #     #     logger.debug(f'extra_ids \t= {new_unknown_ids}')
    #     #     logger.debug(f'self.df \t= \n{self.df}')
    #     #     logger.debug(f'missing_ids \t= \n{missing_ids}')
    #     return

    # def process_OLD(self):
    #     """Calculate elapsed times and related times.
    #     TODO: Deal with races that go overnight and Start Time is really a datetime.
    #     This assumes all data is valid or None.
    #         """
    #     self.df = self.df.dropna(subset=[canonical(Col.SAIL_NO)
    #                                      ])  # drop rows without sail numbers
    #     #logger.debug(f'df_race_raw \t= \n{df_race_raw}')
    #     # --------------------------------------------------------------
    #     # df_race = init_df_race()
    #     rows = []
    #     for _, row in self.df.iterrows():  # Row by row...
    #         start_time = self.df[canonical(Col.START_TIME)].iloc[0]
    #         elapsed_s: float = 0
    #         # --------------------------------------------------------------
    #         result = {
    #             "Sail No": row[canonical(Col.SAIL_NO)],
    #             "Start Date": self.df[canonical(Col.START_DATE)].iloc[0],
    #             "Start Time": start_time,
    #         }
    #         # --------------------------------------------------------------
    #         # If elapsed time data is provided it has priority.  Otherwise we use "Finish Time":
    #         if not bool(pd.isna(row["Elapsed Time"])): # row["Elapsed Time"] is not None:
    #             if isinstance(row["Elapsed Time"], str):
    #                 #if pd.notna(elapsed_str) and elapsed_str not in {"", "NAN"}:
    #                 #if row["Elapsed Time"] in scoring_codes(is_RRS_only=True):
    #                 result.update({
    #                     "Valid": False,
    #                     "Status": row["Elapsed Time"],
    #                     "Finish Time": pd.NaT,
    #                     "Elapsed Time": pd.NaT,
    #                     "Elapsed": np.nan
    #                 })
    #             else:
    #                 if row["Elapsed Time"].total_seconds() == 0:  # type: ignore yapf: disable
    #                     raise SheetError(
    #                         f'Can\'t have elapsed time of zero in column "Elapsed Time".',
    #                         workbook_name=self.workbook_name,
    #                         sheet_name=self.sheet_name,
    #                     )
    #                 result.update({
    #                     "Valid": True,
    #                     "Status": "OK",
    #                     "Finish Time": start_time + row["Elapsed Time"],
    #                     "Elapsed Time": row["Elapsed Time"],
    #                     "Elapsed": row["Elapsed Time"].total_seconds()  # type: ignore
    #                 }) # yapf: disable
    #         elif not bool(pd.isna(row["Finish Time"])):
    #             if isinstance(row["Finish Time"], str):
    #                 result.update({
    #                     "Valid": False,
    #                     "Status": row["Finish Time"],
    #                     "Finish Time": pd.NaT,
    #                     "Elapsed Time": pd.NaT,
    #                     "Elapsed": np.nan
    #                 })
    #             else:
    #                 elapsed_time = row["Finish Time"] - start_time
    #                 elapsed_s = elapsed_time.total_seconds()
    #                 result.update({
    #                     "Valid": True,
    #                     "Status": "OK",
    #                     "Finish Time": row["Finish Time"],  #
    #                     "Elapsed Time": elapsed_time,
    #                     "Elapsed": elapsed_s
    #                 })
    #                 if elapsed_s <= 0:
    #                     logger.debug(f'row["Finish Time"] \t= {row["Finish Time"]}')
    #                     logger.debug(f'start_time   \t= {start_time}')
    #                     logger.debug(f'elapsed_time \t= {elapsed_time}')
    #                     raise SheetError(
    #                         f'Elapsed time is negative or zero.  Check your Start and Finish Times.\n'
    #                         f'Start time: {start_time}.  Finish time {row["Finish Time"]}.',
    #                         workbook_name=self.workbook_name,
    #                         sheet_name=self.sheet_name,
    #                     )
    #         else:
    #             raise SheetError(
    #                 f'No valid times provided.  Check Elapsed Time and Finish Time.',
    #                 workbook_name=self.workbook_name,
    #                 sheet_name=self.sheet_name,
    #             )
    #         # --------------------------------------------------------------
    #         # yardstick = competitor.get("Yardstick", None)
    #         # corrected = elapsed * 1000.0 / yardstick if yardstick else elapsed
    #         rows.append(result)
    #         #
    #         # with pd.option_context("display.max_rows", 10, "display.max_columns", None, "display.width", 0, "display.max_colwidth", None, "display.precision", 3, "display.expand_frame_repr", False): # yapf: disable
    #         #     logger.debug(f'rows \t= \n{rows}')
    #     # ==============================================================
    #     self.df = pd.DataFrame(rows)
    #     # with pd.option_context("display.max_rows", 10, "display.max_columns", None, "display.width", 0, "display.max_colwidth", None, "display.precision", 3, "display.expand_frame_repr", False): # yapf: disable
    #     #     logger.debug(f'self.df \t= \n{self.df}')
    #     self.df = create_unique_id_index(self.df,
    #                                      workbook_name=self.workbook_name,
    #                                      sheet_name=self.sheet_name)
    #     # Make an outer index of the race name:
    #     self.df["Race No"] = self.race_no
    #     self.df[
    #         "Sheet"] = self.sheet_name  # keep a record of this in the frame.
    #     # Fix column order...
    #     NEW_COLS = ["Race No", "Sheet"]
    #     cols = (NEW_COLS + [c for c in self.df if c not in NEW_COLS])
    #     self.df = pd.DataFrame(self.df[cols])
    #     # Create multi-index:
    #     self.df = (self.df.set_index("Race No", append=True).reorder_levels(
    #         ["Race No", "ID"]).sort_index())  # sort does some kind of tidy.
    #     self.df = order_columns(self.df, race_cols_order)  # tidy
    #     # --------------------------------------------------------------
    #     # with pd.option_context("display.max_rows", None, "display.max_columns", None, "display.width", 0, #
    #     #                        "display.max_colwidth", None, "display.precision", 2,
    #     #                        "display.expand_frame_repr", False): # yapf: disable
    #     #     logger.debug(f'df_race  \t= \n{self.df}')
    #     #     logger.debug(f'df.types \t= \n{self.df.dtypes}')
    #     return self.df


    def validate_race(self):
        """Try to do minimal validate and fast fail on error.
        Fixes types.
        Ensures we have a valid Elapsed Time if possible.
        Converts frame to multi-index for processing and combining with Competitors.
        This assumes all data is valid or None.
        """
        self.df = self.df.dropna(subset=[canonical(Col.SAIL_NO)
                                         ]).copy()  # drop rows without sail numbers
        #logger.debug(f'df_race_raw \t= \n{df_race_raw}')

        # --------------------------------------------------------------
        # logger.debug(f'self.df.types \t= \n{self.df.dtypes}')
        # Fix types and initialise:
        self.df[Col.START_DATE] = self.df[Col.START_DATE].iloc[0]         # force fill whole column.
        first = self.df[Col.START_TIME].iloc[0]
        if pd.notna(first):     # ensure type doesn't change to datetime on fill.
            self.df[Col.START_TIME] = first
        self.df[Col.START_TIME] = pd.to_timedelta(self.df[Col.START_TIME], errors="coerce") # pyright: ignore
        self.df[Col.FINISH_TIME] = pd.to_timedelta(self.df[Col.FINISH_TIME], errors="coerce") # pyright: ignore
        self.df[Col.ELAPSED_TIME] = pd.to_timedelta(self.df[Col.ELAPSED_TIME], errors="coerce") # pyright: ignore
        self.df[Col.FINISH_CODE] = self.df[Col.FINISH_CODE].str.upper()
        self.df[Col.VALID] = False
        self.df[Col.STATUS] = "Unknown"
        self.df[Col.ELAPSED] = np.nan # 0.0
        # logger.debug(f'self.df.types \t= \n{self.df.dtypes}')
        # with pd.option_context("display.max_rows", 10, "display.max_columns", None, "display.width", 0, "display.max_colwidth", None, "display.precision", 3, "display.expand_frame_repr", False): # yapf: disable
        #     logger.debug(f'self.df \t= \n{self.df}')
        # --------------------------------------------------------------
        mask_elapsed = self.df[Col.ELAPSED_TIME].notna()
        self.df.loc[mask_elapsed, [Col.VALID, Col.STATUS]] = [True, "OK"]
        # logger.debug(f'mask_elapsed \t= \n{mask_elapsed}')
        # with pd.option_context("display.max_rows", None, "display.max_columns", None, "display.width", 0, "display.max_colwidth", None, "display.precision", 3, "display.expand_frame_repr", False): # yapf: disable
        #     logger.debug(f'self.df \t= \n{self.df}')
        # --------------------------------------------------------------
        # If FINISH_TIME and ELAPSED_TIME, data ELAPSED_TIME takes precedence:
        mask_finish = (self.df[Col.FINISH_TIME].notna() &
                       self.df[Col.START_TIME].notna() &
                       self.df[Col.ELAPSED_TIME].isna())
        # logger.debug(f'mask_finish \t= \n{mask_finish}')
        # with pd.option_context("display.max_rows", 10, "display.max_columns", None, "display.width", 0, "display.max_colwidth", None, "display.precision", 3, "display.expand_frame_repr", False): # yapf: disable
        #     logger.debug(f'self.df \t= \n{self.df}')
        # logger.debug(f'self.df.loc[mask_finish, Col.FINISH_TIME] \t= {self.df.loc[mask_finish, Col.FINISH_TIME]}')
        # logger.debug(f'self.df.loc[mask_finish, Col.START_TIME]) \t= {self.df.loc[mask_finish, Col.START_TIME]}')
        # logger.debug(f'{self.df[[Col.FINISH_TIME, Col.START_TIME, Col.ELAPSED_TIME]].dtypes}')

        self.df.loc[mask_finish, Col.ELAPSED_TIME] = (self.df.loc[mask_finish, Col.FINISH_TIME]
                                                      - self.df.loc[mask_finish, Col.START_TIME])
        self.df.loc[mask_finish, [Col.VALID, Col.STATUS]] = [True, "OK"]
        # --------------------------------------------------------------
        mask_elapsed_and_start = (self.df[Col.ELAPSED_TIME].notna() &
                        self.df[Col.START_TIME].notna())
        self.df.loc[mask_elapsed_and_start, Col.FINISH_TIME] = (self.df.loc[mask_elapsed_and_start, Col.START_TIME]
                                                      + self.df.loc[mask_elapsed_and_start, Col.ELAPSED_TIME])
        # self.df.loc[mask_elapsed, [Col.VALID, Col.STATUS]] = [True, "OK"]

        # --------------------------------------------------------------
        mask_invalid = (self.df[Col.ELAPSED_TIME].isna() &
                        self.df[Col.FINISH_CODE].isna())
        if mask_invalid.any():
            df_bad = (self.df.loc[mask_invalid, :].assign(Issue="Missing Elapsed Time and Finish Code!"))
            ERROR_COLS = [Col.SAIL_NO, Col.ELAPSED_TIME, Col.FINISH_CODE, "Issue"]
            df_bad = df_bad[ERROR_COLS]
            table_str = tabulate(
                df_bad,
                headers="keys",    # use column names
                tablefmt="grid",   # grid style with lines
                showindex=False     # include row index
            )
            # Indent the table:
            table_str = "\n".join("  " + line for line in table_str.splitlines())
            raise SheetError(
                f"No valid times provided AND no Finish Code in {len(df_bad)} row(s):\n"
                f"{table_str}",
                workbook_name=self.workbook_name,
                sheet_name=self.sheet_name,
            )
        # --------------------------------------------------------------
        mask_elapsed_present = self.df[Col.ELAPSED_TIME].notna()
        self.df.loc[mask_elapsed_present, Col.ELAPSED] = (self.df.loc[mask_elapsed_present, Col.ELAPSED_TIME]
                                                          .dt.total_seconds())
        # --------------------------------------------------------------
        mask_invalid_code = (
            self.df[Col.FINISH_CODE].notna() &
            ~self.df[Col.FINISH_CODE].isin(scoring_codes(is_RRS_only=True))
        )
        if mask_invalid_code.any():
            # Create an error DataFrame
            df_bad = (self.df.loc[mask_invalid_code, :].assign(Issue="Finish code isn't recognised!"))
            ERROR_COLS = [Col.SAIL_NO, Col.FINISH_CODE, "Issue"]
            df_bad = df_bad[ERROR_COLS]
            table_str = tabulate(
                df_bad,
                headers="keys",    # use column names
                tablefmt="grid",   # grid style with lines
                showindex=False     # include row index
            )
            table_str = "\n".join("  " + line for line in table_str.splitlines())
            raise SheetError(
                f"Invalid finish code(s) in {len(df_bad)} row(s):\n"
                # f"{df_bad.to_string(index=False)}"
                 f"{table_str}"
                ,
                workbook_name=self.workbook_name,
                sheet_name=self.sheet_name,
             )
        # --------------------------------------------------------------
        mask_valid_code = (
            self.df[Col.FINISH_CODE].notna() &
            self.df[Col.FINISH_CODE].isin(scoring_codes(is_RRS_only=True))
        )
        self.df.loc[mask_valid_code, Col.STATUS] = self.df.loc[mask_valid_code, Col.FINISH_CODE]
        self.df.loc[mask_valid_code, Col.VALID] = False

        # ==============================================================
        # Multi-Index DataFrame with Columns in order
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
        self.df = order_columns(self.df, race_cols_order)  # tidy
        # --------------------------------------------------------------
        # with pd.option_context("display.max_rows", None, "display.max_columns", None, "display.width", 0,  "display.max_colwidth", None, "display.precision", 2, "display.expand_frame_repr", False): # yapf: disable
        #     logger.debug(f'self.df  \t= \n{self.df}')
        #     logger.debug(f'self.df.types \t= \n{self.df.dtypes}')
        return self.df

    def validate_race_competitors(self):
        """Validats the race in terms of competitors.
        Did we have unregistered visitors?

        :returns: 

        """
        include_mask = self.competitors.df[Col.INCLUDE] == True
        logger.warning('FIXME: This belongs elsewhere.')
        # logger.debug(f'include_mask  \t= \n{include_mask }')
        if not include_mask.any():
            logger.error(
                f'No Competitors included!  Competitors = \n{self.df}')
        # ==============================================================
        expected_ids = set(
            self.competitors.df.index[self.competitors.df[Col.INCLUDE]])
        all_known_ids = set(self.competitors.df.index)
        # present_ids = set(self.df.index)  # assuming ID is the index
        present_ids = set(self.df.index.get_level_values("ID"))
        #
        missing_ids = expected_ids - present_ids  # should be counted but missing from race.
        new_unknown_ids = present_ids - all_known_ids  # seen for the first time in this race.  Perhaps an error!
        non_counted_ids = present_ids - expected_ids  # These shouldn't be counted.

        # for x in present_ids ^ expected_ids:   # symmetric difference
        #     print(repr(x), type(x))
        # logger.debug(f'present_ids \t= ')
        # for x in present_ids:   # symmetric difference
        #     print(repr(x), type(x))
        # logger.debug(f'expected_ids \t=')
        # for x in expected_ids:   # symmetric difference
        #     print(repr(x), type(x))
        # logger.debug(f'all_known_ids \t= \n{all_known_ids}')
        # logger.debug(f'present_ids \t= \n{present_ids}')
        # logger.debug(f'non_counted_ids \t= \n{non_counted_ids}')
        # logger.warning('FIXME: Remove PDB!')
        # import pdb; pdb.set_trace()  #### FIXME PDB #### yapf: disable

        # ==============================================================
        if non_counted_ids:
            idx = pd.IndexSlice
            race_no = self.df.index.get_level_values("Race No")[0]
            self.df.loc[
                idx[race_no, list(non_counted_ids)], Col.STATUS] = CODE_SPECS["NR"].code
            self.df.loc[
                idx[race_no, list(non_counted_ids)], Col.VALID] = False

            # race_no = self.df.index.get_level_values("Race No")[0]
            # self.df.loc[list(non_counted_ids),
            #             (race_no, Col.STATUS)] = CODE["NOT_REGISTERED"]  # Not Counted

        # ==============================================================
        if missing_ids:
            df_missing = (self.competitors.df.loc[missing_ids, :].assign(Issue="Missing from this race!"))
            ERROR_COLS = [Col.SAIL_NO, Col.BOAT_NAME, "Issue"]
            df_missing = df_missing[ERROR_COLS]
            table_str = tabulate(
                df_missing,
                headers="keys",    # use column names
                tablefmt="grid", showindex=False)
            table_str = "\n".join("  " + line for line in table_str.splitlines())
            logger.warning(
                "Race %s: %d expected competitors missing:\n%s",
                self.race_no, len(df_missing), table_str)
            warnings.warn(
                SheetWarning(
                    f'Expected competitors are missing from Race {self.race_no}.\n'
                    f'  The {len(missing_ids)} missing competitor(s) are:\n{table_str}\n'
                    f'  They will be awarded "DNC" for this race.',
                    workbook_name=self.workbook_name,
                    sheet_name=self.sheet_name,
                ),
                stacklevel=2,
            )
            # --------------------------------------------------------------
            # Create race entry from competitor data!
            # index = missing competitor IDs
            idx = self.competitors.df.index.intersection(missing_ids)
            # logger.debug(f'idx \t= \n{idx}')
            # sail numbers indexed by ID
            sail_nos = self.competitors.df.loc[idx, canonical(Col.SAIL_NO)]
            # build rows for df_races
            logger.warning('FIXME: Change Elapsed to pd.nan')
            df_new = pd.DataFrame(
                {
                    canonical(Col.SAIL_NO): sail_nos,
                    canonical(Col.ELAPSED_TIME): pd.NaT, # "DNC",      # pd.nan, OLD
                    Col.FINISH_CODE: "DNC",
                    Col.COMMENT:
                    "Missing entry for this competitor added!",
                },
                index=idx,
            )                   # yapf: disable
            self.df = pd.concat([self.df, df_new])

        # ==============================================================
        # Extra boats or not included boats are in this race.
        if new_unknown_ids:
            extra_sailnos = list(self.df.loc[list(new_unknown_ids),
                                             canonical(Col.SAIL_NO)])
            logger.warning(
                "Race %s: %d unrecognised competitors present: %s",
                self.race_no,
                len(new_unknown_ids),
                sorted(new_unknown_ids),
            )
            warnings.warn(
                SheetWarning(
                    f'Extra unrecognised competitors participated in Race {self.race_no}.\n'
                    # f'  The {len(extra_ids)} extra competitor(s) IDs are: {sorted(extra_ids)}.\n'
                    f'  The {len(new_unknown_ids)} extra competitor(s) Sail Nos are: {extra_sailnos}.',
                    workbook_name=self.workbook_name,
                    sheet_name=self.sheet_name,
                ),
                stacklevel=2,
            )
            # Score as Not Counted.
            self.df.loc[list(new_unknown_ids), Col.STATUS] = CODE["NOT_REGISTERED"]  # Not Counted
            self.df.loc[list(new_unknown_ids), Col.VALID] = False
            # self.df.loc[list(new_unknown_ids),
            #             canonical(Col.ELAPSED_TIME)] = CODE["NOT_REGISTERED"]  # Not Counted
            # self.df.loc[list(new_unknown_ids), Col.VALID] = False
            # Create matching entry in self.competitors.df
            idx = list(new_unknown_ids)
            sail_nos = self.df.loc[idx, canonical(Col.SAIL_NO)]
            df_new = pd.DataFrame(
                {
                    canonical(Col.SAIL_NO): sail_nos,
                    canonical(Col.BOAT_NAME): "[Unknown CHECK YOUR DATA!]",
                    canonical(Col.HELM): "[Unknown CHECK YOUR DATA!]",
                    canonical(Col.CREW): "[Unknown CHECK YOUR DATA!]",
                    canonical(Col.CLUB): "[Unknown CHECK YOUR DATA!]",
                    canonical(Col.PRE_SERIES_HANDICAP): 1.0,
                    canonical(Col.PRE_SERIES_HANDICAP_CONFIDENCE): "Zero",
                    canonical(Col.INCLUDE): False,
                    canonical(Col.MEMBER): False,
                    canonical(Col.COMMENT):
                    f"Missing entry for this competitor added from sheet {self.sheet_name}!",
                },
                index=idx,  # type: ignore
            )               # yapf: disable
            self.competitors.df = pd.concat([self.competitors.df, df_new])

            # with pd.option_context("display.max_rows", 10, "display.max_columns", None, "display.width", 0, "display.max_colwidth", None, "display.precision", 3, "display.expand_frame_repr", False): # yapf: disable
            #     logger.debug(f'self.df \t= \n{self.df}')
            #     logger.debug(f'self.competitors.df \t= \n{self.competitors.df}')
            #     logger.debug(f'extra_ids \t= {extra_ids}')

        # logger.debug(f'missing_ids \t= \n{missing_ids}')
        # ==============================================================
        # with pd.option_context("display.max_rows", 10, "display.max_columns", None, "display.width", 0, "display.max_colwidth", None, "display.precision", 3, "display.expand_frame_repr", False): # yapf: disable
        #     logger.debug(f'self.competitors.df \t= \n{self.competitors.df}')
        #     logger.debug(f'extra_ids \t= {new_unknown_ids}')
        #     logger.debug(f'self.df \t= \n{self.df}')
        #     logger.debug(f'missing_ids \t= \n{missing_ids}')
        return
