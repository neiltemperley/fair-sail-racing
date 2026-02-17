import logging
import sys
from dataclasses import dataclass

import pandas as pd

from ..columns.canonical import Col
from ..code_specs import scoring_codes
from ..series import Series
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
        df_races: pd.DataFrame = series.df_races.copy()
        df_races = df_races.drop(columns=[Col.SAIL_NO])
        df: pd.DataFrame = pd.merge(series.df_competitors,
                                    df_races,
                                    left_index=True,
                                    right_index=True)
        df = df.reset_index()  # flatten multiindex
        # Clean up times to just HH:MM:SS:
        logger.warning('FIXME: Time printout.')
        for col in [Col.START_TIME, Col.FINISH_TIME, Col.ELAPSED_TIME]:
            df[col] = df[col].where(df[col].notna())
            df[col] = df[col].apply(lambda x: str(x).split()[-1]
                                    if pd.notna(x) else "")
        df = df.rename(
            columns={
                Col.BOAT_NAME: "Boat",
                Col.CLUB: "Club",
                Col.CREW: "CrewName",
                Col.FINISH_TIME: "Finish",
                Col.HELM: "HelmName",
                Col.RACE_NO: "RaceNo",
                Col.SAIL_NO: "SailNo",
                Col.START_DATE: "RaceDate",
                Col.START_TIME: "Start",
            })
        # with pd.option_context("display.max_rows", None, "display.max_columns", None, "display.width", 0, "display.max_colwidth", None, "display.precision", 3, "display.expand_frame_repr", False): # yapf: disable
        #     logger.debug(f'df \t= \n{df}')
        df["Class"] = "Tasar"
        df["Fleet"] = "Scratch"
        df["RaceRating"] = 1000

        sailwave_cols = [
            "Boat",
            "Class",
            "Club",
            "CrewName",
            "Finish",
            "Fleet",
            "HelmName",
            "RaceDate",
            "RaceNo",
            "SailNo",
            "Start",
            # "RaceRating",
        ]
        df = pd.DataFrame(df[sailwave_cols])
        df["FinishWithCodes"] = df["Finish"].copy()
        df["Finish"] = df["Finish"].replace(scoring_codes(is_RRS_only=True),
                                            pd.NA)
        path = self._path(f"{self.filename}")
        df.to_csv(path, index=False)
        # with pd.option_context("display.max_rows", None, "display.max_columns", None, "display.width", 0, "display.max_colwidth", None, "display.precision", 3,
        #                        "display.expand_frame_repr", False):
        #     logger.debug(f'df for export \t= \n{df}')
        return path
