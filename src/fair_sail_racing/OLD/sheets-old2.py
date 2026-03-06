"""Focus on schema and parsing etc.
Doesn't know about render, e.g. openpyxl"""
import logging
import re
import sys
from dataclasses import dataclass, field
from typing import Any, Optional, Pattern, Union, Callable

import numpy as np
import pandas as pd

# from openpyxl.comments import Comment
# from openpyxl.comments import Comment
# from openpyxl.styles import Font

# ##############################################################
logger = logging.getLogger(__name__)
handler = logging.StreamHandler(sys.stdout)
formatter_str: str = '%(levelname)-8s:%(filename)-15s:%(lineno)4d: %(funcName)-12s: %(message)s'
formatter = logging.Formatter(formatter_str)
handler.setFormatter(formatter)
logger.addHandler(handler)
logger.setLevel(logging.DEBUG)  # DEBUG, INFO, WARNING, ERROR
# ##############################################################


class SheetError(Exception):
    """Neatly print sheet related errors.
    raise SheetError(
        f"Missing column '{spec.name}'. "
        f"Expected something matching /{spec.pattern.pattern}/. "
        f"{spec.help or ''}",
        workbook=self.workbook,
        sheet=self.sheet_name,
    )
    """

    def __init__(self, message: str, *, workbook: str, sheet: str):
        super().__init__(f"For \"{sheet}\" in \"{workbook}\": → {message}")
        self.workbook = workbook
        self.sheet = sheet
