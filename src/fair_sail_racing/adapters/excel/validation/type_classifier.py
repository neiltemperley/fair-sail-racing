# Copyright (c) 2025-2026 Neil Temperley
# SPDX-License-Identifier: MIT
# See the LICENSE file in the project root for full license text.
# https://github.com/neiltemperley/fair-sail-racing

import logging
import math
import sys
from datetime import datetime, time, timedelta
from enum import StrEnum
from typing import Any

import pandas as pd
from fair_sail_racing.adapters.excel.specs.base import SheetSpec
from fair_sail_racing.pipeline.race.code_specs import scoring_codes

# ##############################################################
logger = logging.getLogger(__name__)
handler = logging.StreamHandler(sys.stdout)
formatter_str: str = '%(levelname)-8s:%(filename)-15s:%(lineno)4d: %(funcName)-12s: %(message)s'
formatter = logging.Formatter(formatter_str)
handler.setFormatter(formatter)
logger.addHandler(handler)
logger.setLevel(logging.DEBUG)  # DEBUG, INFO, WARNING, ERROR
# ##############################################################


class CellType(StrEnum):
    STRING = "STRING"
    BOOL = "BOOL"
    INT = "INT"
    INT_STR = "INT_STR"
    FLOAT = "FLOAT"
    FLOAT_STR = "FLOAT_STR"
    DATETIME = "DATETIME"
    DATETIME_STR = "DATETIME_STR"
    TIME = "TIME"
    TIME_STR = "TIME_STR"
    SCORING_CODE = "SCORING_CODE"
    UNKNOWN = "UNKNOWN"


def is_int_string(value: str) -> bool:
    """Return True if value represents an integer."""
    try:
        int(value)
    except ValueError:
        return False
    return True


def is_float_string(value: str) -> bool:
    """Return True if value represents a float."""
    try:
        float(value)
    except ValueError:
        return False
    return True


def is_scoring_code(value: str) -> bool:
    """Return True if value is a recognised scoring code.
    Used to check if a code is in the wrong column."""
    is_scoring_code = value.strip().upper() in scoring_codes(is_RRS_only=False)
    return is_scoring_code


def is_datetime_string(value: str) -> bool:
    """Return True if value can be interpreted as a datetime."""
    try:
        pd.to_datetime(value)
    except (TypeError, ValueError):
        return False
    return True


def is_time_string(value: str) -> bool:
    """Return True if value can be interpreted as a time or timedelta."""
    # logger.debug(f'Check timedelta        \t= {value}') # yapf: disable
    try:
        pd.to_timedelta(value)
    except (TypeError, ValueError):
        return False
    # logger.debug(f'pd.to_timedelta(value) \t= {pd.to_timedelta(value)}') # yapf: disable
    return True


def classify_cell(value: Any) -> CellType | object:
    """Classify the raw value found in a spreadsheet cell.
    Note: A user may accidentally enter numbers, dates, times as strings.
    Usage: df_types = df.map(classify_cell) """

    if value is pd.NA or value is pd.NaT or (isinstance(value, float)
                                             and math.isnan(value)):
        return pd.NA
    # if value is pd.NA or value is None:
    #     # NOTE: pandas will probably allocate a type so this may not be seen.
    #     return pd.NA

    # Order matters: Check for time before datetime.
    if isinstance(value, (time, timedelta)):
        # Note: From excel we usually see a time not timedelta.
        return CellType.TIME
    if isinstance(value, datetime):
        return CellType.DATETIME

    # Order matters: check these after times and datetimes.
    if isinstance(value, bool):
        return CellType.BOOL
    if isinstance(value, int):
        return CellType.INT
    if isinstance(value, float):
        return CellType.FLOAT

    # Now check string values:
    # Numbers, times and dates may be accidentally entered as strings
    # so we detect them here.
    if isinstance(value, str):
        if is_scoring_code(value):
            return CellType.SCORING_CODE

        # Order matters: check int before float
        if is_int_string(value):
            return CellType.INT_STR
        if is_float_string(value):
            return CellType.FLOAT_STR

        # Order matters: check time before datetime:
        if is_time_string(value):
            return CellType.TIME_STR
        if is_datetime_string(value):
            return CellType.DATETIME_STR
        #
        return CellType.STRING
    logger.debug(f'Unknown type {type(value)} value = {value}') # yapf: disable
    return CellType.UNKNOWN


def df_classify_cell_types(df: pd.DataFrame, sheet_spec: SheetSpec) -> pd.DataFrame:
    """Classify an input DataFrame in terms of types of interest.
    Use on Race sheets to as precursor to
    Detecting bad or misplaced data.
    Conversion, e.g. time to pd.timedelta.
    :param df: raw dataframe without data normalisation
    :param sheet_spec: 
    :returns: DataFrame with each cell indicating a CellType

    """
    columns_to_classify = [
        col for col, col_spec in sheet_spec.columns.items()
        if col_spec.validate and col in df.columns # and col_spec.is_column_required
    ]

    # Check for discrepancies.  [Probably not fatal!]
    missing_columns = [
        col for col in columns_to_classify
        if col not in df.columns
    ]
    if missing_columns:
        logger.warning(f"{sheet_spec.name}: Expected columns not found in DataFrame: {missing_columns}") # yapf: disable


    df_types = pd.DataFrame(df[columns_to_classify].map(classify_cell))

    # df_types = pd.DataFrame(df[list(columns_to_classify)].map(classify_cell))
    # logger.debug('df_types \t= \n%s', df_types.to_string(max_rows=14, float_format=lambda x: f"{x:.3f}")) # yapf: disable
    return df_types
