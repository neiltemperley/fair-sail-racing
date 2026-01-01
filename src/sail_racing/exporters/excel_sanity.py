import logging
import os
import sys
from dataclasses import dataclass
import datetime
from openpyxl.utils import get_column_letter
from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.formatting.rule import FormulaRule

import pandas as pd

from ..series import Series
from ..utils import FleetType
from .base import Exporter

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
class ExcelSanityExporter(Exporter):
    """Exports all series data for cross-checking and sanity review."""
    filename: str = "sanity_check.xlsx"

    def export(self, series: Series):
        """Warning: Most of the formating depends on the column order,
        If you change columns the formatting will be on the wrong columns.
        :param series: 
        :returns: none
        """

        path = self._path(f"{series.name}-{self.filename}")
        df_races: pd.DataFrame = series.df_races.copy()
        # --------------------------------------------------------------
        scratch_scorer = series.scorer(fleet=FleetType.SCRATCH)
        handicap_scorer = series.scorer(fleet=FleetType.HANDICAP)
        df_scratch_scores = scratch_scorer.compute_series_scores()
        df_handicap_scores = handicap_scorer.compute_series_scores()
        df_scratch_races = scratch_scorer.races_with_drops_marked(
            df_scratch_scores)
        df_handicap_races = handicap_scorer.races_with_drops_marked(
            df_handicap_scores)
        #
        df_scratch_scores = df_scratch_scores.reset_index()
        df_handicap_scores = df_handicap_scores.reset_index()
        df_scratch_races = df_scratch_races.reset_index()
        # --------------------------------------------------------------
        ext = os.path.splitext(self.filename)[1].lower()
        if ext == ".xlsx":
            engine = "openpyxl"
        elif ext == ".ods":
            engine = "odf"
        else:
            raise ValueError(
                f"Unsupported spreadsheet extension: {ext}. Use .xlsx or .ods")
        # --------------------------------------------------------------
        # df_races["Elapsed Time"] = df_races["Elapsed Time"].apply(lambda x: str(x).split()[-1] if pd.notna(x) else "")
        # df_races["Finish Time"] = df_races["Finish Time"] / pd.Timedelta(days=1)  # convert to Excel fraction of a day.
        #
        logger.warning('FIXME: Maybe does nothing!')
        df_races["Elapsed Time"] = df_races["Elapsed Time"] / pd.Timedelta(
            days=1)  # convert to Excel fraction of a day.
        # wb = Workbook()
        # wb.excel_base_date = '1900'  #
        df_scratch_races = df_scratch_races.astype({"Status": "string"})
        #logger.debug(f'df_scratch_races.types \t= {df_scratch_races.dtypes}') # or omit ["A"]
        # ++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++
        # Note: We do a lot of column specific formating here!
        with pd.ExcelWriter(path, engine="openpyxl") as writer:
            # writer.book = wb
            df_scratch_races.to_excel(writer, sheet_name="Races", index=False)
            df_scratch_scores.to_excel(writer,
                                       sheet_name="Scratch Scores",
                                       index=False)
            df_handicap_scores.to_excel(writer,
                                        sheet_name="Handicap Scores",
                                        index=False)
            n_extra_columns = 0  # two extra created by multi-index.
            if hasattr(series, "df_competitors"):
                series.df_competitors.to_excel(writer,
                                               sheet_name="Competitors")

            # wb = writer.book
            # ==============================================================
            competitor_hcp_cols = ("G", "M", "N", "O", "P", "Q", "R")
            ws = writer.sheets["Competitors"]
            for col in competitor_hcp_cols:
                for row in range(2, ws.max_row + 1):
                    cell = ws[f"{col}{row}"]
                    cell.number_format = "0.0000"  # 4 decimal places
            # ==============================================================
            ws = writer.sheets["Races"]
            # Turn on word wrapping on column headers:
            for cell in ws[1]:
                cell.alignment = Alignment(wrap_text=True)
            ws.row_dimensions[1].height = 40
            # --------------------------------------------------------------
            # Fix float formats:
            dp4_cols = ("Q", "R", "S", "T", "U", "V", "W", "X", "Y"
                        )  # 4 decimal places
            dp1_cols = ("I", "M", "N", "Q", "V")  # one decimal place
            for col in dp4_cols:
                for row in range(2, ws.max_row + 1):
                    cell = ws[f"{col}{row}"]
                    cell.number_format = "0.0000"  # 4 decimal places
            for col in dp1_cols:
                for row in range(2, ws.max_row + 1):
                    cell = ws[f"{col}{row}"]
                    cell.number_format = "0.0"  # 1 decimal places
            # for row in ws.iter_rows(min_row=2):   # skip header if needed
            #     for cell in row:
            #         if isinstance(cell.value, float):
            #             cell.number_format = "0.0000"   # 4 decimal places
            # if isinstance(cell.value, int):
            #     cell.number_format = "0."   # 2 decimal places
            # Fix time formats:
            # min_col_number = 5     # Column E (F,G) = "Start Time", ("Finish Time", "Elapsed Time")
            # for row in ws.iter_rows(min_row=2, min_col=min_col_number, max_col=min_col_number+2, max_row=ws.max_row):
            #     for cell in row:
            time_cols = ("F", "G", "H")
            for col in time_cols:
                for row in range(2, ws.max_row + 1):
                    cell = ws[f"{col}{row}"]
                    cell.number_format = "hh:mm:ss"
            # --------------------------------------------------------------
            # Set Font size:
            for row in ws.iter_rows():
                for cell in row:
                    cell.font = Font(name="Arial", size=11)
            for cell in ws[1]:  # row 1 = first row
                cell.font = Font(name="Arial", size=10, bold=True)
            # Colour bands:
            N = len(series.df_competitors)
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
            boolean_cols = ("J", "O", "Z")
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

    # def to_spreadsheet(
    #     self,
    #     series: Series,
    #     fleet: FleetType,
    #     filename: str,
    #     index=False,
    # ):
    #     """Write complete results DataFrames to .xlsx or .ods automatically based on file extension.
    #     This is useful for debugging purposes.

    #     :param filename: output file path
    #     :param index:
    #     :returns:

    #     """
    #     scratch_scorer = series.scorer(fleet=FleetType.SCRATCH)
    #     handicap_scorer = series.scorer(fleet=FleetType.HANDICAP)
    #     df_scratch_scores = scratch_scorer.compute_series_scores()
    #     df_handicap_scores = handicap_scorer.compute_series_scores()
    #     df_scratch_races = scratch_scorer.races_with_drops_marked(df_scratch_scores)
    #     df_handicap_races = handicap_scorer.races_with_drops_marked(df_handicap_scores)

    #     ext = os.path.splitext(filename)[1].lower()
    #     if ext == ".xlsx":
    #         engine = "openpyxl"
    #     elif ext == ".ods":
    #         engine = "odf"
    #     else:
    #         raise ValueError(f"Unsupported spreadsheet extension: {ext}. Use .xlsx or .ods")

    #     # Write the DataFrame
    #     with pd.ExcelWriter(filename, engine=engine) as writer:
    #         df_scratch_races.reset_index().to_excel(writer, sheet_name="Races", index=index)
    #         df_scratch_scores.reset_index().to_excel(writer, sheet_name="Scratch Scores", index=index)
    #         df_handicap_scores.reset_index().to_excel(writer, sheet_name="Handicap Scores", index=index)
    #     print(f"✅ DataFrame written to {filename} using engine '{engine}'")
