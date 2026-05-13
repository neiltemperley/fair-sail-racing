import logging
import sys
from dataclasses import dataclass, field
from enum import Enum, auto

from .placing.code_specs import ALL_CODE_SPECS, Code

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
    # INFO = auto()
    # WARNING = auto()
    TABLE_INFO = auto()
    SCORING = auto()


@dataclass(slots=True)
class TableNote:
    text: str
    note_type: NoteType = NoteType.TABLE_INFO
    scoring_code: Code | None = None


@dataclass(slots=True)
class NotesCollector:
    _notes: list[TableNote] = field(default_factory=list)

    # def __post_init__(self):
    #     self._notes: list[TableNote] = []

    def add(self, text: str, **kwargs):
        self._notes.append(TableNote(text=text, **kwargs))

    # @property
    # def notes(self) -> list[TableNote]:
    #     return self._notes

    @property
    def all(self) -> list[TableNote]:
        return list(self._notes)


class Footnotes:
    """Footnotes for HTML tables."""
    notes: list[str] = []

    def __init__(self, notes: list[str] = []):
        self._notes: list[str] = []
        for note in notes:
            self.add(note)

    def add(self, text: str):
        if text not in self._notes:
            self._notes.append(text)

    def extend(self, notes: list[str]):
        for n in notes:
            self.add(n)

    def add_score_code_help(self,
                            score_codes: list[str],
                            line_limit: int = 3) -> None:
        """Add help string for all score codes provided.

        :param score_codes: list of valid score codes.
        :param line_limit: Each code help are long versions with full descriptions  on seperate lines up to this line limit.
        :returns: N/A

        """
        is_short = (len(score_codes) <= line_limit)
        code_help: list[str] = []

        for score_code in score_codes:
            spec = ALL_CODE_SPECS.get(score_code)
            if not spec:
                logger.error(f'Unknown score code "{score_code}" found!')
                continue

            if spec.full_name:
                if is_short:
                    code_help.append(f"{score_code}: {spec.full_name}")
                if not is_short or score_code in ["HER"]:
                    code_help.append(f"{score_code}: {spec.description}")

        if code_help:
            if is_short:
                help_text = "; ".join(code_help) + "."
                self.add(help_text)
            else:
                self.extend(code_help)
        return

    def render(self, fmt="html") -> str:
        """Convert list to minimally rendered string.
        No styling here!
        :param fmt: 
        :returns: HTML footnote string with bullets.

        """
        if not self._notes:
            return ""

        def _format_note(n: str) -> str:
            return n.replace("\n", "<br>")

        if fmt == "html":
            return "<br>".join(f"&bull; {_format_note(n)}"
                               for n in self._notes)
        if fmt == "latex":
            return " \\\\ ".join(f"\\textbullet\\ {n}" for n in self._notes)
        return "\n".join(f"• {n}" for n in self._notes)

    def __bool__(self):
        return bool(self._notes)
