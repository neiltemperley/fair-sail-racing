from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
import pandas as pd

from .io_spreadsheet import read_discards_from_workbook


@dataclass
class Discards:
    """Holds and applies discard rules."""
    pattern: list[tuple[int, int]] = field(default_factory=list)

    @classmethod
    def from_excel(cls, workbook_path: Path, sheet_name: str = "Discards"):
        df = read_discards_from_workbook(workbook_path, sheet_name)
        df = df.dropna(subset=["Up to Race", "Discards"]).astype(int).sort_values("Up to Race")
        pattern = list(df.itertuples(index=False, name=None))
        return cls(pattern)

    def get_discards_allowed(self, n_races: int) -> int:
        discards = 0
        for min_races, n_discards in self.pattern:
            if n_races >= min_races:
                discards = n_discards
            else:
                break
        return discards

    def apply_in_place(self, df_races: pd.DataFrame) -> None:
        """Mark discards in df_races in place."""
        if not self.pattern:
            raise ValueError("Discard pattern not set")

        df_races.sort_index(level=["ID", "Race No"], inplace=True)
        df_races["Discard"] = False

        for boat_id, df_boat in df_races.groupby(level="ID", sort=False):
            n_races = df_boat["Points"].notna().sum()
            n_discards = self.get_discards_allowed(n_races)
            if n_discards == 0:
                continue
            valid_points = df_boat["Points"].to_numpy(dtype=float)
            valid_mask = np.isfinite(valid_points)
            valid_indices = np.flatnonzero(valid_mask)
            discard_local = np.argsort(valid_points[valid_mask])[-n_discards:]
            discard_indices = valid_indices[discard_local]
            df_races.loc[(slice(None), boat_id), "Discard"].iloc[discard_indices] = True
            return
