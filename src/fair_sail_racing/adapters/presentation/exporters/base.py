# Copyright (c) 2025-2026 Neil Temperley
# SPDX-License-Identifier: MIT
# See the LICENSE file in the project root for full license text.
# https://github.com/neiltemperley/fair-sail-racing

import logging
from dataclasses import dataclass, field
from pathlib import Path

import pandas as pd
from fair_sail_racing.racingcontext import DEBUG_DIR_NAME, OUTPUT_DIR
from fair_sail_racing.series import Series

# ##############################################################
logger = logging.getLogger(__name__)
# ##############################################################


@dataclass
class Exporter:
    """Base class for all exporters."""
    series: Series
    filename_stem: str = ""
    output_dir: Path = field(default_factory=lambda: OUTPUT_DIR)

    def __post_init__(self):
        # Create if it doesn't exist:
        self.output_dir.mkdir(exist_ok=True)

    def export(
        self,
        table_key: str,
    ):
        raise NotImplementedError("Subclasses must implement export()")

    def _path(self, name: str) -> Path:
        return self.output_dir / name

    def _write_debug_copy(self, df: pd.DataFrame, filename: str) -> None:
        """Save an Excel copy of an HTML table for debugging.
        Does nothing unless debug tables were asked for.
        :param df: table contents before styling
        :param filename: name of the HTML file
        """
        if not self.series.run_context.is_debug_tables:
            return
        path = (self.output_dir / DEBUG_DIR_NAME /
                filename).with_suffix(".xlsx")
        path.parent.mkdir(exist_ok=True)
        df.to_excel(path, engine="openpyxl")
        logger.debug(f'"{path}" created!')

    def build_filename(self, stem: str, core: str, ext: str) -> str:
        """Build a filename from components.
        :param stem: prefix
        :param core: 
        :param ext: ".html"
        :returns: 

        """
        filename: str = ""
        if stem:
            filename += stem + "-"
        filename += core + ext
        return filename
