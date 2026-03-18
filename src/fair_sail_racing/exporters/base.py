from dataclasses import dataclass, field
from pathlib import Path

from ..series import Series


@dataclass
class Exporter:
    """Base class for all exporters."""
    output_dir: Path = field(default_factory=lambda: Path("exports"))

    def __post_init__(self):
        self.output_dir.mkdir(exist_ok=True)

    def export(
        self,
        series: Series,
        table_key: str,
        is_copy_to_excel: bool = False,
    ):
        raise NotImplementedError("Subclasses must implement export()")

    def _path(self, name: str) -> Path:
        return self.output_dir / name
