import logging
import sys
from dataclasses import dataclass

import pandas as pd

from ...columns.canonical import Col
from ...series import Series
from ...utils import format_time
from .base import Exporter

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
    """Exports CSV for import into SailWave."""
    filename: str = "sailwave_import_ready.csv"

    def export(self, series: Series):
        df_races: pd.DataFrame = series.race_results.scratch.df_analysis.copy()
        df_races = df_races.drop(columns=[Col.SAIL_NO])
        df: pd.DataFrame = pd.merge(series.df_competitors,
                                    df_races,
                                    left_index=True,
                                    right_index=True)
        df = df.reset_index()  # flatten multiindex
        df = df.astype(object).fillna("")
        # Clean up times to just HH:MM:SS:
        df = df.map(format_time)
        df = df.rename(
            columns={
                Col.SAIL_NO: "SailNo",
                Col.BOAT_NAME: "Boat",
                Col.HELM: "HelmName",
                Col.CREW: "CrewName",
                Col.CLUB: "Club",
                Col.RACE_NO: "RaceNo",
                Col.START_DATE: "RaceDate",
                Col.TIME_START_HMS: "Start",
                Col.TIME_FINISH_HMS: "Finish",
                Col.SCORING_CODE: "ScoringCode",
            })
        # Add columns:
        df["Class"] = "Tasar"
        df["Fleet"] = "Scratch"
        df["RaceRating"] = 1000

        sailwave_cols = [  # in order.
            "Fleet",
            "Class",
            "RaceRating",
            "SailNo",
            "Boat",
            "HelmName",
            "CrewName",
            "Club",
            "RaceDate",
            "RaceNo",
            "Start",
            "Finish",
            "ScoringCode",
        ]
        df = pd.DataFrame(df[sailwave_cols])
        path = self._path(f"{self.filename}")
        df.to_csv(path, index=False)
        return path
