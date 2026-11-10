# Copyright (c) 2025-2026 Neil Temperley
# SPDX-License-Identifier: MIT
# See the LICENSE file in the project root for full license text.
# https://github.com/neiltemperley/fair-sail-racing

import logging
import sys
from dataclasses import dataclass, field
from enum import Enum
from typing import Self

from .pipeline.race.code_specs import ALL_CODE_SPECS, Code

# ##############################################################
logger = logging.getLogger(__name__)
handler = logging.StreamHandler(sys.stdout)
formatter_str: str = '%(levelname)-8s:%(filename)-15s:%(lineno)4d: %(funcName)-12s: %(message)s'
formatter = logging.Formatter(formatter_str)
handler.setFormatter(formatter)
logger.addHandler(handler)
logger.setLevel(logging.DEBUG)  # DEBUG, INFO, WARNING, ERROR
# ##############################################################


class NoteType(Enum):
    """The number is the preferred display order in a notes dot point list."""
    INFO_LEVEL1 = 0
    INFO_LEVEL2 = 1  # below LEVEL1
    SCORE_CODE = 2  # last


@dataclass(slots=True)
class TableNote:
    """Note to appear on a table.
    Usually a dot point list in footnote."""
    text: str
    note_type: NoteType = NoteType.INFO_LEVEL1
    score_code: Code | None = None


@dataclass(slots=True)
class NotesCollector:
    _notes: list[TableNote] = field(default_factory=list)
    _seen: set[tuple[str, NoteType, Code | None]] = field(default_factory=set)

    def add(
            self,
            text: str,
            *,
            note_type: NoteType = NoteType.INFO_LEVEL1,
            score_code: Code = None,  # type: ignore
    ) -> None:
        """Add a note to the NotesCollector
        :param text: 
        :param note_type: 
        :param score_code: special case for score code descriptions.
        :returns: 

        """

        key = (text, note_type, score_code)
        # Fast check using sets:
        if key in self._seen:
            return  # already added
        self._seen.add(key)
        self._notes.append(TableNote(text, note_type, score_code))
        return

    def extend(self, nc: Self) -> None:
        """Combine a NotesCollector with this one.
        :param nc: 
        :returns: N/A
        """
        for tn in nc._notes:
            self.add(tn.text, note_type=tn.note_type,
                     score_code=tn.score_code)  # type: ignore

    @property
    def all(self) -> list[TableNote]:
        return list(self._notes)

    def add_score_code_help(self,
                            score_codes: list[Code],
                            line_limit: int = 3) -> None:
        """Add help string for all score codes provided.

        :param score_codes: list of score codes in display DataFrame.
        :param line_limit: Each code help are long versions with full descriptions  on seperate lines up to this line limit.
        :returns: N/A

        """
        # logger.debug(f'score_codes \t= \n{score_codes}') # yapf: disable
        is_short = (len(score_codes) <= line_limit)

        for score_code in score_codes:
            spec = ALL_CODE_SPECS.get(score_code)
            if not spec:
                logger.error(f'Unknown score code "{score_code}" found!')
                continue

            if spec.full_name:
                if is_short:
                    self.add(spec.full_name,
                             note_type=NoteType.SCORE_CODE,
                             score_code=score_code)
                elif spec.description is not None:  # not is_short or score_code in ["HER"]:
                    self.add(spec.description,
                             note_type=NoteType.SCORE_CODE,
                             score_code=score_code)
        return

    def render(self, fmt="html") -> str:
        """Convert list of notes to minimally rendered string.
        No styling here!
        :param fmt: 
        :returns: HTML footnote string with bullets.
        """
        # logger.debug(f'self._notes \t= \n{pformat(self._notes)}') # yapf: disable
        if not self._notes:
            return ""

        # Put notes in preferred order determined by Enum value:
        notes = sorted(self._notes, key=lambda n: n.note_type.value)

        # --------------------------------------------------------------
        def _format_note(n: TableNote) -> str:
            if n.note_type is NoteType.SCORE_CODE:
                s = f"{n.score_code}: {n.text}"
            else:
                s = f"{n.text}"
            return s.replace("\n", "<br>")

        # --------------------------------------------------------------

        if fmt == "html":
            return "<br>\n".join(f"&bull; {_format_note(n)}" for n in notes)
        if fmt == "latex":
            return " \\\\ ".join(f"\\textbullet\\ {n}" for n in notes)
        return "\n".join(f"• {n}" for n in notes)

    def __bool__(self):
        return bool(self._notes)
