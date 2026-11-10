# Copyright (c) 2025-2026 Neil Temperley
# SPDX-License-Identifier: MIT
# See the LICENSE file in the project root for full license text.
# https://github.com/neiltemperley/fair-sail-racing

import logging
import re
import sys
import warnings
from dataclasses import dataclass, field
from pathlib import Path

import pandas as pd

from fair_sail_racing.utils import WorkBookError, WorkBookWarning
from .specs.base import SheetSpec

# ##############################################################
logger = logging.getLogger(__name__)
handler = logging.StreamHandler(sys.stdout)
formatter_str: str = '%(levelname)-8s:%(filename)-15s:%(lineno)4d: %(funcName)-12s: %(message)s'
formatter = logging.Formatter(formatter_str)
handler.setFormatter(formatter)
logger.addHandler(handler)
logger.setLevel(logging.INFO)  # DEBUG, INFO, WARNING, ERROR
# ##############################################################


def load_excel(path):
    """Load Excel file with useful error messaging.

    :param path: 
    :returns: 

    """
    path = Path(path)

    if not path.exists():
        raise FileNotFoundError(
            f"\n❌ Excel file not found: '{path}'.\n"
            "  Check the file path and that the file exists.")

    try:
        return pd.ExcelFile(path)
    except PermissionError as e:
        raise PermissionError(
            f"\n❌ Cannot open file '{path}' (permission denied).\n"
            "  Is the file open in Excel or do you lack access?") from e
    except ValueError as e:
        # pandas throws this for invalid Excel formats
        raise ValueError(
            f"\n❌ File '{path}' is not a valid Excel file or is corrupted."
        ) from e


@dataclass
class ExcelWorkbook:
    """Minimal class to read a workbook and provide access to sheets via canonical (i.e. standard) names."""
    path: Path
    name: str = field(init=False)
    _xls: pd.ExcelFile = field(init=False)
    actual_sheet_names: list[str] = field(init=False)
    resolved_sheets: dict[str, str] = field(default_factory=dict)
    race_sheet_names: list[str] = field(
        init=False
    )  # These are actual names sort in order by the integer part of the name.  There is no attempt to correct them.
    help_str: str = field(init=False)

    def __post_init__(self):
        try:
            self._xls = load_excel(self.path)
        except FileNotFoundError as e:
            p = Path(self.path)
            cwd = Path.cwd()
            raise FileNotFoundError(
                f"Could not find Excel file.\n"
                f"  File given : {self.path}\n"
                f"  Interpreted as: {p.resolve() if p.is_absolute() else (cwd / p).resolve()}\n"
                f"  Working directory: {cwd}\n") from e
        # self._xls = load_excel(self.path)
        self.actual_sheet_names = self._xls.sheet_names
        self.name = str(self.path)
        self.help_str: str = "Note: Running the program with the option --help will show how to create a working template with correct sheet names."

    def get_sheet(self, sheet_name: str) -> pd.DataFrame | None:
        """
        Get the sheet DataFrame.
        :param sheet_name: 
        :returns: None if sheet missing otherwise DataFrame of sheet contents..

        """
        if not self.resolved_sheets:
            raise RuntimeError(
                "Workbook sheets not resolved.  Call resolve_sheets().")
        # Sheet existance is tested and reported before this point:
        if sheet_name not in self.resolved_sheets:
            return None
        else:
            return pd.read_excel(self._xls,
                                 sheet_name=self.resolved_sheets[sheet_name])

    def get_race_sheets(self) -> list[tuple[int, str, pd.DataFrame]]:
        """Reads all the race sheets
        These are actual names sort in order by the integer part of the sheet name.
        :returns: list of tuples (race_no, sheet_name, sheet)
        """
        if not self.race_sheet_names:
            raise RuntimeError(
                "Workbook race sheets not resolved.  Call resolve_race_sheets()."
            )
        races = [(i + 1, name, pd.read_excel(self._xls, sheet_name=name))
                 for i, name in enumerate(self.race_sheet_names)]
        return races

    def check_sheet_names(self,
                          sheets_specs: list[SheetSpec]) -> dict[str, str]:
        """
        For each canonical name, find the first actual sheet in workbook that best matches it
        :returns: dict mapping spec names: actual names
        """
        resolved = {}
        for sheet_spec in sheets_specs:
            matches = []
            for actual in self.actual_sheet_names:
                if sheet_spec.pattern.fullmatch(actual.strip()):
                    matches.append(actual)
                    resolved[sheet_spec.name] = actual
                    if sheet_spec.name != actual:
                        warnings.warn(WorkBookWarning(
                            f'Assuming \'{sheet_spec.name}\' is meant by sheet \'{actual}\'',
                            workbook_name=self.name),
                                      stacklevel=2)
            if not matches and sheet_spec.is_required:  # no match!
                logger.debug(
                    f"Missing sheet matching /{sheet_spec.pattern.pattern}/!  See exception message."
                )
                raise WorkBookError(
                    f"Missing sheet '{sheet_spec.name}'!\n"
                    #f'  Note: The preferred sheet name is \'{sheet_spec.name}\'.\n'
                    f'  {self.help_str}\n'
                    f'  Only found these sheets: {self.actual_sheet_names}',
                    workbook_name=self.name)
            if len(matches) > 1:  # too many matches!
                logger.debug(
                    f"Ambiguous sheet names {matches} all match /{sheet_spec.pattern.pattern}/.  See exception message."
                )
                raise WorkBookError(
                    f"Ambiguous or very similar sheet names {matches}.\n"
                    f'  Note: The preferred sheet name is \'{sheet_spec.name}\'.\n'
                    f'  {self.help_str}\n',
                    workbook_name=self.name)

        self.resolved_sheets = resolved
        logger.debug(f'self.resolved_sheets \t= \n{self.resolved_sheets}')
        return resolved

    def resolve_race_sheet_names(self, race_spec: SheetSpec):
        """
        For each canonical name pattern, find the first actual sheet in workbook that best matches it
        """
        matches = []
        for actual in self.actual_sheet_names:
            if race_spec.pattern.fullmatch(actual.strip()):
                matches.append(actual)
        if not matches:  # no match!
            logger.debug(
                f"Missing sheet matching /{race_spec.pattern.pattern}/!  See exception message."
            )
            raise WorkBookError(
                f"Missing race sheets matching /{race_spec.pattern.pattern}/.\n"
                f'  Note: The preferred race sheet names are: \'{race_spec.name} 1\', \'{race_spec.name} 2\' etc.\n'
                f'  {self.help_str}\n'
                f'  Only found these sheets: {self.actual_sheet_names}',
                workbook_name=self.name)
        # Sort on number portion of text.
        self.race_sheet_names = sorted(
            matches,
            key=lambda s: int(re.search(r'\d+', s).group()))  # pyright: ignore
        logger.debug(f'self.race_sheet_names \t= \n{self.race_sheet_names}')
        return self.race_sheet_names
