import logging
import sys
from dataclasses import dataclass
from pathlib import Path

import pandas as pd

from ...columns.canonical import Col
from ...utils import format_time
from .base import Exporter
from .html_tables import HTML_TABLES
from ..series_view import SeriesView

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

    def export(
        self,
        table_key=None,
        is_copy_to_excel: bool = False,
    ) -> Path:
        # --------------------------------------------------------------
        table_spec = HTML_TABLES[table_key]
        filename = self.build_filename(self.filename_stem,
                                       table_spec.filename_core, ".csv")
        # --------------------------------------------------------------
        series_view = SeriesView(self.series,
                                 None, None, None, table_spec=table_spec)  # type: ignore yapf: disable
        df = series_view.sailwave_input(self.series, table_spec=table_spec)

        # df_races: pd.DataFrame = self.series.race_results.scratch.df_analysis.copy(
        # )
        # df_races = df_races.drop(columns=[Col.SAIL_NO])
        # df: pd.DataFrame = pd.merge(self.series.df_competitors,
        #                             df_races,
        #                             left_index=True,
        #                             right_index=True)
        # df = df.reset_index()  # flatten multiindex
        # df = df.astype(object).fillna("")
        # # Clean up times to just HH:MM:SS:
        # df = df.map(format_time)
        # df = df.rename(
        #     columns={
        #         Col.SAIL_NO: "SailNo",
        #         Col.BOAT_NAME: "Boat",
        #         Col.HELM: "HelmName",
        #         Col.CREW: "CrewName",
        #         Col.CLUB: "Club",
        #         Col.RACE_NO: "RaceNo",
        #         Col.START_DATE: "RaceDate",
        #         Col.TIME_START_HMS: "Start",
        #         Col.TIME_FINISH_HMS: "Finish",
        #         Col.SCORING_CODE: "ScoringCode",
        #     })
        # # Add columns:
        # df["Class"] = "Tasar"
        # df["Fleet"] = "Scratch"
        # df["RaceRating"] = 1000

        # sailwave_cols = [  # in order.
        #     "Fleet",
        #     "Class",
        #     "RaceRating",
        #     "SailNo",
        #     "Boat",
        #     "HelmName",
        #     "CrewName",
        #     "Club",
        #     "RaceDate",
        #     "RaceNo",
        #     "Start",
        #     "Finish",
        #     "ScoringCode",
        # ]
        # df = pd.DataFrame(df[sailwave_cols])

        path = self._path(f"{filename}")
        df.to_csv(path, index=False)
        return path
