"""Details of a boat including all it states along a track."""
from __future__ import annotations

import logging
import sys
from datetime import datetime

#import numpy as np  # Note: type is np.ndarray
import pandas as pd

from .raceresult import RaceResult

# from fair_sail_racing.main import RaceResult

# from typing import TYPE_CHECKING
# ##############################################################
logger = logging.getLogger(__name__)
handler = logging.StreamHandler(sys.stdout)
formatter_str: str = '%(levelname)-8s:%(filename)-15s:%(lineno)4d: %(funcName)-12s: %(message)s'
formatter = logging.Formatter(formatter_str)
handler.setFormatter(formatter)
logger.addHandler(handler)
logger.setLevel(logging.DEBUG)  # DEBUG, INFO, WARNING, ERROR
# ##############################################################


class ExcelRaceImporter:

    def __init__(self, register):
        self.competitors = register.competitors

    def import_race(self, race_number: int, workbook: str, sheet_name: str):
        # read start time from first cell
        start_time_cell = pd.read_excel(workbook,
                                        sheet_name=sheet_name,
                                        header=None,
                                        nrows=1)
        key, value = start_time_cell.iloc[0, 0], start_time_cell.iloc[0, 1]
        if str(key).lower() != "starttime":
            raise ValueError("Cell A1 must contain 'StartTime'")
        start_time = datetime.strptime(str(value), "%H:%M:%S")

        df = pd.read_excel(workbook, sheet_name=sheet_name, skiprows=1)
        results = []
        penalties = []  # holds DNS/DNF etc.

        for _, row in df.iterrows():
            sail = str(row["Sail No"]).strip()
            finish_str = str(row["Finish Time"]).strip().upper()

            comp = self.competitors.get(sail)
            if not comp:
                print(f"⚠️ Sail number {sail} not in register")
                continue

            result = RaceResult(race_number=race_number,
                                start_time=start_time,
                                yardstick=comp.yardstick)

            if finish_str in {"DNS", "DNF", "OCS"}:
                result.status = finish_str
                penalties.append(result)
                comp.add_race_result(result)
                continue

            finish = datetime.strptime(finish_str, "%H:%M:%S")
            result.finish_time = finish
            result.compute_times()
            results.append((sail, result.corrected))
            comp.add_race_result(result)

        # sort finishers and assign positions
        results.sort(key=lambda r: r[1])
        for pos, (sail, _) in enumerate(results, start=1):
            r = self.competitors[sail].race_results[race_number]
            r.position = pos
            r.points = pos

        # determine penalty points (finishers + 1)
        penalty_points = len(results) + 1
        for r in penalties:
            r.points = penalty_points
