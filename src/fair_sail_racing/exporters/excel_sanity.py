import logging
import os
import sys
from dataclasses import dataclass

import pandas as pd
from openpyxl.formatting.rule import FormulaRule
from openpyxl.styles import Alignment, Font, PatternFill

from ..columns.canonical import Col
from ..series import Series
from .base import Exporter

# ##############################################################
logger = logging.getLogger(__name__)
handler = logging.StreamHandler(sys.stdout)
formatter_str: str = '%(levelname)-8s:%(filename)-15s:%(lineno)4d: %(funcName)-12s: %(message)s'
formatter = logging.Formatter(formatter_str)
handler.setFormatter(formatter)
logger.addHandler(handler)
logger.setLevel(logging.ERROR)  # DEBUG, INFO, WARNING, ERROR
# ##############################################################


@dataclass
class ExcelSanityExporter(Exporter):
    """Exports all series data for cross-checking and sanity review."""
    filename: str = "sanity_check.xlsx"

    def export(self, series: Series):
        """Warning: Most of the formating depends on the column order,
        If you change columns the formatting will be on the wrong columns.
        :param series: 
        :returns: none
        """

        path = self._path(f"{self.filename}")
        # scratch_scores, handicap_scores, df_races_annotated = series.score_series() # yapf: disable
        # These property assignments trigger calculations:
        scratch_scores = series.series_scores_scratch
        handicap_scores = series.series_scores_handicap
        df_races_annotated = series.df_races_scored
        # Must convert to object before creating blanks:
        df_races_annotated = df_races_annotated.astype(object).fillna("")
        # Tidy ALL times prior to display:
        # df_races_annotated = df_races_annotated.map(format_time)

        # --------------------------------------------------------------
        ext = os.path.splitext(self.filename)[1].lower()
        if ext == ".xlsx":
            engine = "openpyxl"
        elif ext == ".ods":
            logger.error(f'Open Office output probably won\'t work!')
            engine = "odf"
        else:
            raise ValueError(
                f"Unsupported spreadsheet extension: {ext}. Use .xlsx")
        # --------------------------------------------------------------
        # logger.warning('FIXME: Maybe does nothing!')
        # logger.debug(
        #     f'df_races_annotated.types \t= \n{df_races_annotated.dtypes}'
        # )  # or df.dtypes["A"]
        # df_races_annotated = df_races_annotated.astype(
        #     {Col.SCORING_CODE: "string"})
        # logger.debug(
        #     f'df_races_annotated.types \t= \n{df_races_annotated.dtypes}'
        # )  # or df.dtypes["A"]
        # ++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++
        # Note: We do a lot of column specific formating here!
        with pd.ExcelWriter(path, engine="openpyxl") as writer:
            # .reset_index() puts indexes as columns for viewing:
            df_races_annotated.reset_index().to_excel(writer,
                                                      sheet_name="Races",
                                                      index=False)
            scratch_scores.df_scores.reset_index().to_excel(
                writer, sheet_name="Scratch Scores", index=False)
            handicap_scores.df_scores.reset_index().to_excel(
                writer, sheet_name="Handicap Scores", index=False)
            if hasattr(series, "df_competitors"):
                df_competitors = series.df_competitors.copy()
                df_competitors = df_competitors.fillna("")
                df_competitors.reset_index().to_excel(writer,
                                                      sheet_name="Competitors",
                                                      index=False)
            # ==============================================================
            competitor_fmts: dict = {
                "dp0": {"fmt": "0.",
                        "cols": ("M"),
                        },
                "dp4": {"fmt": "0.0000",
                        "cols": ("H", "N", "O", "P", "Q", "R", "S"),
                        },
            }
            # competitor_hcp_cols = ("H", "N", "O", "P", "Q", "R", "S")
            # competitor_dp0_cols = ("M")

            ws = writer.sheets["Competitors"]
            for val in competitor_fmts.values():
                for col in val["cols"]:
                    for row in range(2, ws.max_row + 1):
                        cell = ws[f"{col}{row}"]
                        cell.number_format = val["fmt"]
            # for col in competitor_hcp_cols:
            #     for row in range(2, ws.max_row + 1):
            #         cell = ws[f"{col}{row}"]
            #         cell.number_format = "0.0000"  # 4 decimal places
            # for col in competitor_dp0_cols:
            #     for row in range(2, ws.max_row + 1):
            #         cell = ws[f"{col}{row}"]
            #         cell.number_format = "0."  # 0 decimal places
            # ==============================================================
            ws = writer.sheets["Races"]
            # Turn on word wrapping on column headers:
            for cell in ws[1]:
                cell.alignment = Alignment(wrap_text=True)
            ws.row_dimensions[1].height = 40
            # --------------------------------------------------------------
            # Fix number formats:
            race_fmts: dict = {
                "dp0": {"fmt": "0.",
                        "cols": ("G"),
                        },
                "dp1": {"fmt": "0.0",
                        "cols": ("L", "M", "R", "S", "T", "U", "AB"
                             ),
                        },
                "dp4": {"fmt": "0.0000",
                        "cols": ("AA", "AC", "AF", "AH", "AI",
                                 "AJ", "AK", "AL", "AM", "AN", "AO"),
                        },
                "time": {"fmt": "hh:mm:ss",
                         "cols": ("I", "J", "K"),
                         },
            }
            for val in race_fmts.values():
                for col in val["cols"]:
                    for row in range(2, ws.max_row + 1):
                        cell = ws[f"{col}{row}"]
                        cell.number_format = val["fmt"]
            # --------------------------------------------------------------
            # Fix time formats:
            # time_cols = ("I", "J", "K")
            # for col in time_cols:
            #     for row in range(2, ws.max_row + 1):
            #         cell = ws[f"{col}{row}"]
            #         cell.number_format = "hh:mm:ss"
            # --------------------------------------------------------------
            # Set Font size:
            for row in ws.iter_rows():
                for cell in row:
                    cell.font = Font(name="Arial", size=11)
            for cell in ws[1]:  # row 1 = first row
                cell.font = Font(name="Arial", size=10, bold=True)
            # Colour bands:
            N = len(df_competitors)
            max_row = ws.max_row
            #max_col = wsr.max_column
            for row in range(2, max_row + 1):  # skip header row
                band = (row - 2) // N
                #fill = red_fill if band % 2 == 0 else default_fill
                colour = "000000" if band % 2 == 0 else "AA0000"
                for cell in ws[row]:  # row 1 = first row
                    #for col in range(1, max_col + 1):
                    #wsr.cell(row=row, column=col).fill = fill
                    cell.font = Font(name="Arial",
                                     size=10,
                                     bold=False,
                                     color=colour)
            # --------------------------------------------------------------
            # Colour the boolean columns:
            boolean_cols = ("P", "V", "Y", "AP", "AQ")
            green_fill = PatternFill(fill_type="solid",
                                     fgColor="C6EFCE")  # pale red
            red_fill = PatternFill(fill_type="solid",
                                   fgColor="FFC7CE")  # pale green
            for col in boolean_cols:
                rng = f"{col}2:{col}{max_row}"
                ws.conditional_formatting.add(
                    rng, FormulaRule(formula=[f"{col}2=TRUE"],
                                     fill=green_fill))
                ws.conditional_formatting.add(
                    rng, FormulaRule(formula=[f"{col}2=FALSE"], fill=red_fill))
            # --------------------------------------------------------------
            ws.freeze_panes = "C2"  # top left corner of unfrozen section
            # ==============================================================
            wss = (writer.sheets["Scratch Scores"],
                   writer.sheets["Handicap Scores"],
                   writer.sheets["Competitors"])
            for ws in wss:
                # Turn on word wrapping on column headers:
                for cell in ws[1]:
                    cell.alignment = Alignment(wrap_text=True)
                ws.row_dimensions[1].height = 40
                # Set Font size:
                for row in ws.iter_rows():
                    for cell in row:
                        cell.font = Font(name="Arial", size=11)
                for cell in ws[1]:  # row 1 = first row
                    cell.font = Font(name="Arial", size=10, bold=True)
            ws.freeze_panes = "B2"  # top left corner of unfrozen section
            # Approx column width:
            for ws in wss[:-1]:
                for col in ws.columns:
                    data_cells = col[1:]  # skip header
                    if not data_cells:
                        continue
                    max_len = max(
                        len(str(cell.value)) if cell.value is not None else 0
                        for cell in data_cells)
                    ws.column_dimensions[col[0].column_letter].width = max(
                        max_len * 0.75, 7)
            # ==============================================================
            logger.info(
                f"✅ DataFrame written to {path} using engine '{engine}'")
        return path
