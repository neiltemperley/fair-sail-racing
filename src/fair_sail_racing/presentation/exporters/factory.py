from enum import StrEnum, unique

from .excel_sanity import ExcelSanityExporter
from .race_results import HTMLRaceResultsExporter
from .series_analytics import HTMLSeriesAnalyticsExporter
from .sign_onoff import SignOnOffSheetExporter
from .race_analytics import HTMLRaceAnalyticsExporter
from .sailwave_import import SailWaveImportExporter


@unique
class ExporterKind(StrEnum):
    SANITY = "sanity"
    HTML_RACE_RESULTS = "html"
    HTML_RACE_ANALYTICS = "html_race_analytics"
    HTML_SERIES_ANALYTICS = "html_series_analytics"
    SIGN_ON_OFF = "Sign On/Off"
    SAILWAVE = "SailWave"


def get_exporter(kind: ExporterKind, **kwargs):
    """Usage:
    get_exporter(ExporterKind.SANITY).export(series)
    get_exporter(ExporterKind.HTML, output_dir=Path("out/html"), filename="scratch_results.html").export(series)

    """
    mapping = {
        ExporterKind.SANITY: ExcelSanityExporter,
        ExporterKind.HTML_RACE_RESULTS: HTMLRaceResultsExporter,
        ExporterKind.HTML_SERIES_ANALYTICS: HTMLSeriesAnalyticsExporter,
        ExporterKind.HTML_RACE_ANALYTICS: HTMLRaceAnalyticsExporter,
        ExporterKind.SIGN_ON_OFF: SignOnOffSheetExporter,
        ExporterKind.SAILWAVE: SailWaveImportExporter,
    }
    try:
        # Call using the class specified in mapping dictionary:
        return mapping[kind](**kwargs)
    except KeyError:
        raise ValueError(f"Unknown exporter type: {kind}")
