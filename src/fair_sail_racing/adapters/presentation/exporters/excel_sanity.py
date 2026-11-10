# Copyright (c) 2025-2026 Neil Temperley
# SPDX-License-Identifier: MIT
# See the LICENSE file in the project root for full license text.
# https://github.com/neiltemperley/fair-sail-racing

import logging
import os
import sys
from dataclasses import dataclass

import pandas as pd
from openpyxl.formatting.rule import FormulaRule
from openpyxl.styles import Alignment, Font, PatternFill

from fair_sail_racing.schema import Col
from fair_sail_racing.utils import race_cols_order
from .base import Exporter

# ##############################################################
logger = logging.getLogger(__name__)
handler = logging.StreamHandler(sys.stdout)
formatter_str: str = '%(levelname)-8s:%(filename)-15s:%(lineno)4d: %(funcName)-12s: %(message)s'
formatter = logging.Formatter(formatter_str)
handler.setFormatter(formatter)
logger.addHandler(handler)
logger.setLevel(logging.WARNING)  # DEBUG, INFO, WARNING, ERROR
# logger.setLevel(logging.INFO)
# ##############################################################


def column_number_to_excel(n: int) -> str:
    """Convert a number 1,2... to Excel column id A, B...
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
    """Format WorkSheet columns

    :param ws: worksheet
    :param df: display frame
    :param race_cols_order: 
    :param race_number_fmts: format specs
    :param offset: Skip index columns.
    :returns: 

    """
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
        if group is None:
            logger.debug(f'Sheet: "{ws.title}": \tCol "{col}". Not found!') # yapf: disable
            continue
        elif group == "bool":
            logger.info(f'Sheet: "{ws.title}": \tCol "{col}": \t\t'
            f'Excel col = "{map_cols_to_excel[col]}", boolean.') # yapf: disable
            c = map_cols_to_excel[col]
            rng = f"{c}2:{c}{max_row}"
            ws.conditional_formatting.add(
                rng, FormulaRule(formula=[f"{c}2=TRUE"], fill=green_fill))
            ws.conditional_formatting.add(
                rng, FormulaRule(formula=[f"{c}2=FALSE"], fill=red_fill))
        else:
            fmt = lookup_by_col.get(col, {}).get("fmt")
            if not fmt:
                logger.error(
                    f'Sheet: "{ws.title}": Col "{col}" not found in race_number_fmts!'
                )
                continue
            logger.info(f'Sheet: "{ws.title}": \tCol name "{col}": \t\t'
            f'Excel col = "{map_cols_to_excel[col]}", fmt = "{fmt}"') # yapf: disable
            for row in range(2, ws.max_row + 1):
                cell = ws[f"{map_cols_to_excel[col]}{row}"]
                cell.number_format = fmt


@dataclass
class ExcelSanityExporter(Exporter):
    """Exports all series data to an Excel Workbook for cross-checking and sanity review."""

    def export(  # pyright: ignore 
        self,
        filename_core: str = "",
        filename_ext: str = "",
    ):
        """Warning: Most of the formating depends on the column order,
        If you change columns the formatting will be on the wrong columns.
        :param series: 
        :returns: none
        """
        filename = self.build_filename(self.filename_stem, filename_core,
                                       filename_ext)
        path = self._path(f"{filename}")
        # scratch_scores, handicap_scores, df_races_annotated = series.score_series() # yapf: disable
        # --------------------------------------------------------------
        # Trigger calculations:
        # These property assignments trigger calculations:
        series_division_scratch_scores = self.series.division_series_results.scratch.final
        series_division_handicap_scores = self.series.division_series_results.handicap.final
        if self.series.competitor_data.df_teams.empty:
            series_team_scratch_scores = None
            series_team_handicap_scores = None
            df_races_scratch_team_scored = None
        else:
            series_team_scratch_scores = self.series.team_series_results.scratch.final # type: ignore
            series_team_handicap_scores = self.series.team_series_results.handicap.final # type: ignore
            df_races_scratch_team_scored = self.series.race_results.scratch.df_for_team_series_scoring.copy() # type: ignore
            # logger.warning('df_races_scratch_team_scored \t= \n%s', df_races_scratch_team_scored.to_string(max_rows=14, float_format=lambda x: f"{x:.3f}")) # yapf: disable

        # --------------------------------------------------------------

        df_races_basic = self.series.race_results.scratch.df_base.copy()
        # df_races_basic = self.series.race_results.scratch.df_for_analysis.copy()
        df_races_handicap_analysis = self.series.race_results.handicap.df_for_analysis.copy()
        df_races_scratch_scored = series_division_scratch_scores.df_races_scored.copy()
        df_races_handicap_scored = series_division_handicap_scores.df_races_scored.copy()


        # df_races_scratch_annotated = series.series_scores_scratch.final().df_races_scored
        # Must convert to object before creating blanks:
        df_races_basic = df_races_basic.astype(object).fillna("")
        # Tidy ALL times prior to display:
        # df_races_annotated = df_races_annotated.map(format_time)

        # --------------------------------------------------------------
        ext = os.path.splitext(filename)[1].lower()
        if ext == ".xlsx":
            engine = "openpyxl"
        elif ext == ".ods":
            logger.error('Open Office output probably won\'t work!')
            engine = "odf"
        else:
            raise ValueError(
                f"Unsupported spreadsheet extension: {ext}. Use .xlsx")
        # --------------------------------------------------------------
        # logger.debug(
        #     f'df_races_annotated.types \t= \n{df_races_annotated.dtypes}'
        # )  # or df.dtypes["A"]
        # df_races_annotated = df_races_annotated.astype(
        #     {Col.SCORING_CODE: "string"})
        # logger.debug(
        #     f'df_races_annotated.types \t= \n{df_races_annotated.dtypes}'
        # )  # or df.dtypes["A"]
        # ++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++
        # Sheet names:
        RACES_SCRATCH = "Races Scratch"
        RACES_HANDICAP = "Races Handicap"
        RACES_SCRATCH_SCORED = "Races Scratch Scored"
        RACES_HANDICAP_SCORED = "Races Handicap Scored"
        SERIES_DIVISION_SCRATCH_SCORES = "Series Division Scr Scores"
        SERIES_DIVISION_HANDICAP_SCORES = "Series Division Hcp Scores"
        SERIES_TEAM_SCRATCH_SCORES = "Series Team Scr Scores"
        SERIES_TEAM_HANDICAP_SCORES = "Series Team Hcp Scores"
        COMPETITORS = "Competitors"
        #
        # Note: We do a lot of column specific formating here!
        with pd.ExcelWriter(path, engine="openpyxl") as writer:
            # if hasattr(self.series.competitor_data, "df"):
            df_competitors = self.series.competitor_data.df.copy()
            df_competitors = df_competitors.fillna("")
            df_competitors.reset_index().to_excel(writer,
                                                  sheet_name=COMPETITORS,
                                                  index=False)
            # .reset_index() puts indexes as columns for viewing:
            df_races_basic.reset_index().to_excel(writer,
                                                      sheet_name=RACES_SCRATCH,
                                                      index=False)
            df_races_handicap_analysis.reset_index().to_excel(writer,
                                                              sheet_name=RACES_HANDICAP,
                                                              index=False)
            assert not isinstance(df_races_scratch_scored.index, pd.MultiIndex), "Must be multi-index!"
            df_races_scratch_scored.reset_index().to_excel(writer,
                                                           sheet_name=RACES_SCRATCH_SCORED,
                                                           index=False)
            df_races_handicap_scored.reset_index().to_excel(writer,
                                                           sheet_name=RACES_HANDICAP_SCORED,
                                                           index=False)
            # Series scores:
            series_division_scratch_scores.df_series_scores.reset_index().to_excel(
                writer, sheet_name=SERIES_DIVISION_SCRATCH_SCORES, index=False)
            series_division_handicap_scores.df_series_scores.reset_index().to_excel(
                writer, sheet_name=SERIES_DIVISION_HANDICAP_SCORES, index=False)

            if not self.series.competitor_data.df_teams.empty:
                series_team_scratch_scores.df_series_scores.reset_index().to_excel( # type: ignore 
                    writer, sheet_name=SERIES_TEAM_SCRATCH_SCORES, index=False)
                series_team_handicap_scores.df_series_scores.reset_index().to_excel( # type: ignore 
                    writer, sheet_name=SERIES_TEAM_HANDICAP_SCORES, index=False)
                # ==============================================================
            # competitor_fmts: dict = {
            #     "dp0": {"fmt": "0.",
            #             "cols": ("N"),
            #             },
            #     "dp4": {"fmt": "0.0000",
            #             "cols": ("J",),
            #             },
            # }
            # # competitor_hcp_cols = ("H", "N", "O", "P", "Q", "R", "S")
            # # competitor_dp0_cols = ("M")

            # wsc = writer.sheets[COMPETITORS]
            # for val in competitor_fmts.values():
            #     for col in val["cols"]:
            #         for row in range(2, wsc.max_row + 1):
            #             cell = wsc[f"{col}{row}"]
            #             cell.number_format = val["fmt"]
            # for col in competitor_hcp_cols:
            #     for row in range(2, ws.max_row + 1):
            #         cell = ws[f"{col}{row}"]
            #         cell.number_format = "0.0000"  # 4 decimal places
            # for col in competitor_dp0_cols:
            #     for row in range(2, ws.max_row + 1):
            #         cell = ws[f"{col}{row}"]
            #         cell.number_format = "0."  # 0 decimal places
            # ==============================================================
            # These will be formated if these columns are found in df_races
            race_number_fmts: dict[str, dict] = {
                "dp0": {"fmt": "0.",
                        "cols": [Col.YARDSTICK, Col.RANK_RACE_HANDICAP, Col.RANK_RACE_SCRATCH,]
                        },
                "dp1": {"fmt": "0.0",
                        "cols": [Col.TIME_ELAPSED_RAW,
                                 Col.TIME_YARDSTICK_SCRATCH, Col.TIME_YARDSTICK_HANDICAP_POST_REDRESS,
                                 Col.TIME_PLACING_SCRATCH, Col.TIME_PLACING_HANDICAP,
                                 Col.TIME_HANDICAP_HARMONIC_MEAN,
                                 Col.POINTS_RACE_HANDICAP, Col.POINTS_RACE_SCRATCH,
                                 Col.POINTS_RACE_HANDICAP_ADJUSTED, Col.POINTS_RACE_SCRATCH_ADJUSTED,
                                ],
                        },
                "dp2": {"fmt": "0.00",
                        "cols": [Col.BLEND_FACTOR, Col.NOMINAL_BLEND_FACTOR],
                        },
                "dp4": {"fmt": "0.0000",
                        "cols": [Col.PERFORMANCE_RACE_SCRATCH, Col.PERFORMANCE_RACE_SCRATCH_MEAN, Col.PERFORMANCE_RACE_SCRATCH_STD_DEV, Col.PERFORMANCE_RACE_SCRATCH_MEAN_ABS_DEVN,
                                 Col.PERFORMANCE_RACE_HANDICAP, Col.PERFORMANCE_RACE_HANDICAP_MEAN, Col.PERFORMANCE_RACE_HANDICAP_STD_DEV,
                                 Col.PERFORMANCE_INCREASE, Col.HANDICAP_PRE_SERIES,
                                 Col.HANDICAP_PRE_RACE, Col.HANDICAP_PRE_RACE_MEAN,  Col.HANDICAP_PRE_RACE_STD_DEV,
                                 Col.HANDICAP_POST_RACE, Col.HANDICAP_POST_RACE_MEAN,  Col.HANDICAP_POST_RACE_STD_DEV,
                                 Col.HANDICAP_POST_SERIES,
                                 Col.PERFORMANCE_FLEET_RACE,
                                 Col.RACE_CHAOS, Col.RISK_APPETITE,
                                 Col.PERFORMANCE_FIT_INITIAL_CAPABILITY_LOG,
                                 Col.PERFORMANCE_FIT_IMPROVEMENT_PER_RACE_LOG,
                                 Col.RACE_RANDOMNESS,
                                 # Col.PERFORMANCE_FIT_IMPROVEMENT_PER_RACE_STD_DEVN,
                                 ],
                        },
                "time": {"fmt": "hh:mm:ss",
                         "cols": [Col.TIME_START_HMS, Col.TIME_FINISH_HMS, Col.TIME_ELAPSED_HMS, Col.TIME_LAG_RACE_YARDSTICK, Col.TIME_LAG_RACE_HANDICAP],
                         },
                "bool": {"fmt": "",
                         "cols": [
                             Col.NOMINAL_HER, Col.FIRST_VALID_PRE_RACE_HANDICAP,
                             Col.DISCARD_SCRATCH, Col.DISCARD_HANDICAP, Col.DISCARD_TEAM_SCRATCH, Col.DISCARD_TEAM_HANDICAP,
                             Col.AVERAGING, Col.REGISTERED, Col.PARTICIPANT],
                },

            } # yapf: disable

            # ==============================================================
            DATA_FONT_SIZE = 11 # pt Note: header is smaller.
            race_wsheets = { # These get special colour banding by race no.
                "rs": {"ws": writer.sheets[RACES_SCRATCH],
                       "df": df_races_basic,
                       "offset": 1, # column offset
                       },
                "rh": {"ws": writer.sheets[RACES_HANDICAP],
                       "df": df_races_handicap_analysis,
                       "offset": 1,
                       },
            } # yapf: disable
            all_wsheets = { # These get data formatting:
               "c": {"ws": writer.sheets[COMPETITORS],
                     "df": df_competitors, # pyright: ignore 
                     "offset": 1,
                     },
                **race_wsheets,
               "rss": {"ws": writer.sheets[RACES_SCRATCH_SCORED],
                        "df": series_division_scratch_scores.df_races_scored,
                        "offset": 1,
                        },
                "hss": {"ws": writer.sheets[RACES_HANDICAP_SCORED],
                        "df": series_division_handicap_scores.df_races_scored,
                        "offset": 1,
                        },
               "sdss": {"ws": writer.sheets[SERIES_DIVISION_SCRATCH_SCORES],
                        "df": series_division_scratch_scores.df_series_scores,
                        "offset": 1,
                        },
               "sdhs": {"ws": writer.sheets[SERIES_DIVISION_HANDICAP_SCORES],
                       "df": series_division_handicap_scores.df_series_scores,
                        "offset": 1,
                       },
            } # yapf: disable
            if not self.series.competitor_data.df_teams.empty:
                all_wsheets.update({
                    "stss": {"ws": writer.sheets[SERIES_TEAM_SCRATCH_SCORES],
                             "df": series_team_scratch_scores.df_series_scores, # type: ignore 
                             "offset": 1,
                             },
                    "sths": {"ws": writer.sheets[SERIES_TEAM_HANDICAP_SCORES],
                             "df": series_team_handicap_scores.df_series_scores, # type: ignore 
                             "offset": 1,
                             },
                }) # yapf: disable

            # --------------------------------------------------------------
            for id, sheet in all_wsheets.items():
                # Turn on word wrapping on column headers:
                for cell in sheet["ws"][1]:
                    cell.alignment = Alignment(wrap_text=True)
                sheet["ws"].row_dimensions[1].height = 60
                #
                format_ws_columns(sheet["ws"], sheet["df"], race_cols_order,
                                  race_number_fmts=race_number_fmts, offset=sheet["offset"])
                # Set Font size:
                for row in sheet["ws"].iter_rows():
                    for cell in row:
                        cell.font = Font(name="Arial", size=DATA_FONT_SIZE)
                for cell in sheet["ws"][1]:  # row 1 = first row
                    cell.font = Font(name="Arial", size=DATA_FONT_SIZE-1, bold=True)

                sheet["ws"].freeze_panes = "B2"  # top left corner of unfrozen section
                # Approx column width:
                if id != "c":   # Not competitor sheet:
                    # for ws in wss[:-1]:
                    for col in sheet["ws"].columns:
                        data_cells = col[1:]  # skip header
                        if not data_cells:
                            continue
                        max_len = max(
                            len(str(cell.value)) if cell.value is not None else 0
                            for cell in data_cells)
                        sheet["ws"].column_dimensions[col[0].column_letter].width = max(
                            max_len * 0.55, 7) # max_len * 0.75, 7

            # --------------------------------------------------------------
            # Colour bands by Race No:
            for id, sheet in race_wsheets.items():
                N = len(df_competitors) # pyright: ignore
                max_row = sheet["ws"].max_row
                for row in range(2, max_row + 1):  # skip header row
                    band = (row - 2) // N
                    #fill = red_fill if band % 2 == 0 else default_fill
                    colour = "000000" if band % 2 == 0 else "AA0000"
                    for cell in sheet["ws"][row]:  # row 1 = first row
                        #for col in range(1, max_col + 1):
                        #wsr.cell(row=row, column=col).fill = fill
                        cell.font = Font(name="Arial",
                                         size=DATA_FONT_SIZE,
                                         bold=False,
                                         color=colour)

            logger.info(
                f"✅ DataFrame written to {path} using engine '{engine}'")
        return path
