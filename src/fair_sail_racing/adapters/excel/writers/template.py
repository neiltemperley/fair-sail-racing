# Copyright (c) 2025-2026 Neil Temperley
# SPDX-License-Identifier: MIT
# See the LICENSE file in the project root for full license text.
# https://github.com/neiltemperley/fair-sail-racing

import logging
import sys
from dataclasses import dataclass
from pathlib import Path

from fair_sail_racing.schema import Col
from openpyxl import Workbook
from openpyxl.comments import Comment
from openpyxl.styles import Alignment, Font
from openpyxl.worksheet.worksheet import Worksheet
from openpyxl.worksheet.datavalidation import DataValidation

from ..specs.base import SheetSpec
from fair_sail_racing.adapters.excel import HANDICAP_SETTINGS, SCRATCH_SETTINGS, TEAM_SETTINGS

# from pprint import pformat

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
class WorkbookTemplateWriter:
    """
    Usage
    from fair_sail_racing.excel.writers.template import WorkbookTemplateWriter

    WorkbookTemplateWriter.write_workbook(
        "race_input_template.xlsx",
        [
            CompetitorsSheetSpec,
            RacesSheetSpec,
            DiscardsSheetSpec,
        ],
    )
    """

    @staticmethod
    def write_sheet(ws: Worksheet,
                    sheet_spec: SheetSpec,
                    sheet_name: str,
                    race_no: int | None = None) -> None:
        """Write a complete input workbook sheet with optional example data and formatting.

        :param ws: 
        :param sheet_spec: 
        :returns: None

        """

        settings_sheets = {
            HANDICAP_SETTINGS.name,
            SCRATCH_SETTINGS.name,
            TEAM_SETTINGS.name,
        }
        wrap_columns = {Col.COMMENT_DISCARDS.value, Col.COMMENT.value}

        ws.title = sheet_name  # sheet_spec.name

        # Create column headers in Spreadsheet Row 1
        for wb_col_idx, col in enumerate(sheet_spec.columns.values(), start=1):
            cell = ws.cell(row=1,
                           column=wb_col_idx,
                           value=(col.template_col_prefix + col.name))
            cell.font = Font(name="Arial", size=11, bold=True)
            cell.alignment = Alignment(wrap_text=True)
            if col.help_text:
                cell.comment = Comment(col.help_text, "FairSailRacing")
            if col.column_width:
                width = col.column_width
            else:
                width = max(len(col.name), 10)
            ws.column_dimensions[ws.cell(
                row=1, column=wb_col_idx
            ).column_letter].width = width  # pyright: ignore
            # This is too subtle!
            # if col.is_column_required:
            #     # ws.cell(row=1, column=wb_col_idx).font = Font(bold=True,
            #     cell.font = Font(name="Arial", size=11, bold=True, italic=True)

        # Freeze header on some sheets.
        if sheet_spec.freeze_panes_corner:
            ws.freeze_panes = sheet_spec.freeze_panes_corner
        ws.row_dimensions[1].height = 42

        # explicit sample rows
        rows = sheet_spec.sample_rows
        # logger.debug(f'rows \t= \n{rows}')

        # opt-in generation
        if rows is None and sheet_spec.generate_samples_from_columns:
            rows = sheet_spec.generate_sample_rows_from_columns(
                sheet_spec.columns, race_no=race_no)
        # logger.debug(f'rows \t= \n{pformat(rows)}')

        if rows:
            for wb_row_idx, row in enumerate(rows, start=2):
                if sheet_name in settings_sheets:
                    ws.row_dimensions[wb_row_idx].height = 26  # 130
                for wb_col_idx, value in enumerate(row, start=1):
                    cell = ws.cell(row=wb_row_idx, column=wb_col_idx)
                    # logger.debug(f'value \t= \n{value}')
                    cell.value = value  # type: ignore
                    sheet_col = list(sheet_spec.columns.values())[wb_col_idx -
                                                                  1]

                    col_name = list(sheet_spec.columns.keys())[wb_col_idx - 1]
                    if (sheet_name in settings_sheets) and (col_name
                                                            in wrap_columns):
                        cell.font = Font(name="Arial", size=9, bold=False)
                        cell.alignment = Alignment(wrap_text=True,
                                                   vertical="top")

                    if sheet_col.cell_number_format:
                        cell.number_format = sheet_col.cell_number_format

                    # Create drop-down lists:
                    if (sheet_col.value_range is not None):
                        drop_down: DataValidation = DataValidation(
                            type="list",
                            formula1=f'"{", ".join(sheet_col.value_range)}"',
                            allow_blank=False,
                        )
                        if ((sheet_name in settings_sheets and wb_row_idx == 2)
                                or not sheet_name in settings_sheets):
                            ws.add_data_validation(drop_down)
                            cell = ws.cell(row=wb_row_idx, column=wb_col_idx)
                            # In this case value is the index.
                            cell.value = sheet_col.value_range[value]  # type: ignore yapf: disable
                            drop_down.add(cell)
        return

    @classmethod
    def write_workbook(cls, path: Path, sheet_specs: list[SheetSpec]):
        wb = Workbook()
        wb.remove(wb.active)  # type: ignore[arg-type]

        for spec in sheet_specs:
            if "Race" in spec.name and spec.n_sample_sheet_repeats:
                for n in range(1, spec.n_sample_sheet_repeats + 1):
                    ws = wb.create_sheet()
                    cls.write_sheet(ws, spec, f'{spec.name} {n}', race_no=n)
            else:
                ws = wb.create_sheet()
                cls.write_sheet(ws, spec, spec.name)
        wb.save(path)
        return


def write_help_workbook(path: Path, sheet_classes):
    wb = Workbook()
    wb.remove(wb.active)  # type: ignore[arg-type]

    for sheet_cls in sheet_classes:
        ws = wb.create_sheet(f"{sheet_cls.__name__} Help")
        sheet_cls.write_help_worksheet(ws)

    wb.save(path)


def create_blank_workbook(
    path: str,
    sheet_classes,
):
    wb = Workbook()
    wb.remove(wb.active)  # remove default sheet # type: ignore[arg-type]

    for sheet_cls in sheet_classes:
        ws = wb.create_sheet(sheet_cls.__name__.replace(Col.SHEET, ""))

        # Header row
        for wb_col_idx, spec in enumerate(sheet_cls.column_order(), start=1):
            cell = ws.cell(row=1, column=wb_col_idx, value=spec.name)
            cell.font = Font(bold=True)
            cell.alignment = Alignment(horizontal="center")
            if spec.help:
                cell.comment = Comment(spec.help, "Template")

        # Example row
        for wb_col_idx, spec in enumerate(sheet_cls.column_order(), start=1):

            if spec.example is not None:
                ws.cell(row=2, column=wb_col_idx, value=spec.example)

        # Optional: mark required columns
        for wb_col_idx, spec in enumerate(sheet_cls.column_order(), start=1):
            if not spec.is_required:
                ws.cell(row=1, column=wb_col_idx).font = Font(bold=True,
                                                              italic=True)

        # Freeze header
        ws.freeze_panes = "A2"

        # Column widths
        for wb_col_idx, spec in enumerate(sheet_cls.column_order(), start=1):
            width = max(len(spec.name), 12)
            ws.column_dimensions[ws.cell(
                row=1, column=wb_col_idx).column_letter].width = width + 2

    wb.save(path)
