import logging
import sys
from dataclasses import dataclass

import pandas as pd

from ..series import Series
from .base import Exporter
from ..utils import non_finish_codes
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
class SailWaveImportExporter(Exporter):
    """Exports simplified Excel file for import into another system."""
    filename: str = "sailwave_import_ready.csv"

    def export(self, series: Series):
        df_races: pd.DataFrame = series.df_races.copy()
        df_races = df_races.drop(columns=["Sail No"])
        df: pd.DataFrame = pd.merge(series.df_competitors,
                                    df_races,
                                    left_index=True,
                                    right_index=True)
        df = df.reset_index()  # flatten multiindex
        # Clean up times to just HH:MM:SS:
        for col in ["Start Time", "Finish Time", "Elapsed Time"]:
            df[col] = df[col].where(df[col].notna(), df["Status"])
            df[col] = df[col].apply(lambda x: str(x).split()[-1]
                                    if pd.notna(x) else "")
        df = df.rename(
            columns={
                "Race No": "RaceNo",
                "Sail No": "SailNo",
                "Start Date": "RaceDate",
                "Start Time": "Start",
                "Finish Time": "Finish",
                "Boat Name": "Boat",
                "Skipper": "HelmName",
                "Crew": "CrewName",
            })
        # with pd.option_context("display.max_rows", None, "display.max_columns", None, "display.width", 0, "display.max_colwidth", None, "display.precision", 3, "display.expand_frame_repr", False): # yapf: disable
        #     logger.debug(f'df \t= \n{df}')
        df["Class"] = "Tasar"
        df["Fleet"] = "Scratch"
        df["RaceRating"] = 1000

        sailwave_cols = [
            "Fleet",
            "Class",
            "Boat",
            "SailNo",
            "Club",
            "HelmName",
            "CrewName",
            # "RaceRating",
            "RaceNo",
            "RaceDate",
            "Start",
            "Finish",
        ]
        df = pd.DataFrame(df[sailwave_cols])
        df["FinishWithCodes"] = df["Finish"].copy()
        df["Finish"] = df["Finish"].replace(non_finish_codes, pd.NA)
        path = self._path(f"{self.filename}")
        df.to_csv(path, index=False)
        # with pd.option_context("display.max_rows", None, "display.max_columns", None, "display.width", 0, "display.max_colwidth", None, "display.precision", 3,
        #                        "display.expand_frame_repr", False):
        #     logger.debug(f'df for export \t= \n{df}')
        return path
