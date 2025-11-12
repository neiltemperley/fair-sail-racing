import logging
import sys
from dataclasses import dataclass

import pandas as pd

from .base import Exporter
from ..series import RaceSeries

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
class ExcelSanityExporter(Exporter):
    """Exports all series data for cross-checking and sanity review."""
    filename: str = "sanity_check.xlsx"

    def export(self, series: RaceSeries):
        path = self._path(f"{series.name}_{self.filename}")
        df_races: pd.DataFrame = series.df_races.copy()
        # df_races["Elapsed Time"] = df_races["Elapsed Time"].apply(lambda x: str(x).split()[-1] if pd.notna(x) else "")
        df_races["Elapsed Time"] = df_races["Elapsed Time"] / pd.Timedelta(days=1)  # convert to Excel fraction of a day.
        with pd.ExcelWriter(path, engine="openpyxl") as writer:
            df_races.to_excel(writer, sheet_name="Races")
            series.df_series.to_excel(writer, sheet_name="Series Summary")
            if hasattr(series, "df_competitors"):
                series.df_competitors.to_excel(writer, sheet_name="Competitors")
        # with pd.option_context("display.max_rows", None, "display.max_columns", None, "display.width", 0, "display.max_colwidth", None, "display.precision", 3,
        #                        "display.expand_frame_repr", False):
        #     logger.debug(f'dfr for export \t= \n{df_races}')

        return path
