import logging
import sys
from dataclasses import dataclass, field
from pathlib import Path

from jinja2 import Environment, FileSystemLoader, Template

from ..races import Races
from .base import Exporter
from ..utils import df_for_html
# ##############################################################
logger = logging.getLogger(__name__)
handler = logging.StreamHandler(sys.stdout)
formatter_str: str = '%(levelname)-8s:%(filename)-15s:%(lineno)4d: %(funcName)-12s: %(message)s'
formatter = logging.Formatter(formatter_str)
handler.setFormatter(formatter)
logger.addHandler(handler)
logger.setLevel(logging.DEBUG)  # DEBUG, INFO, WARNING, ERROR

# ##############################################################


@dataclass
class HTMLResultsExporter(Exporter):
    template_dir: Path = field(default_factory=lambda: Path(__file__).parent / "templates")
    filename: str = "results.html"
    env: Environment = field(init=False)

    def __post_init__(self):
        super().__post_init__()  # ensure output_dir exists
        self.env = Environment(loader=FileSystemLoader(self.template_dir))

    def export(self, series: Races) -> Path:
        """Render series results to HTML and return the output path."""
        # series = series.copy()
        series.df_series = df_for_html(series.df_series)  # this alters original!
        logger.debug(f'series.df_series \t= \n{series.df_series}')
        template: Template = self.env.get_template("series_results.html")
        html: str = template.render(series=series)
        path: Path = self._path(f"{series.name}_{self.filename}")
        path.write_text(html, encoding="utf-8")
        return path
