import logging
import re
import sys
import textwrap
import warnings
from datetime import date, datetime, timedelta
from enum import StrEnum

import pandas as pd
from tabulate import tabulate

from fair_sail_racing.schema import Col

# ##############################################################
logger = logging.getLogger(__name__)
handler = logging.StreamHandler(sys.stdout)
formatter_str: str = '%(levelname)-8s:%(filename)-15s:%(lineno)4d: %(funcName)-12s: %(message)s'
formatter = logging.Formatter(formatter_str)
handler.setFormatter(formatter)
logger.addHandler(handler)
logger.setLevel(logging.ERROR)  # DEBUG, INFO, WARNING, ERROR
logger.setLevel(logging.DEBUG)  # DEBUG, INFO, WARNING, ERROR
# ##############################################################

race_cols_order = [
    Col.RACE_NO, Col.SHEET, Col.RACE_NAME, Col.ID, Col.SAIL_NO, Col.BOAT_NAME,
    Col.CLASS, Col.YARDSTICK, Col.REGISTERED, Col.PARTICIPANT,
    Col.DIVISION_TYPE, Col.DIVISION, Col.FLEET,
    Col.START_DATE, Col.TIME_START_HMS, Col.TIME_FINISH_HMS, Col.TIME_ELAPSED_HMS,
    Col.TIME_ELAPSED_RAW, Col.TIME_YARDSTICK_SCRATCH,
    Col.TIME_YARDSTICK_HANDICAP_POST_REDRESS,
    Col.TIME_PLACING_SCRATCH, Col.TIME_PLACING_HANDICAP,
    Col.TIME_LAG_RACE_YARDSTICK, Col.TIME_LAG_RACE_HANDICAP,

    Col.SCORING_CODE, Col.SCORING_PENALTY_OR_REDRESS, # Col.VALID_PLACING_TIME,
    Col.PLACE_RACE_SCRATCH, Col.POINTS_RACE_SCRATCH, Col.POINTS_RACE_SCRATCH_ADJUSTED, Col.RANK_RACE_SCRATCH,
    Col.NOMINAL_HER, Col.PLACE_RACE_HANDICAP,
    Col.POINTS_RACE_HANDICAP, Col.POINTS_RACE_HANDICAP_ADJUSTED, Col.RANK_RACE_HANDICAP,
    Col.HANDICAP_PRE_SERIES, Col.HANDICAP_PRE_RACE,
    Col.PERFORMANCE_RACE_SCRATCH,
    Col.NOMINAL_BLEND_FACTOR, Col.AVERAGING,
    Col.BLEND_FACTOR,
    Col.HANDICAP_POST_RACE, Col.HANDICAP_POST_SERIES,
    Col.TIME_HANDICAP_HARMONIC_MEAN,
    "#" + Col.TIME_HANDICAP_HARMONIC_MEAN,
    Col.PERFORMANCE_RACE_HANDICAP,
    Col.PERFORMANCE_INCREASE,
    Col.PERFORMANCE_FIT_INITIAL_CAPABILITY_LOG,
    Col.PERFORMANCE_FIT_IMPROVEMENT_PER_RACE_LOG,
    Col.PERFORMANCE_FIT_IMPROVEMENT_PER_RACE_LOG_STD_DEV,
    Col.RACE_CHAOS,
    Col.RISK_APPETITE,
    Col.RACE_RANDOMNESS,
    Col.PERFORMANCE_FLEET_RACE,
    Col.FIRST_VALID_PRE_RACE_HANDICAP,
    "Mean Perf. Devn", Col.DISCARD_SCRATCH, Col.DISCARD_HANDICAP, Col.DISCARD_TEAM_SCRATCH, Col.DISCARD_TEAM_HANDICAP,
    #
    Col.PERFORMANCE_RACE_SCRATCH_MEAN,  Col.PERFORMANCE_RACE_SCRATCH_STD_DEV,  Col.PERFORMANCE_RACE_SCRATCH_MEAN_ABS_DEVN,
    Col.PERFORMANCE_RACE_HANDICAP_MEAN, Col.PERFORMANCE_RACE_HANDICAP_STD_DEV,
    #
    Col.HANDICAP_PRE_RACE_MEAN,  Col.HANDICAP_PRE_RACE_STD_DEV,
    Col.HANDICAP_POST_RACE_MEAN,  Col.HANDICAP_POST_RACE_STD_DEV,
]                               # yapf: disable


