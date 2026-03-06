from __future__ import annotations

import logging
import sys
from dataclasses import dataclass
from typing import Literal

import pandas as pd

from .seriesscorer import SeriesScorer

# ##############################################################
logger = logging.getLogger(__name__)
handler = logging.StreamHandler(sys.stdout)
formatter_str: str = '%(levelname)-8s:%(filename)-15s:%(lineno)4d: %(funcName)-12s: %(message)s'
formatter = logging.Formatter(formatter_str)
handler.setFormatter(formatter)
logger.addHandler(handler)
logger.setLevel(logging.DEBUG)  # DEBUG, INFO, WARNING, ERROR
# ##############################################################

MetricType = Literal["Points", "NetPoints", "Rank"]


@dataclass
class ProgressiveScorer:
    """
    Computes progressive per-race series results by delegating scoring
    to a SeriesScorer instance.
    """
    series_scorer: SeriesScorer  # Already configured with df_races, result_prefix, num_drops

    def compute_progressive(self, n_races: int) -> pd.DataFrame:
        """
        Compute progressive Points, NetPoints, and Rank per race per boat
        using the SeriesScorer.
        
        Returns:
            MultiIndex DataFrame: (ID, Race, Metric)
        """
        records: list[tuple[str, int, MetricType, float]] = []

        # Loop through progressive race slices
        for race_no in range(1, n_races + 1):
            # Slice df_races to first 'race_no' races per boat
            df_trimmed = (self.series_scorer.df_races.sort_index(level=["ID", "Race No"]).groupby(level="ID").head(race_no))

            # Score this slice using SeriesScorer
            df_series_slice = self.series_scorer.score(df_trimmed)

            # Extract Points and NetPoints for each boat
            for boat_id, row in df_series_slice.iterrows():
                points = row[f"{self.series_scorer.result_prefix}Points"]
                net_points = row[f"{self.series_scorer.result_prefix}NetPoints"]

                # Last race points
                records.append((boat_id, race_no, "Points", points))
                # Progressive net points
                records.append((boat_id, race_no, "NetPoints", net_points))

        # Build MultiIndex DataFrame
        index = pd.MultiIndex.from_tuples([(r[0], r[1], r[2]) for r in records], names=["ID", "Race", "Metric"])
        df_progressive = pd.DataFrame([r[3] for r in records], index=index, columns=[f"{self.series_scorer.result_prefix}_Value"])

        # Compute progressive rank per race
        net_df = df_progressive.xs("NetPoints", level="Metric")
        df_ranks = net_df.groupby("Race").rank(method="min")
        df_ranks.index = pd.MultiIndex.from_tuples([(idx[0], idx[1], "Rank") for idx in df_ranks.index], names=["ID", "Race", "Metric"])
        df_ranks.columns = [f"{self.series_scorer.result_prefix}_Value"]

        # Combine Points, NetPoints, and Rank
        df_progressive = pd.concat([df_progressive, df_ranks]).sort_index()

        return df_progressive
