# Copyright (c) 2025-2026 Neil Temperley
# SPDX-License-Identifier: MIT
# See the LICENSE file in the project root for full license text.
# https://github.com/neiltemperley/fair-sail-racing

import logging
from dataclasses import dataclass
from pathlib import Path

from ..specs.html_tables import HTML_TABLES
from ..views.series_view import SeriesView
from .base import Exporter

# ##############################################################
logger = logging.getLogger(__name__)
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
                                 None, None, table_spec=table_spec)  # type: ignore yapf: disable
        df = series_view.sailwave_input(self.series, table_spec=table_spec)

        path = self._path(f"{filename}")
        df.to_csv(path, index=False)
        return path
