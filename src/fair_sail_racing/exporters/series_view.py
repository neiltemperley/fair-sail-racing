import logging
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Literal

import pandas as pd
from pandas.io.formats.style import Styler

from ..columns.html import HTML_COLUMN_SPECS
from ..columns.semantic import SemanticCol, canonical
from ..series import Series
from ..utils import FleetType
from .html_tables import Col, HtmlTableSpec, apply_column_kinds
from .styling.context import StylerContext
from .styling.rules import apply_formatters

from ..scoring.scoring_results import SeriesResults, ScoreResults

# ##############################################################
logger = logging.getLogger(__name__)
handler = logging.StreamHandler(sys.stdout)
formatter_str: str = '%(levelname)-8s:%(pathname)-15s:%(lineno)4d: %(funcName)-12s: %(message)s'
formatter = logging.Formatter(formatter_str)
handler.setFormatter(formatter)
logger.addHandler(handler)
logger.setLevel(logging.DEBUG)  # DEBUG, INFO, WARNING, ERROR

# ##############################################################

AUTHORITY = {
    "POINTS": ["POINTS_scored", "POINTS_raw"],
    "RANK": ["RANK_scored", "RANK_raw"],
    Col.TIME_ELAPSED_HMS: ["Col.TIME_ELAPSED_HMS" + "_raw"],
}


def resolve_columns(df: pd.DataFrame,
                    authority: dict[str, list[str]]) -> pd.DataFrame:
    df = df.copy()
    for target, sources in authority.items():
        series = None
        for col in sources:
            if col not in df:
                continue
            series = df[col] if series is None else series.combine_first(
                df[col])
        if series is not None:
            df[target] = series
    return df


def drop_source_columns(df: pd.DataFrame,
                        authority: dict[str, list[str]]) -> pd.DataFrame:
    cols_to_drop = {
        col
        for sources in authority.values()
        for col in sources if col in df.columns
    }
    logger.debug(f'cols_to_drop \t= \n{cols_to_drop}')
    return df.drop(columns=list(cols_to_drop), errors="ignore")


@dataclass
class SeriesView:
    """DELETE ME THIS IS PROBABLY JUNK!
    Manipulate series results to form tables suitable for styling
    then presentation.
    e.g. Merge race data then pivot to wide format."""
    series_results: SeriesResults

    def _result(self, fleet: FleetType):
        return (self.series_results.handicap.final() if fleet
                == FleetType.HANDICAP else self.series_results.scratch.final())

    def get_race_division(self, fleet: FleetType, division_type: str,
                          division: str):
        df = self._result(fleet).df_races_scored
        df = df.groupby([division_type, division])
        with pd.option_context("display.max_rows", 10, "display.max_columns", None, "display.width", 0, "display.max_colwidth", None, "display.precision", 3, "display.expand_frame_repr", False): # yapf: disable
            logger.debug(f'df \t= \n{df}')
        return df

    def merged(self, fleet: FleetType):
        """Merge key score data with races.

        :param fleet: 
        :returns: 

        """
        result = self._result(fleet)
        df_base = result.df_races_scored.copy()

        cols_to_copy = [canonical(SemanticCol.SCORES_ALL_NET, fleet)]
        df_extra = result.df_scores[[Col.ID, Col.RACE_NO, Col.DIVISION] +
                                    cols_to_copy]

        df = df_base.merge(
            df_extra,
            on=[Col.ID, Col.RACE_NO, Col.DIVISION],
            how="left",
        )
        with pd.option_context("display.max_rows", 10, "display.max_columns", None, "display.width", 0, "display.max_colwidth", None, "display.precision", 3, "display.expand_frame_repr", False): # yapf: disable
            logger.debug(f'df \t= \n{df}')
        return df

    def to_long(self, fleet: FleetType):
        """Long format of race results better for pivot etc.
        :param fleet: 
        :returns: 

        """
        df = self.merged(fleet)
        df = df.melt(
            id_vars=[Col.ID, Col.RACE_NO, Col.DIVISION],
            var_name="METRIC",
            value_name="VALUE",
        )
        with pd.option_context("display.max_rows", 10, "display.max_columns", None, "display.width", 0, "display.max_colwidth", None, "display.precision", 3, "display.expand_frame_repr", False): # yapf: disable
            logger.debug(f'df \t= \n{df}')
        return df

        # def _result(self, fleet: FleetType):

    #     return (self.series_results.handicap.final() if fleet
    #             == FleetType.HANDICAP else self.series_results.scratch.final())

    # def merged(self, fleet: FleetType):
    #     result = self._result(fleet)

    #     return result.df_races_scored.merge(
    #         result.df_scores,
    #         on=[Col.ID, Col.RACE_NO],
    #         how="outer",
    #         suffixes=("_raw", "_scored"),
    #     )

    # def for_display(self, fleet: FleetType, division: str = "Fleet"):
    #     df = self.merged(fleet)

    #     df = df.assign(POINTS=df["POINTS_scored"]).drop(
    #         columns=["POINTS_raw", "POINTS_scored"])
    #     df = df[df[Col.DIVISION] == division]
    #     return df


def build_series_views(series: "Series") -> list[SeriesView]:
    views = []

    for (div_type, division), df_group in series.df.groupby(
        [Col.DIVISION_TYPE, Col.DIVISION]):
        views.append(
            SeriesView(
                series=series,
                df=df_group,
                div_type=div_type,
                division=division,
                table_key=f"{div_type}_{division}",
            ))

    return views
