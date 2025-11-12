from dataclasses import dataclass, field
from pathlib import Path

from jinja2 import Template, Environment, FileSystemLoader

from ..series import RaceSeries
from .base import Exporter


@dataclass
class HTMLResultsExporter(Exporter):
    template_dir: Path = field(default_factory=lambda: Path(__file__).parent / "templates")
    filename: str = "results.html"
    env: Environment = field(init=False)

    def __post_init__(self):
        super().__post_init__()  # ensure output_dir exists
        self.env = Environment(loader=FileSystemLoader(self.template_dir))

    def export(self, series: RaceSeries) -> Path:
        """Render series results to HTML and return the output path."""
        template: Template = self.env.get_template("series_results.html")
        html: str = template.render(series=series)
        path: Path = self._path(f"{series.name}_{self.filename}")
        path.write_text(html, encoding="utf-8")
        return path
