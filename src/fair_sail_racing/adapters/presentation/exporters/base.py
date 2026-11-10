# Copyright (c) 2025-2026 Neil Temperley
# SPDX-License-Identifier: MIT
# See the LICENSE file in the project root for full license text.
# https://github.com/neiltemperley/fair-sail-racing

import logging
import sys
from dataclasses import dataclass, field
from pathlib import Path

from fair_sail_racing.series import Series

# ##############################################################
logger = logging.getLogger(__name__)
handler = logging.StreamHandler(sys.stdout)
formatter_str: str = '%(levelname)-8s:%(pathname)-15s:%(lineno)4d: %(funcName)-12s: %(message)s'
formatter = logging.Formatter(formatter_str)
handler.setFormatter(formatter)
logger.addHandler(handler)
logger.setLevel(logging.DEBUG)  # DEBUG, INFO, WARNING, ERROR

# ##############################################################


@dataclass
class Exporter:
    """Base class for all exporters."""
    series: Series
    filename_stem: str = ""
    output_dir: Path = field(default_factory=lambda: Path("exports"))

    def __post_init__(self):
        # Create if it doesn't exist:
        self.output_dir.mkdir(exist_ok=True)

    def export(
            self,
            table_key: str,  # pyright: ignore 
            is_copy_to_excel: bool = False,  # pyright: ignore 
    ):
        raise NotImplementedError("Subclasses must implement export()")

    def _path(self, name: str) -> Path:
        return self.output_dir / name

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
