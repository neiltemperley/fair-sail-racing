# Copyright (c) 2025-2026 Neil Temperley
# SPDX-License-Identifier: MIT
# See the LICENSE file in the project root for full license text.
# https://github.com/neiltemperley/fair-sail-racing

from enum import Enum, auto

from .competitor_metrics import HTMLCompetitorMetricsEventExporter
from .event_metrics import HTMLFleetMetricsEventExporter
from .excel_sanity import ExcelSanityExporter
from .fleet_metrics import HTMLFleetMetricsByRaceExporter
from .race_results import HTMLRaceResultsExporter
from .team_race_results import HTMLTeamRaceResultsExporter
from .team_eos_results import HTMLTeamEndOfSeriesExporter
from .sailwave_import import SailWaveImportExporter
from .sign_onoff import SignOnOffSheetExporter
from .competitor_info import CompetitorInfoExporter


class ExporterKind(Enum):
    SANITY = auto()
    # Is effectively HTML_COMPETITOR_METRICS_BY_RACE:
    HTML_RACE_RESULTS = auto()
    HTML_TEAM_RACE_RESULTS = auto()
    HTML_TEAM_END_OF_SERIES_RESULTS = auto()
    HTML_COMPETITOR_METRICS_EVENT = auto()
    HTML_FLEET_METRICS_BY_RACE = auto()
    HTML_FLEET_METRICS_EVENT = auto()
    COMPETITOR_INFO = auto()
    SIGN_ON_OFF = auto()
    SAILWAVE = auto()


def get_exporter(kind: ExporterKind, **kwargs):
    """Factory method to select exporter and pass on args.
    Usage:
    get_exporter(ExporterKind.SANITY).export()
    get_exporter(ExporterKind.HTML, output_dir=Path("out/html"), filename="scratch_results.html").export()

    """
    mapping = {
        ExporterKind.HTML_TEAM_END_OF_SERIES_RESULTS: HTMLTeamEndOfSeriesExporter,
        ExporterKind.HTML_TEAM_RACE_RESULTS: HTMLTeamRaceResultsExporter,
        ExporterKind.HTML_RACE_RESULTS: HTMLRaceResultsExporter,
        ExporterKind.HTML_COMPETITOR_METRICS_EVENT: HTMLCompetitorMetricsEventExporter,
        #
        ExporterKind.HTML_FLEET_METRICS_BY_RACE: HTMLFleetMetricsByRaceExporter,
        ExporterKind.HTML_FLEET_METRICS_EVENT: HTMLFleetMetricsEventExporter,
        #
        ExporterKind.SANITY: ExcelSanityExporter,
        ExporterKind.COMPETITOR_INFO: CompetitorInfoExporter,
        ExporterKind.SIGN_ON_OFF: SignOnOffSheetExporter,
        ExporterKind.SAILWAVE: SailWaveImportExporter,
    } # yapf: disable
    try:
        # Call using the class specified in mapping dictionary:
        return mapping[kind](**kwargs)
    except KeyError:
        raise ValueError(f"Unknown exporter type: {kind}")
