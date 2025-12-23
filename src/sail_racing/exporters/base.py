from dataclasses import dataclass, field
from pathlib import Path
from typing import TYPE_CHECKING
from ..series import Series
from ..utils import FleetType
# if TYPE_CHECKING:


@dataclass
class Exporter:
    """Base class for all exporters."""
    output_dir: Path = field(default_factory=lambda: Path("exports"))

    def __post_init__(self):
        self.output_dir.mkdir(exist_ok=True)

    def export(self, series: Series, fleet: FleetType, display_cols, competitor_columns):
        raise NotImplementedError("Subclasses must implement export()")

    def _path(self, name: str) -> Path:
        return self.output_dir / name
