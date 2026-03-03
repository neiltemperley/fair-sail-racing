# from .excel_sanity import ExcelSanityExporter
# from .html_results import HTMLResultsExporter, SignOnOffSheetExporter
# from .sailwave_import import SailWaveImportExporter

# def get_exporter(kind, **kwargs):
#     """Usage:
#     get_exporter("sanity").export(series)
#     get_exporter("html", output_dir=Path("out/html"), filename="scratch_results.html").export(series)

#     """
#     mapping = {
#         "sanity": ExcelSanityExporter,
#         "html": HTMLResultsExporter,
#         "SignOnOff": SignOnOffSheetExporter,
#         "sailwave": SailWaveImportExporter,
#     }
#     try:
#         return mapping[kind](**kwargs)
#     except KeyError:
#         raise ValueError(f"Unknown exporter type: {kind}")
