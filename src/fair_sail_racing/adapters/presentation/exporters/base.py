# Copyright (c) 2025-2026 Neil Temperley
# SPDX-License-Identifier: MIT
# See the LICENSE file in the project root for full license text.
# https://github.com/neiltemperley/fair-sail-racing

import logging
from dataclasses import dataclass
from pathlib import Path

import pandas as pd
from fair_sail_racing.results_folder import Folder
from fair_sail_racing.series import Series

# ##############################################################
logger = logging.getLogger(__name__)
# ##############################################################


@dataclass
class Exporter:
    """Base class for all exporters."""
    series: Series
    filename_stem: str = ""

    def export(
        self,
        table_key: str,
    ):
        raise NotImplementedError("Subclasses must implement export()")

    def _path(self, name: str, folder: Folder = Folder.TOP) -> Path:
        return self.series.results_folder.file(name, folder)

    def _write_debug_copy(self, df: pd.DataFrame, filename: str) -> None:
        """Save an Excel copy of an HTML table for debugging.
        Does nothing unless debug tables were asked for.
        :param df: table contents before styling
        :param filename: name of the HTML file
        """
        if not self.series.run_context.is_debug_tables:
            return
        path = self._path(Path(filename).with_suffix(".xlsx").name,
                          Folder.DEBUG)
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