def order_columns(df: pd.DataFrame, ordered_column_names: list[str]):
    """Reorder columns of a DataFrame.
    Columns that don't match are moved to the end.
    :param df: 
    :param ordered_column_names: 
    :returns: 

    """
    ordered = [c for c in ordered_column_names if c in df.columns]
    rest = [c for c in df.columns if c not in ordered]
    df = pd.DataFrame(df[ordered + rest])
    return df


class FleetType(StrEnum):
    HANDICAP = "Handicap"
    SCRATCH = "Scratch"


# emoji_symbols_extended.py
symbol = {
    # ✅ Status / Results
    "ok": "✅",
    "check": "✔️",
    "fail": "❌",
    "cancel": "✖️",
    "warn": "⚠️",
    "important": "❗",
    "blocked": "🚫",

    # 🧠 Info / Explanation
    "idea": "💡",
    "brain": "🧠",
    "magic": "🪄",
    "inspect": "🔍",
    "component": "🧩",
    "building": "🧱",
    "settings": "⚙️",

    # 📘 Files / Data
    "folder": "📁",
    "document": "📄",
    "save": "💾",
    "chart": "📊",
    "index": "🗂️",

    # 🧭 Flow / Actions
    "retry": "🔁",
    "refresh": "🔄",
    "fast_forward": "⏩",
    "rewind": "⏪",
    "stop": "⏹️",

    # ⛵ Sailing / Timing
    "sail": "⛵",
    "finish": "🏁",
    "clock": "🕒",
    "wind": "🌬️",
    "waves": "🌊",

    # 🔧 Logging / severity
    "info": "ℹ️",
    "debug": "🐞",
    "error": "❌",
    "success": "✅",
    "warning": "⚠️",

    # 📌 Misc / markers
    "note": "📝",
    "star": "⭐",
    "flag": "🚩",
}


class WorkBookError(Exception):
    """Neatly print workbook related errors.
    raise WorkBookError(...)
    """

    def __init__(self, message: str, *, workbook_name: str):
        self.message = message
        self.workbook_name = workbook_name
        super().__init__(message)

    def __str__(self):
        return f'\n❌ {self.message}\n  See workbook \'{self.workbook_name}\'.'


class WorkBookWarning(UserWarning):
    """Usage:
    warnings.warn(
     WorkBookWarning(
      f'Assuming "{sheet_spec.name}" is meant by "{actual}"!',
      workbook=workbook), stacklevel=2, )    """

    def __init__(self, message: str, *, workbook_name: str):
        self.message = message
        self.workbook_name = workbook_name
        super().__init__(message)

    def __str__(self):
        return f'\n⚠️ {self.message}\n  See workbook \'{self.workbook_name}\'.'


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

    def __init__(self,
                 message: str,
                 *,
                 workbook_name: str | None = None,
                 sheet_name: str | None = None):
        self.message = message
        self.workbook_name = workbook_name
        self.sheet_name = sheet_name
        super().__init__(message)

    def __str__(self):
        return f'\n❌ {self.message}\n  See sheet \'{self.sheet_name}\' in workbook \'{self.workbook_name}\'.'


class SheetWarning(UserWarning):
    """Usage:
        warnings.warn(SheetWarning(f'Missing Sail Numbers found!',
                                   workbook_name=workbook_name,
                                   sheet_name=sheet_name),
                      stacklevel=2)
    In cli.py
    import warnings
    warnings.simplefilter("default", SheetWarning)
    """

    def __init__(self,
                 message: str,
                 *,
                 workbook_name: str | None = None,
                 sheet_name: str | None = None):
        self.message = message
        self.workbook_name = workbook_name
        self.sheet_name = sheet_name
        super().__init__(message)

    def __str__(self):
        sn = ""
        wb = ""
        if self.sheet_name:
            sn = f"sheet '{self.sheet_name}' in "
        if self.workbook_name:
            wb = f"\n  See {sn}workbook '{self.workbook_name}'."
        return f'\n⚠️ {self.message}{wb}'


