# Copyright (c) 2025-2026 Neil Temperley
# SPDX-License-Identifier: MIT
# See the LICENSE file in the project root for full license text.
# https://github.com/neiltemperley/fair-sail-racing
"""Where the output files for a series are written."""
from enum import StrEnum
from pathlib import Path

RESULTS_DIR_NAME = "Results"
OUTPUT_SUFFIXES = {".html", ".xlsx", ".csv"}


class Folder(StrEnum):
    """Subfolders of the results for one workbook."""
    TOP = ""  # Whole fleet results, so they are easy to find.
    DIVISIONS = "Divisions"
    TEAMS = "Teams"
    PERFORMANCE = "Performance"
    RACE_ADMIN = "Race_Admin"
    DATA = "Data"
    DEBUG = "Debug"  # Safe to delete at any time.


class ResultsFolder:
    """The results for one workbook, in a Results folder next to it.
    The folder may be shared, as filenames include the workbook name.
    Remembers what was written so that outdated files can be found.
    """

    def __init__(self, workbook: Path):
        self.workbook = workbook
        self.path = workbook.parent / RESULTS_DIR_NAME
        self._written: set[Path] = set()

    def file(self, name: str, folder: Folder = Folder.TOP) -> Path:
        """Path for a new output file.  Creates its folder if required.
        :param name: filename
        :param folder: subfolder for this type of file
        :returns: path to write to
        """
        path = self.path / folder.value / name
        path.parent.mkdir(parents=True, exist_ok=True)
        self._written.add(path)
        return path

    def written_files(self) -> list[Path]:
        """Output files written by this run.
        :returns: sorted paths
        """
        return sorted(path for path in self._written if path.exists())

    def _is_ours(self, name: str) -> bool:
        """Check that an output file is for this workbook, and not for
        another workbook in the same folder.
        :param name: filename, e.g. "Fleet_All-My_Series-Scratch_Results.html"
        """
        stems = {path.stem for path in self.workbook.parent.glob("*.xlsx")}
        stems.add(self.workbook.stem)
        matches = [stem for stem in stems if f"-{stem}-" in f"-{name}"]
        # The longest is right if one name contains another,
        # e.g. "Spring" and "Spring-Juniors":
        return max(matches, key=len, default=None) == self.workbook.stem

    def outdated_files(self) -> list[Path]:
        """Output files from earlier runs that this run didn't replace,
        e.g. team tables when teams are no longer used.
        Debugging files and other workbooks' files are left out.
        :returns: sorted paths
        """
        return sorted(
            path for folder in Folder if folder is not Folder.DEBUG
            for path in (self.path / folder.value).glob("*")
            if path.suffix in OUTPUT_SUFFIXES and path not in self._written
            and self._is_ours(path.name))
