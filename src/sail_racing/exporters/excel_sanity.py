import logging
import os
import sys
from dataclasses import dataclass
import datetime
from openpyxl.utils import get_column_letter
from openpyxl import Workbook
from openpyxl.styles import Alignment, Font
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
        """Warning: Some formating depends on the column order,
        If you change that the formatting will be on the wrong columns.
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
        df_scratch_races = scratch_scorer.races_with_drops_marked(df_scratch_scores)
        df_handicap_races = handicap_scorer.races_with_drops_marked(df_handicap_scores)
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
            raise ValueError(f"Unsupported spreadsheet extension: {ext}. Use .xlsx or .ods")
        # --------------------------------------------------------------
        # df_races["Elapsed Time"] = df_races["Elapsed Time"].apply(lambda x: str(x).split()[-1] if pd.notna(x) else "")
        # df_races["Finish Time"] = df_races["Finish Time"] / pd.Timedelta(days=1)  # convert to Excel fraction of a day.
        #

        df_races["Elapsed Time"] = df_races["Elapsed Time"] / pd.Timedelta(days=1)  # convert to Excel fraction of a day.
        # wb = Workbook()
        # wb.excel_base_date = '1900'  #
        with pd.ExcelWriter(path, engine="openpyxl") as writer:
            # writer.book = wb
            df_scratch_races.to_excel(writer, sheet_name="Races", index=False)
            df_scratch_scores.to_excel(writer, sheet_name="Scratch Scores", index=False)
            df_handicap_scores.to_excel(writer, sheet_name="Handicap Scores", index=False)
            n_extra_columns = 0  # two extra created by multi-index.
            if hasattr(series, "df_competitors"):
                series.df_competitors.to_excel(writer, sheet_name="Competitors")
                
            # wb = writer.book
            # ==============================================================
            wsr = writer.sheets["Races"]
            # Turn on word wrapping on column headers:
            for cell in wsr[1]:
                cell.alignment = Alignment(wrap_text=True)
                wsr.row_dimensions[1].height = 40
            # --------------------------------------------------------------
            # Fix float formats:
            for row in wsr.iter_rows(min_row=2):   # skip header if needed
                for cell in row:
                    if isinstance(cell.value, (int, float)):
                        cell.number_format = "0.0000"   # 2 decimal places
            # Fix time formats:
            min_col_number = 5     # Column E (F,G) = "Start Time", ("Finish Time", "Elapsed Time")
            for row in wsr.iter_rows(min_row=2, min_col=min_col_number, max_col=min_col_number+2, max_row=wsr.max_row):
                for cell in row:
                    cell.number_format = "hh:mm:ss"
            # -------------------------------------------------------------- 
            # Set Font size:
            for row in wsr.iter_rows():
                for cell in row:
                    cell.font = Font(name="Arial", size=11)
            for cell in wsr[1]:   # row 1 = first row
                cell.font = Font(name="Arial", size=10, bold=True)
            # Colour bands:
            N =  len(series.df_competitors)
            max_row = wsr.max_row
            #max_col = wsr.max_column
            for row in range(2, max_row + 1):   # skip header row
                band = (row - 2) // N
                #fill = red_fill if band % 2 == 0 else default_fill
                colour = "000000" if band % 2 == 0 else "FF0000"
                for cell in wsr[row]:   # row 1 = first row
                #for col in range(1, max_col + 1):
                    #wsr.cell(row=row, column=col).fill = fill
                    cell.font = Font(name="Arial", size=10, bold=False, color=colour)
            # ==============================================================
            df = df_scratch_races
            # logger.debug(f'df.columns.get_loc("Start Date") \t= {df.columns.get_loc("Start Date")}')
            # -------------------------------------------------------------- 
            # with pd.option_context("display.max_rows", None, "display.max_columns", None, "display.width", 0, "display.max_colwidth", None, "display.precision",
            #                        3, "display.expand_frame_repr", False):
            #     logger.debug(f'df_scratch_races \t= \n{df_scratch_races}')
            # -------------------------------------------------------------- 
        # # Detect and format columns
        #     for col_name in df.columns:
        #         lower = col_name.lower()
        #         col_idx = df.columns.get_loc(col_name) + 1  # Excel columns are 1-based
        #         col_letter = get_column_letter(col_idx)

        #         # Determine format
        #         if "time" in lower:
        #             number_format = "hh:mm"
        #         elif "date" in lower:
        #             number_format = "dd/mm/yyyy"
        #         elif pd.api.types.is_timedelta64_dtype(df[col_name]):
        #             number_format = "[h]:mm:ss"
        #         else:
        #             continue  # skip non-date/time columns

        #         logger.debug(f'col_name = "{col_name}", ColumnLetter = "{col_letter}", Format = "{number_format}".')
        #         # Apply format to all data rows (skip header)
        #         for row in range(2, ws.max_row + 1):
        #             cell = ws[f"{col_letter}{row}"]
        #             val = cell.value

        #             # Convert pandas Timestamp or Timedelta to Excel-friendly value
        #             if isinstance(val, pd.Timestamp):
        #                 cell.value = val.to_pydatetime()
        #             elif isinstance(val, pd.Timedelta):
        #                 # convert to fraction-of-day
        #                 cell.value = val / pd.Timedelta(days=1)

        #             # Only apply format if the cell is a date/time/duration
        #             if isinstance(cell.value, (datetime.datetime, datetime.time, float)):
        #                 cell.number_format = number_format
        #                 logger.debug(f'ColumnLetter:Row \t= "{col_letter}{row}", Format = "{number_format}".')

        # # Loop through dataframe columns
        # for col_name in df.columns:
        #     lower = col_name.lower()
        #     # Choose number format based on column name
        #     if " time" in lower:
        #         number_format = "hh:mm:ss"
        #         logger.debug(f'col_name \t= "{col_name}", Format = "{number_format}".')
        #     elif "date" in lower:
        #         number_format = "dd/mm/yyyy"
        #         logger.debug(f'col_name \t= "{col_name}", Format = "{number_format}".')
        #     else:
        #         continue  # skip non-date/time columns
        #     # Find Excel column letter
        #     col_idx = df.columns.get_loc(col_name) + 1 + n_extra_columns  # pyright: ignore
        #     col_letter = get_column_letter(col_idx)  # pyright: ignore
        #     logger.debug(f'col_name = "{col_name}", ColumnLetter = "{col_letter}", Format = "{number_format}".')
        #     # Apply number_format to all rows except header
        #     for row in range(2, ws.max_row + 1):
        #         cell = ws[f"{col_letter}{row}"]
        #         logger.debug(f'type(cell.value) \t= "{type(cell.value)}" at "{col_letter}{row}"')
        #         # Only apply if the value is a datetime/time
        #         if isinstance(cell.value, (datetime.time, datetime.datetime, pd.Timestamp)):
        #             cell.number_format = number_format
        #             logger.debug(f'ColumnLetter:Row \t= "{col_letter}{row}", Format = "{number_format}".')

            print(f"✅ DataFrame written to {path} using engine '{engine}'")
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
