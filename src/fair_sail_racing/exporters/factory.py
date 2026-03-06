from enum import StrEnum

from .excel_sanity import ExcelSanityExporter
from .html_results import HTMLResultsExporter, SignOnOffSheetExporter
from .sailwave_import import SailWaveImportExporter


class ExporterKind(StrEnum):
    SANITY = "sanity"
    HTML_RESULTS = "html"
    SIGN_ON_OFF = "Sign On/Off"
    SAILWAVE = "SailWave"


def get_exporter(kind: ExporterKind, **kwargs):
    """Usage:
    get_exporter(ExporterKind.SANITY).export(series)
    get_exporter(ExporterKind.HTML, output_dir=Path("out/html"), filename="scratch_results.html").export(series)

    """
    mapping = {
        ExporterKind.SANITY: ExcelSanityExporter,
        ExporterKind.HTML_RESULTS: HTMLResultsExporter,
        ExporterKind.SIGN_ON_OFF: SignOnOffSheetExporter,
        ExporterKind.SAILWAVE: SailWaveImportExporter,
    }
    try:
        # Call using the class specified in mapping dictionary:
        return mapping[kind](**kwargs)
    except KeyError:
        raise ValueError(f"Unknown exporter type: {kind}")
