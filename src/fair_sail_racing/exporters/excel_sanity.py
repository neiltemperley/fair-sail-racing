import logging
import os
import sys
from dataclasses import dataclass
from pprint import pformat

import pandas as pd
from openpyxl.formatting.rule import FormulaRule
from openpyxl.styles import Alignment, Font, PatternFill

from ..columns.canonical import Col
from ..series import Series
from ..utils import race_cols_order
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


def column_number_to_excel(n: int) -> str:
    """Convert a number 1,2... to Excel A, B...
    :param n: column number
    :returns: 

    """
    result = ""
    while n > 0:
        n -= 1
        n, r = divmod(n, 26)
        result = chr(65 + r) + result
    return result


def columns_to_excel_map(df: pd.DataFrame,
                         columns: list[Col],
                         offset: int = 0) -> dict[Col, str]:
    """Map a list of column names to Excel column letters in the
    order they appear in df.
    :param columns: column names matching a dataframe that will be written to Excel.
    :param offset: Offset of first DataFrame data column when in Excel.
                   Allows for indexes being converted to an Excel column
    :returns: 

    """
    col_lookup = {str(c): c for c in columns}
    mapping: dict[Col, str] = {}
    for i, col in enumerate(df.columns):
        if col in col_lookup:
            mapping[col_lookup[col]] = column_number_to_excel(offset + i + 1)
    # logger.debug(f'mapping \t= \n{pformat(mapping)}')
    return mapping


def format_ws_columns(ws,
                      df: pd.DataFrame,
                      race_cols_order: list[Col],
                      race_number_fmts: dict,
                      offset: int = 2):
    map_cols_to_excel = columns_to_excel_map(df,
                                             race_cols_order,
                                             offset=offset)
    # Reshape to make a lookup:
    lookup_by_col: dict[str, dict[str, str]] = {}
    for key, spec in race_number_fmts.items():
        for col in spec["cols"]:
            if col in lookup_by_col:
                raise ValueError(f"Duplicate format assignment for {col}")
            lookup_by_col[col] = {
                "fmt": spec["fmt"],
                "group": key,
            }
    max_row = ws.max_row
    green_fill = PatternFill(fill_type="solid", fgColor="C6EFCE")  # pale red
    red_fill = PatternFill(fill_type="solid", fgColor="FFC7CE")  # pale green
    for col in df.columns:
        group = lookup_by_col.get(col, {}).get("group")
        if group == "bool":
            # logger.debug(f'col \t= {col}')
            # logger.debug(f'map_cols_to_excel[col] \t= {map_cols_to_excel[col]}') # yapf: disable
            c = map_cols_to_excel[col]
            rng = f"{c}2:{c}{max_row}"
            ws.conditional_formatting.add(
                rng, FormulaRule(formula=[f"{c}2=TRUE"], fill=green_fill))
            ws.conditional_formatting.add(
                rng, FormulaRule(formula=[f"{c}2=FALSE"], fill=red_fill))
        else:
            fmt = lookup_by_col.get(col, {}).get("fmt")
            if not fmt:
                # logger.error(f'Col "{col}" not found in race_number_fmts!')
                continue
            for row in range(2, ws.max_row + 1):
                cell = ws[f"{map_cols_to_excel[col]}{row}"]
                cell.number_format = fmt


