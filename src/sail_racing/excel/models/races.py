from __future__ import annotations

import logging
import re
import sys
import warnings
from dataclasses import dataclass
from functools import partial
from pathlib import Path

import numpy as np
import pandas as pd

from ...utils import (SheetError, SheetWarning, check_headers,
                      create_unique_id_index, non_finish_codes,
                      normalize_sail_no)
from ..normalise import Normalise
from ..specs.base import SheetSpec
from ..specs.race import RACE
from ..validation import Validator
from ..workbook import ExcelWorkbook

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
        tpl_races = wb.get_race_sheets()
        races = [
            RaceSheet.from_df(df, wb.name, sheet_name=sheet_name)
            for sheet_name, df in tpl_races
        ]
        return cls(races)


@dataclass
class RaceSheet:
    df: pd.DataFrame
    sheet_name: str
    workbook_name: str
    SPEC: SheetSpec = RACE

    @classmethod
    def from_df(cls, df: pd.DataFrame, workbook_name: str,
                sheet_name: str) -> RaceSheet:
        cls.normalise(df, workbook_name=workbook_name, sheet_name=sheet_name)
        cls.validate(df, workbook_name=workbook_name, sheet_name=sheet_name)
        df = cls.process_race(df,
                              workbook_name=workbook_name,
                              sheet_name=sheet_name)
        return cls(df, sheet_name, workbook_name)

    @classmethod
    def normalise(
        cls,
        df: pd.DataFrame,
        workbook_name: str = "<unknown workbook>",
        sheet_name: str = "<unknown sheet>",
    ):
        Normalise.columns(df,
                          specs=cls.SPEC.columns,
                          workbook_name=workbook_name,
                          sheet_name=sheet_name)
        # Apply data normalisers:
        for spec in cls.SPEC.columns:
            if spec.normalise_data_fn:
                df[spec.name] = df[spec.name].map(
                    partial(
                        spec.normalise_data_fn,
                        workbook_name=workbook_name,  # pyright: ignore
                        sheet_name=sheet_name))  # pyright: ignore
        return

    @classmethod
    def validate(
        cls,
        df: pd.DataFrame,
        workbook_name: str = "<unknown workbook>",
        sheet_name: str = "<unknown sheet>",
    ):
        Validator.validate_columns(df,
                                   specs=cls.SPEC.columns,
                                   workbook_name=workbook_name,
                                   sheet_name=sheet_name)
        # Apply data validators:
        for spec in cls.SPEC.columns:
            if spec.validate_data_fn:
                df[spec.name] = df[spec.name].map(
                    partial(
                        spec.validate_data_fn,
                        column_name=spec.name,  # pyright: ignore
                        workbook_name=workbook_name,  # pyright: ignore
                        sheet_name=sheet_name))  # pyright: ignore
        # logger.debug(f'df \t= \n{df}')
        return

    def process(self) -> pd.DataFrame:
        """
            Load races from Excel or CSV.
            Must have: 'Sail No', 'Skipper', 'Crew', 'Club', optional 'Yardstick'.
            Does basic column names cleaning.
            """
        logger.debug(f'df.types \t= {self.df.dtypes}')
        return self.df

    @classmethod
    def process_race(
        cls,
        df_race: pd.DataFrame,
        workbook_name: str = "<unknown workbook>",
        sheet_name: str = "<unknown sheet>",
    ):
        """Calculate elapsed times,
            handle DNS/DNF/OCS, and store in self.races[race_number].
            TODO: Deal with races that go overnight and Start Time is really a datetime.
        This assumes all data is valid or None.
            """
        df_race = df_race.dropna(subset=["Sail No"
                                         ])  # drop rows without sail numbers
        #logger.debug(f'df_race_raw \t= \n{df_race_raw}')
        # --------------------------------------------------------------
        # df_race = init_df_race()
        rows = []
        for _, row in df_race.iterrows():  # Row by row...
            start_time = df_race["Start Time"].iloc[0]
            elapsed_s: float = 0
            # --------------------------------------------------------------
            result = {
                "Sail No": row["Sail No"],
                "Start Date": df_race["Start Date"].iloc[0],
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
                            workbook_name=workbook_name,
                            sheet_name=sheet_name,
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
                    with pd.option_context("display.max_rows", None,
                                           "display.max_columns", None,
                                           "display.width", 0,
                                           "display.max_colwidth", None,
                                           "display.precision", 3,
                                           "display.expand_frame_repr", False):
                        logger.debug(f'df_race_raw \t= \n{df_race}')
                    elapsed_time = row["Finish Time"] - start_time
                    result.update({
                        "Finish Time": row["Finish Time"],  #
                        "Elapsed Time": elapsed_time,
                        "Elapsed": elapsed_time.total_seconds()
                    })
                    if elapsed_s == 0:
                        raise SheetError(
                            f'Elapsed time is zero.  Check your Start and Finish Times.',
                            workbook_name=workbook_name,
                            sheet_name=sheet_name,
                        )
            else:
                raise SheetError(
                    f'No valid times provided.  Check Elapsed Time and Finish Time.',
                    workbook_name=workbook_name,
                    sheet_name=sheet_name,
                )
            # --------------------------------------------------------------
            # yardstick = competitor.get("Yardstick", None)
            # corrected = elapsed * 1000.0 / yardstick if yardstick else elapsed
            rows.append(result)
        # ==============================================================
        df_race = pd.DataFrame(rows)
        df_race = create_unique_id_index(df_race,
                                         workbook_name=workbook_name,
                                         sheet_name=sheet_name)
        # --------------------------------------------------------------
        # df_race["Start Time"] = (df_race["Start Time"].ffill()
        #                          )  # forward fill from valid cell

        # df_race["Start Date"] = df_race["Start Date"].ffill(
        # )  # forward fill from valid cell

        with pd.option_context("display.max_rows", None, "display.max_columns", None, "display.width", 0, #
                               "display.max_colwidth", None, "display.precision", 2,
                               "display.expand_frame_repr", False): # yapf: disable
            logger.debug(f'df_race  \t= \n{df_race}')
        # df_race["Valid"] = df_race["Valid"].astype("boolean") # nullable
        # Fix types coming from dict that overrided pandas types:
        df_race = df_race.astype({"Status": "str"})
        return df_race

    def parse_race_dataframe_OLD(
        self,
        competitors: pd.DataFrame,
        df_race_raw: pd.DataFrame,
        workbook_path: Path,
        sheet_name: str,
    ):
        """
            Load race from Excel, calculate elapsed/corrected times,
            handle DNS/DNF/OCS, and store in self.races[race_number].
            We convert "Start Time", "Finish Time" and "Elapsed Time" to pd.timedelta for internal consistency.
            "Start Date" becomes a pd.datetime.
            TODO: Deal with races that go overnight and Start Time is really a datetime.
            """
        workbook_name = str(workbook_path)
        # For error reporting:
        source = f", in file '{workbook_path}'"
        source += f", in sheet '{sheet_name}.'"

        # wb_path = workbook_path
        # # start_cell = pd.read_excel(wb_path, sheet_name=sheet_name)
        # # logger.debug(f'start_cell \t= \n{start_cell}')
        # # key, value = start_cell.iloc[0, 0], start_cell.iloc[0, 1]
        # # if str(key).lower() != "starttime":
        # #     raise ValueError(f"Sheet {sheet_name} A1 must be 'StartTime'")
        # df_race_raw = pd.read_excel(wb_path, sheet_name=sheet_name)

        # logger.debug(f'competitors.iloc[0] \t= \n{competitors.iloc[0]}')
        # Drop completely empty rows
        df_race_raw = df_race_raw.dropna(how="all")
        # If only headers remain (no real data)
        if len(df_race_raw) <= 1:
            warnings.warn(SheetWarning(
                f'Skipping sheet "{sheet_name}"; it contains only column headers',
                workbook_name=workbook_name,
                sheet_name=sheet_name),
                          stacklevel=2)
            return pd.DataFrame()  # test with if df.empty
        # --------------------------------------------------------------
        expected_headers = [
            "Start Date",
            "Start Time",
            "Sail No",
            "Finish Time",
            "Elapsed Time",
        ]
        if check_headers(df_race_raw,
                         expected_headers,
                         workbook_path,
                         sheetname=sheet_name):
            pass  # exit(1)
        Normalise.columns(df_race_raw,
                          specs=RACE.columns,
                          workbook_name=workbook_name,
                          sheet_name=sheet_name)
        Validator.validate_columns(df_race_raw,
                                   specs=RACE.columns,
                                   workbook_name=workbook_name,
                                   sheet_name=sheet_name)
        # st_value = df_race_raw["Start Time"].iloc[0]
        # start_time = datetime.strptime(str(st_value), "%H:%M:%S")
        # start_time: pd.Timedelta = pd.to_timedelta(pd.to_datetime(st_value.dt.strftime('%H:%M:%S')))
        start_time = excel_to_timedelta(df_race_raw["Start Time"].iloc[0])
        sd_value = df_race_raw["Start Date"].iloc[0]
        start_date = pd.to_datetime(
            sd_value)  # robust works on day month year.
        #start_date = pd.to_datetime(df_race_raw["Start Date"], dayfirst=True, errors="coerce").dt.strftime("%d/%m/%Y")
        # --------------------------------------------------------------
        # Normalise Sail No:
        #df_race_raw["Sail No"] = df_race_raw["Sail No"].astype(str)
        df_race_raw['Sail No'] = df_race_raw['Sail No'].apply(
            normalize_sail_no)
        # Drop any rows without a valid Sail No:
        df_race_raw = df_race_raw.dropna(subset=["Sail No"])
        #logger.debug(f'df_race_raw \t= \n{df_race_raw}')
        # --------------------------------------------------------------
        df_race = init_df_race()
        rows = []
        for _, row in df_race_raw.iterrows():  # Row by row...
            # --------------------------------------------------------------
            sail_no_norm = normalize_sail_no(row["Sail No"])
            # logger.debug(f'sail_no_norm                \t= "{sail_no_norm}"')
            # logger.debug(f'competitors["Sail No"] \t= \n{competitors["Sail No"]}')
            # Look up matching competitor:
            matches = competitors[
                # competitors["Sail No"].astype(str).str.strip().str.upper() == sail_no_norm
                competitors["Sail No"] == sail_no_norm]
            if matches.empty:
                logger.error(
                    f'\n⚠️ No competitor found matching Sail No: \"{row["Sail No"]}\" in \"{sheet_name}\".'
                )
                # KeyError(f'No competitor found for Sail No \"{row["Sail No"]}\"')
                with pd.option_context("display.max_rows", None,
                                       "display.max_columns", None,
                                       "display.width", 0,
                                       "display.max_colwidth", None,
                                       "display.precision", 3,
                                       "display.expand_frame_repr", False):
                    logger.debug(f'competitors \t= \n{competitors}')
                    logger.debug(f'row \t= \n{row}')
                    logger.debug(f'df_race_raw \t= \n{df_race_raw}')
                exit(1)
            if len(matches) > 1:
                raise KeyError(
                    f'Sail No must be unique! Matching Sail No \'{competitors["Sail No"]}\''
                )
            competitor = matches.iloc[0]
            # --------------------------------------------------------------
            result = {
                "Sail No": competitor["Sail No"],
                "Start Time": start_time,
                "Start Date": start_date,
            }
            elapsed_str: str = str(row["Elapsed Time"]).strip().upper(
            )  # may be a time or "DNS" etc.
            finish_str: str = str(row["Finish Time"]).strip().upper(
            )  # may be a time or "DNS" etc.
            elapsed_s: float = 0
            # --------------------------------------------------------------
            # If elapsed time data is provided it has priority.  Otherwise we use "Finish Time":
            if pd.notna(elapsed_str) and elapsed_str not in {"", "NAN"}:
                if elapsed_str in non_finish_codes:
                    result.update({
                        "Status": elapsed_str,
                        "Valid": False,
                        "Finish Time": pd.NaT,
                        "Elapsed Time": pd.NaT,
                        "Elapsed": np.nan
                    })
                else:
                    # elapsed_str = elapsed_str.split()[-1]
                    elapsed_td = self.excel_to_timedelta(row["Elapsed Time"])
                    elapsed_s = elapsed_td.total_seconds()
                    #t = datetime.strptime(elapsed_str, "%H:%M:%S")
                    # elapsed_s = t.hour * 3600 + t.minute * 60 + t.second
                    assert elapsed_s != 0, "Elapsed == 0!"
                    if elapsed_s == 0:
                        s = f'⚠️ Data entry error.  Elapsed time equals zero for Boat {row["Sail No"]}'
                        logger.error(f'\n{s}{source}')
                        exit(1)
                    # elapsed_time = timedelta(seconds=elapsed_s)
                    finish_time = start_time + elapsed_td
                    result.update({
                        "Valid": True,
                        "Status": "OK",
                        "Finish Time": finish_time,
                        "Elapsed Time": elapsed_td,
                        "Elapsed": elapsed_s
                    })
            else:  # Check finish time instead:
                if finish_str in non_finish_codes:
                    result.update({
                        "Status": finish_str,
                        "Valid": False,
                        "Finish Time": pd.NaT,
                        "Elapsed Time": pd.NaT,
                        "Elapsed": np.nan
                    })
                else:
                    # finish_str = finish_str.split()[-1]  # 0 DAYS H:M:S -> '14:24:12'
                    # finish_time = datetime.strptime(finish_str, "%H:%M:%S")
                    with pd.option_context("display.max_rows", None,
                                           "display.max_columns", None,
                                           "display.width", 0,
                                           "display.max_colwidth", None,
                                           "display.precision", 3,
                                           "display.expand_frame_repr", False):
                        logger.debug(f'df_race_raw \t= \n{df_race_raw}')
                    finish_time = excel_to_timedelta(
                        df_race_raw["Finish Time"].iloc[0])
                    elapsed_time = finish_time - start_time
                    elapsed_s: float = elapsed_time.total_seconds()
                    result.update({
                        "Finish Time": finish_time,  #
                        "Elapsed Time": elapsed_time,
                        "Elapsed": elapsed_s
                    })
                    # result.update({"Finish Time": pd.to_datetime(row["Finish Time"], format="%H:%M:%S", errors="coerce"), #
                    #                "Elapsed Time": elapsed_time, "Elapsed": elapsed_s})
                    # assert elapsed_s != 0, f'Elapsed == 0!.  Finish = {finish_time}. Start = {start_time}'
                    if elapsed_s == 0:
                        s = f'⚠️ Data entry error.  Elapsed time equals zero for Boat {row["Sail No"]}'
                        logger.error(f'\n{s}{source}')
                        exit(1)

            # --------------------------------------------------------------
            # yardstick = competitor.get("Yardstick", None)
            # corrected = elapsed * 1000.0 / yardstick if yardstick else elapsed
            rows.append(result)
        df_race = pd.concat([df_race, pd.DataFrame(rows)], ignore_index=True)
        df_race["Start Time"] = (df_race["Start Time"].ffill()
                                 )  # forward fill from valid cell

        df_race["Start Date"] = df_race["Start Date"].ffill(
        )  # forward fill from valid cell
        # with pd.option_context("display.max_rows", None, "display.max_columns", None, "display.width", 0, #
        #                        "display.max_colwidth", None, "display.precision", 2,
        #                        "display.expand_frame_repr", False):
        #     logger.debug(f'df_race  \t= \n{df_race}')
        # df_race["Valid"] = df_race["Valid"].astype("boolean") # nullable
        # Fix types coming from dict that overrided pandas types:
        df_race = df_race.astype({"Status": "str"})
        return df_race

    def read_races_from_workbook_OLD(self, df_competitors: pd.DataFrame,
                                     workbook_path: Path):
        """Load valid race sheets from the workbook."""
        xls = pd.ExcelFile(workbook_path)
        races = []
        skip_pattern = re.compile(r"^(Competitors|Discards|Notes|Comments)",
                                  re.IGNORECASE)
        race_pattern = re.compile(r"^Race\s*\d+$", re.IGNORECASE)
        for sheet_name in xls.sheet_names:
            # Only consider sheets that look like "Race 1", "Race 2", etc.
            if skip_pattern.match(sheet_name.strip()):
                continue
            if not race_pattern.match(sheet_name.strip()):
                logger.error(
                    f"\n⚠️ Skipping \"{sheet_name}\": invalid race/sheet name in workbook \"{workbook_path}\".\n Should be one race per sheet with the sheet names: Race 1, Race 2, etc."
                )
                continue
            df_race_raw = pd.read_excel(xls, sheet_name=sheet_name)
            df_race = self.parse_race_dataframe(df_competitors, df_race_raw,
                                                workbook_path, sheet_name)
            if df_race.empty:
                continue
            races.append(df_race)
            create_unique_id_index(df_race,
                                   workbook_path,
                                   sheet_name=sheet_name)
            df_race.insert(0, "ID",
                           df_race.pop("ID"))  # move ID column after "Race No"
            print(f"✅ Added \"{sheet_name}\" with {len(df_race) - 1} entries.")
        if not races:
            logger.error(
                f'\n⚠️ No valid race sheets found in workbook "{workbook_path}"!'
            )
        return races
