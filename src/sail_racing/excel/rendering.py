import logging
import sys
from dataclasses import dataclass
from typing import Any, Optional, Pattern, Union
from openpyxl.comments import Comment
from openpyxl.styles import Font

import numpy as np
import pandas as pd

from .sheets import ExcelSheet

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
class ExcelSheetBuilder:
    
    @classmethod
    def add_header_comments(cls, ws, sheet_cls: ExcelSheet):
        """"""
        for col_idx, c in enumerate(sheet_cls.COLUMNS, start=1):
            cell = ws.cell(row=1, column=col_idx)
            if c.help:
                cell.comment = Comment(c.help, "Template")
    
    @classmethod
    def add_help_row(cls, ws, sheet_cls: ExcelSheet):
        """"""
        for col_idx, c in enumerate(sheet_cls.COLUMNS, start=1):
            ws.cell(row=2, column=col_idx, value=c.help or "")
  

@dataclass
class ExcelWorkBookBuilder:

    @classmethod
    def write_help_worksheet(cls, ws, sheet_cls: ExcelSheet):
       """Note: takes worksheet not a path."""
       ws.append(["Column", "Accepted Names", "Type", "Description"])
       ws["A1"].font = Font(bold=True)
       for spec in sheet_cls.COLUMNS:
           ws.append([
               spec.name,
               spec.pattern.pattern,
               str(spec.dtype),
               spec.help or "",
           ])
           
    @classmethod
    def add_instructions_sheet(cls, wb):
        ws = wb.create_sheet("Instructions", 0)
        ws["A1"] = "How to use this workbook"
        ws["A1"].font = Font(bold=True)

        ws["A3"] = (
            "• Do not rename sheets\n"
            "• Column names may vary, but must match the documented meanings\n"
            "• Hover over column headers for help\n"
            "• Example values may be overwritten\n"
        )
    
    @classmethod
    def write_template_worksheet(cls, ws):
        pass

    # def build(self, path, sheet_classes: list[ExcelSheet]):
    #     # wb = Workbook()
    #     # # self.add_instructions(wb)
    #     for sheet_cls in sheet_classes:
    #         pass
    #     #     self.add_sheet(wb, sheet_cls)
        # wb.save(path)
    