@dataclass
class ExcelSanityExporter(Exporter):
    """Exports all series data for cross-checking and sanity review."""
    filename: str = "sanity_check.xlsx"

    def export(
            self,
            series: Series,
            table_key: str = "",  # not used
            is_copy_to_excel: bool = False,  # not used
    ):
        """Warning: Most of the formating depends on the column order,
        If you change columns the formatting will be on the wrong columns.
        :param series: 
        :returns: none
        """

        path = self._path(f"{self.filename}")
        # scratch_scores, handicap_scores, df_races_annotated = series.score_series() # yapf: disable
        # These property assignments trigger calculations:
        scratch_scores = series.series_scores_scratch.final()
        handicap_scores = series.series_scores_handicap.final()
        df_races_basic = series.races.scratch.df_core.copy()
        df_races_scratch_scored = scratch_scores.df_races_scored.copy()
        df_races_handicap_scored = handicap_scores.df_races_scored.copy()

        # df_races_scratch_annotated = series.series_scores_scratch.final().df_races_scored
        # Must convert to object before creating blanks:
        df_races_basic = df_races_basic.astype(object).fillna("")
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
            df_races_basic.reset_index().to_excel(writer,
                                                      sheet_name="Races",
                                                      index=False)
            df_races_scratch_scored.reset_index().to_excel(writer,
                                                           sheet_name="Races Scratch Scored",
                                                           index=False)
            df_races_handicap_scored.reset_index().to_excel(writer,
                                                           sheet_name="Races Handicap Scored",
                                                           index=False)
            scratch_scores.df_scores.reset_index().to_excel(
                writer, sheet_name="Series Scratch Scores", index=False)
            handicap_scores.df_scores.reset_index().to_excel(
                writer, sheet_name="Series Handicap Scores", index=False)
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
            # These will be formated if these columns are found in df_races
            race_number_fmts: dict[str, dict] = {
                "dp0": {"fmt": "0.",
                        "cols": [Col.YARDSTICK, Col.RANK_RACE_HANDICAP, Col.RANK_RACE_SCRATCH,]
                        },
                "dp1": {"fmt": "0.0",
                        "cols": [Col.TIME_ELAPSED, Col.TIME_YARDSTICK, Col.TIME_HANDICAP,
                                 Col.TIME_HANDICAP_HARMONIC_MEAN,
                                 Col.POINTS_RACE_HANDICAP, Col.POINTS_RACE_SCRATCH,
                                 Col.POINTS_RACE_HANDICAP_ADJUSTED, Col.POINTS_RACE_SCRATCH_ADJUSTED,
                                ],
                        },
                "dp2": {"fmt": "0.00",
                        "cols": [Col.BLEND_FACTOR, Col.NOMINAL_BLEND_FACTOR, Col.RACE_CHAOS_PCT, Col.RISK_APPETITE_PCT, Col.PERFORMANCE_FLEET_RACE_PCT],
                        },
                "dp4": {"fmt": "0.0000",
                        "cols": [Col.PERFORMANCE_RACE_SCRATCH, Col.PERFORMANCE_RACE_SCRATCH_MEAN, Col.PERFORMANCE_RACE_SCRATCH_STD_DEV, Col.PERFORMANCE_RACE_SCRATCH_MEAN_ABS_DEVN,
                                 Col.PERFORMANCE_RACE_HANDICAP, Col.PERFORMANCE_RACE_HANDICAP_MEAN, Col.PERFORMANCE_RACE_HANDICAP_STD_DEV,
                                 Col.PERFORMANCE_INCREASE,
                                 Col.HANDICAP_PRE_RACE, Col.HANDICAP_PRE_RACE_MEAN,  Col.HANDICAP_PRE_RACE_STD_DEV,
                                 Col.HANDICAP_POST_RACE, Col.HANDICAP_POST_RACE_MEAN,  Col.HANDICAP_POST_RACE_STD_DEV,
                                 Col.PERFORMANCE_FLEET_RACE,
                                 Col.RACE_CHAOS, Col.RISK_APPETITE,
                                 Col.PERFORMANCE_FIT_LOG_INITIAL_CAPABILITY,
                                 Col.PERFORMANCE_FIT_LOG_IMPROVEMENT_PER_RACE,
                                 Col.RACE_RANDOMNESS,
                                 # Col.PERFORMANCE_FIT_IMPROVEMENT_PER_RACE_STD_DEVN,
                                 ],
                        },
                "time": {"fmt": "hh:mm:ss",
                         "cols": [Col.TIME_START_HMS, Col.TIME_FINISH_HMS, Col.TIME_ELAPSED_HMS, Col.TIME_LAG_RACE_YARDSTICK, Col.TIME_LAG_RACE_HANDICAP],
                         },
                "bool": {"fmt": "",
                         "cols": [Col.VALID, Col.NOMINAL_HER, Col.FIRST_VALID_PRE_RACE_HANDICAP,
                                  Col.DISCARD_SCRATCH, Col.DISCARD_HANDICAP, Col.AVERAGING, Col.REGISTERED],
                },

            } # yapf: disable

            format_ws_columns(ws, df_races_basic, race_cols_order, race_number_fmts=race_number_fmts, offset=2)

            # for key, val in race_number_fmts.items():
            #     if key == "bool":
            #         for col in val["cols"]:
            #             c = race_map[col]
            #             rng = f"{c}2:{c}{max_row}"
            #             ws.conditional_formatting.add(
            #                 rng, FormulaRule(formula=[f"{c}2=TRUE"],
            #                                  fill=green_fill))
            #             ws.conditional_formatting.add(
            #                 rng, FormulaRule(formula=[f"{c}2=FALSE"], fill=red_fill))
            #     else:
            #         for col in val["cols"]:
            #             if col not in race_map.keys():
            #                 logger.error(f'{col!r} not found in race_map \t= \n{race_map.keys()}')
            #                 continue
            #             for row in range(2, ws.max_row + 1):
            #                 cell = ws[f"{race_map[col]}{row}"]
            #                 cell.number_format = val["fmt"]
            # --------------------------------------------------------------
            # Set Font size:
            for row in ws.iter_rows():
                for cell in row:
                    cell.font = Font(name="Arial", size=11)
            for cell in ws[1]:  # row 1 = first row
                cell.font = Font(name="Arial", size=10, bold=True)
            # Colour bands:
            N = len(df_competitors) # pyright: ignore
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
            # # Colour the boolean columns:
            # boolean_cols = ("P", "V", "Y", "AP", "AQ")
            # green_fill = PatternFill(fill_type="solid",
            #                          fgColor="C6EFCE")  # pale red
            # red_fill = PatternFill(fill_type="solid",
            #                        fgColor="FFC7CE")  # pale green
            # for col in boolean_cols:
            #     rng = f"{col}2:{col}{max_row}"
            #     ws.conditional_formatting.add(
            #         rng, FormulaRule(formula=[f"{col}2=TRUE"],
            #                          fill=green_fill))
            #     ws.conditional_formatting.add(
            #         rng, FormulaRule(formula=[f"{col}2=FALSE"], fill=red_fill))
            # --------------------------------------------------------------
            ws.freeze_panes = "C2"  # top left corner of unfrozen section
            # ==============================================================
            wsheets = { #
                "rss": {"ws": writer.sheets["Races Scratch Scored"],
                        "df": scratch_scores.df_races_scored,
                        "offset": 1,
                        },
                "hss": {"ws": writer.sheets["Races Handicap Scored"],
                        "df": handicap_scores.df_races_scored,
                        "offset": 1,
                        },
               "sss": {"ws": writer.sheets["Series Scratch Scores"],
                        "df": scratch_scores.df_scores,
                        "offset": 1,
                        },
               "shs": {"ws": writer.sheets["Series Handicap Scores"],
                       "df": handicap_scores.df_scores,
                        "offset": 1,
                       },
               "c": {"ws": writer.sheets["Competitors"],
                     "df": df_competitors, # pyright: ignore 
                     "offset": 1,
                     },
            }
            for id, sheet in wsheets.items():
                # Turn on word wrapping on column headers:
                for cell in sheet["ws"][1]:
                    cell.alignment = Alignment(wrap_text=True)
                sheet["ws"].row_dimensions[1].height = 40
                #
                format_ws_columns(sheet["ws"], sheet["df"], race_cols_order,
                                  race_number_fmts=race_number_fmts, offset=sheet["offset"])
                # Set Font size:
                for row in sheet["ws"].iter_rows():
                    for cell in row:
                        cell.font = Font(name="Arial", size=11)
                for cell in sheet["ws"][1]:  # row 1 = first row
                    cell.font = Font(name="Arial", size=10, bold=True)

                sheet["ws"].freeze_panes = "B2"  # top left corner of unfrozen section
                # Approx column width:
                if id != "c":
                    # for ws in wss[:-1]:
                    for col in sheet["ws"].columns:
                        data_cells = col[1:]  # skip header
                        if not data_cells:
                            continue
                        max_len = max(
                            len(str(cell.value)) if cell.value is not None else 0
                            for cell in data_cells)
                        ws.column_dimensions[col[0].column_letter].width = max(
                            max_len * 0.75, 7)


            # ==============================================================

            # wss = (writer.sheets["Series Scratch Scores"],
            #        writer.sheets["Series Handicap Scores"],
            #        writer.sheets["Competitors"])


            # for ws in wss:
            #     # Turn on word wrapping on column headers:
            #     for cell in ws[1]:
            #         cell.alignment = Alignment(wrap_text=True)
            #     ws.row_dimensions[1].height = 40
            #     # Set Font size:
            #     for row in ws.iter_rows():
            #         for cell in row:
            #             cell.font = Font(name="Arial", size=11)
            #     for cell in ws[1]:  # row 1 = first row
            #         cell.font = Font(name="Arial", size=10, bold=True)
            # ws.freeze_panes = "B2"  # top left corner of unfrozen section
            # # Approx column width:
            # for ws in wss[:-1]:
            #     for col in ws.columns:
            #         data_cells = col[1:]  # skip header
            #         if not data_cells:
            #             continue
            #         max_len = max(
            #             len(str(cell.value)) if cell.value is not None else 0
            #             for cell in data_cells)
            #         ws.column_dimensions[col[0].column_letter].width = max(
            #             max_len * 0.75, 7)
            # ==============================================================
            logger.info(
                f"✅ DataFrame written to {path} using engine '{engine}'")
        return path
