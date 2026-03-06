"""Details of a boat including all it states along a track."""
from __future__ import annotations

import logging
import sys
from dataclasses import dataclass, field

#import numpy as np  # Note: type is np.ndarray
import pandas as pd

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


@dataclass
class RaceResult:
    race_no: int
    df: pd.DataFrame # = field(init=False) # one row dataframe.

    def __post_init__(self) -> None:
        # self.df = pd.DataFrame([{
        #     "Race": pd.Series(dtype=pd.Int64Dtype()),  # nullable integer pd.Series(dtype="int"),
        #     "Sail No": pd.Series(dtype="str"),
        #     "Boat Name": pd.Series(dtype="str"),
        #     "Skipper": pd.Series(dtype="str"),
        #     "Crew": pd.Series(dtype="str"),
        #     "Club": pd.Series(dtype="str"),
        #     "Start Time": pd.Series(dtype="datetime64[ns]"),
        #     "Finish Time": pd.Series(dtype="datetime64[ns]"),
        #     "Elapsed": pd.Series(dtype="float"),
        #     "Corrected": pd.Series(dtype="float"),
        #     "Points": pd.Series(dtype="float"),
        #     "Position": pd.Series(dtype="int"),
        #     "Status": pd.Series(dtype="str"),
        # }])

    # """Represents a single race’s results as a DataFrame."""
    # def __init__(self, race_no, df_results):
    #     self.race_no = race_no
    #     self.df = df_results  # columns like Sail No, Skipper, Points, etc.

    @classmethod
    def from_excel(cls, race_no, workbook, sheet_name):
        df = pd.read_excel(workbook, sheet_name=sheet_name)
        df["Race"] = race_no
        return cls(race_no, df)

    def as_dataframe(self):
        return self.df

    def compute_times(self):
        if self.df["finish_time"].iloc[0] and self.df["start_time"].iloc[0]:
            self.df["elapsed"] = (self.df["finish_time"] - self.df["start_time"]).total_seconds()
            # self.df["corrected"] = (self.df["elapsed"] * 1000.0 / self.yardstick if self.yardstick else self.elapsed)
        else:
            self.elapsed = None
            # self.corrected = None