def simple_showwarning(message,
                       category,
                       filename,
                       lineno,
                       file=None,
                       line=None):
    """warnings.showwarning = simple_showwarning"""
    # Only print the formatted message
    print(message, file=file or sys.stderr)


def format_time(col) -> str:
    """Revert to readable formats for display because data may get converted to time formats.
    It converts NA to blank.
    Usage: df = df.map(format_time)
    :param col: 
    :returns: human readable strings
    """

    if pd.isna(col):
        return ""

    # datetime-like
    if isinstance(col, (pd.Timestamp, datetime, date)):
        return pd.to_datetime(col).strftime("%Y-%m-%d")

    # timedelta-like
    if isinstance(col, (pd.Timedelta, timedelta)):
        total_seconds = int(pd.to_timedelta(col).total_seconds())
        hours = total_seconds // 3600
        minutes = (total_seconds % 3600) // 60
        seconds = total_seconds % 60
        return f"{hours:02}:{minutes:02}:{seconds:02}"
    return str(col)


def sail_no_to_ID(sail_no):
    """Convert Sail No to an ID."""
    return sail_no.strip().upper()


def create_unique_id_NEW(df: pd.DataFrame,
                         map_alias_to_id: dict,
                         workbook_name: str,
                         sheet_name: str = ""):
    """Create unique IDs from Sail Numbers and ensure they are unique.
    Apply this to competitors sheet and to each race sheet."""
    df = df.copy()  # necessary!

    # This captures unknown numbers:
    df[Col.ID] = df[Col.SAIL_NO].apply(sail_no_to_ID)
    # Overwrite with known aliases:
    # s_ids = df_validated[Col.ID].map(self.competitor_data.map_alias_to_id) # type: ignore
    # df[Col.ID] = s_ids
    df[Col.ID] = (
        df[Col.SAIL_NO].map(map_alias_to_id)  # type: ignore
        # Only replace where map succeeded:
        .fillna(df[Col.ID]))
    # logger.debug('df \t= \n%s', df.to_string(max_rows=14, float_format=lambda x: f"{x:.3f}")) # yapf: disable

    # Find missing Sail Numbers
    mask_missing = df[Col.SAIL_NO].isna() | (df[Col.ID] == "")
    if mask_missing.any():
        warnings.warn(SheetWarning(
            f'Missing Sail Numbers!'
            f'{df.loc[mask_missing, :]}',
            workbook_name=workbook_name,
            sheet_name=sheet_name),
                      stacklevel=2)
    else:
        logger.info(f'✅ No missing Sail Numbers in "{sheet_name}".')

    # Find duplicates:
    mask_duplicates = df[Col.ID].duplicated(keep=False)
    if mask_duplicates.any():
        # Generic list that can apply to different sheets:
        columns = [
            Col.SAIL_NO, Col.BOAT_NAME, Col.TIME_FINISH_HMS,
            Col.TIME_ELAPSED_HMS, Col.SCORING_CODE
        ]
        error_columns = [c for c in columns if c in df.columns]
        df_errors = pd.DataFrame(
            df.loc[mask_duplicates, error_columns]).assign(
                **{Col.ISSUE: "Duplicate sail number!"})

        logger.debug("Probable incorrect entries:\n")
        table_str, _ = issue_table(df_errors)
        raise SheetError('Duplicate IDs based on Sail Numbers found!\n'
                         "  Please fix and try again.\n" + table_str,
                         workbook_name=workbook_name,
                         sheet_name=sheet_name)
    else:
        logger.info(f'✅ All Sail Numbers are unique in "{sheet_name}"!')

    # Move ID to the front:
    col = df.pop(Col.ID)
    df.insert(0, Col.ID, col)
    # logger.debug('df \t= \n%s', df.to_string(max_rows=14, float_format=lambda x: f"{x:.3f}")) # yapf: disable
    return df

def create_unique_id(df: pd.DataFrame,
                     workbook_name: str,
                     sheet_name: str = ""):
    """Create unique IDs from Sail Numbers and ensure they are unique.
    Apply this to competitors sheet and to each race sheet."""
    df = df.copy()  # necessary!
    df[Col.ID] = df[Col.SAIL_NO].apply(sail_no_to_ID)
    # Find missing Sail Numbers
    mask_missing = df[Col.SAIL_NO].isna() | (df[Col.ID] == "")
    if mask_missing.any():
        warnings.warn(SheetWarning(
            f'Missing Sail Numbers!'
            f'{df.loc[mask_missing, :]}',
            workbook_name=workbook_name,
            sheet_name=sheet_name),
                      stacklevel=2)
    else:
        logger.info(f'✅ No missing Sail Numbers in "{sheet_name}".')

    # Find duplicates:
    mask_duplicates = df[Col.ID].duplicated(keep=False)
    if mask_duplicates.any():
        # Generic list that can apply to different sheets:
        columns = [
            Col.SAIL_NO, Col.BOAT_NAME, Col.TIME_FINISH_HMS,
            Col.TIME_ELAPSED_HMS, Col.SCORING_CODE
        ]
        error_columns = [c for c in columns if c in df.columns]
        df_errors = pd.DataFrame(
            df.loc[mask_duplicates, error_columns]).assign(
                **{Col.ISSUE: "Duplicate sail number!"})

        logger.debug("Probable incorrect entries:\n")
        table_str, _ = issue_table(df_errors)
        raise SheetError('Duplicate IDs based on Sail Numbers found!\n'
                         "  Please fix and try again.\n" + table_str,
                         workbook_name=workbook_name,
                         sheet_name=sheet_name)
    else:
        logger.info(f'✅ All Sail Numbers are unique in "{sheet_name}"!')

    # Move ID to the front:
    col = df.pop(Col.ID)
    df.insert(0, Col.ID, col)
    # logger.debug('df \t= \n%s', df.to_string(max_rows=14, float_format=lambda x: f"{x:.3f}")) # yapf: disable
    return df

def format_list_wrap(value: object, width: int = 15) -> str:
    """Format list in a DataFrame cell for display.
    Used when displaying data issues and errors.
    List could be made of any objects.
    Usage: df[cols] = df[cols].map(format_wrap_list)
           df[cols] = df[cols].map(lambda x: format_wrap_list(x, width=40))
    :param value: 
    :returns: 
    """
    line = ", ".join(map(str, value)) if isinstance(value, list) else str(value) if value else ""
    return textwrap.fill(line, width=width) if line else ""


def issue_table(df_errors: pd.DataFrame) -> tuple[str, int]:
    """Create a nice ascii table to show errors from a DataFrame.
    We the data in the df is raw data which we must convert to
    a string for display.
    :param df_errors: All errors in neat dataframe
    :returns: ascii table as string
    """
    ISSUE_WIDTH = 60
    df_display = df_errors.copy()
    # df_display = df_display.astype(object).fillna("")
    # Tidy ALL times prior to display:
    #df_display = df_display.map(format_time)
    # Get rid of NaNs NaTs for printing
    df_display = df_display.astype("string").fillna("")
    df_display[Col.ISSUE] = df_display[Col.ISSUE].map(
        lambda text: (
            "\n".join(
                textwrap.fill(line, width=ISSUE_WIDTH) if line else ""
                for line in text.splitlines()
            )
            if pd.notna(text) else text))
    df_display.columns = [
        textwrap.fill(str(col), width=10) for col in df_display.columns
    ]
    table_str = tabulate(
        df_display,
        headers="keys",  # use column names
        tablefmt="mixed_grid", # "grid",  # grid style with lines
        showindex=False)  # include row index
    table_str = "\n".join("  " + line for line in table_str.splitlines())
    return table_str, len(df_errors)
