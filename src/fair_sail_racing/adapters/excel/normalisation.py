# Copyright (c) 2025-2026 Neil Temperley
# SPDX-License-Identifier: MIT
# See the LICENSE file in the project root for full license text.
# https://github.com/neiltemperley/fair-sail-racing
"""Normalisation to make names canonical."""
from __future__ import annotations

import datetime as dt
import logging
import re
import warnings
from dataclasses import dataclass
from typing import Any, Sequence

import numpy as np
import pandas as pd
from fair_sail_racing.logging_setup import fixme
from fair_sail_racing.schema import Col, Confidence, HandicapBlendingBalance
from fair_sail_racing.schema.group_spec import GroupType
from fair_sail_racing.utils import SheetWarning

from .specs.base import GroupInputColumnSpec, InputColumnSpec

# ##############################################################
logger = logging.getLogger(__name__)
# ##############################################################

TIME_RE = re.compile(r"^\d+:[0-5]\d:[0-5]\d$")

# Permitted in Yes/No columns, ignoring case and surrounding spaces.
# Excel TRUE and FALSE are read as bools.
YES_NO_VALUES = {
    "YES": True,
    "Y": True,
    "TRUE": True,
    "NO": False,
    "N": False,
    "FALSE": False,
}


@dataclass
class Normalisation:
    """All methods to Normalise column names and column data."""

    @staticmethod
    def to_canonical_group_names(
        df: pd.DataFrame,
        group_col_specs: Sequence[GroupInputColumnSpec],
        workbook_name: str = "<unknown workbook>",
        sheet_name: str = "<unknown sheet>",
    ) -> pd.DataFrame:
        """
        Rename group columns of a DataFrame to canonical group name based on regex matches.
        This is for Division and Team columns.
        2026-09-29 07:46: Team columns are DEPRECATED!
        :param workbook_name: source
        :param sheet_name: source
        :returns: renamed DataFrame
       """
        df = df.copy()
        rename_map = {}  # {OldName: NewName}
        raw_col = ""

        for group_col_spec in group_col_specs:
            if group_col_spec.group_type is GroupType.DIVISION:
                prefix = Col.DIVISION_PREFIX
            else:
                prefix = Col.TEAM_PREFIX
            try:
                for raw_col in df.columns:
                    # In case column header is not a string!
                    if not isinstance(raw_col, str):
                        continue
                    raw_clean = raw_col.strip()
                    # Check if any pattern matches
                    if group_col_spec.pattern.fullmatch(raw_clean):
                        col = group_col_spec.rename_pattern.sub(
                            rf"{prefix}\1", raw_clean)
                        # col_spec.name = col
                        rename_map[raw_col] = col  # canonical name
                    else:  # Keep going
                        continue

            except Exception as exc:
                raise TypeError(
                    f"Failed to normalise column name \"{raw_col}\":\n"
                    f"  col_spec\t= {group_col_spec}\n"
                    f"  value   \t= {raw_col!r}\n"  # pyright: ignore
                    f"  type    \t= {type(raw_col).__name__}\n"  # pyright: ignore
                    f"  columns \t= {list(df.columns)!r}") from exc
        return df.rename(columns=rename_map)

    @staticmethod
    def to_canonical_column_names(
        df: pd.DataFrame,
        specs: dict[Col, InputColumnSpec],
        workbook_name: str = "<unknown workbook>",
        sheet_name: str = "<unknown sheet>",
    ) -> pd.DataFrame:
        """
        Rename columns of a DataFrame to canonical Col names based on regex matches.
        Alters df in place.
        This does not apply to Division columns because Division column names
        are not unique.
        :param workbook_name: source
        :param sheet_name: source
       """
        df = df.copy()
        rename_map = {}  # {OldName: NewName}

        for col, col_spec in specs.items():
            try:
                for raw_col in df.columns:
                    # In case column header is not a string!
                    if not isinstance(raw_col, str):
                        continue
                    raw_clean = raw_col.strip()
                    # Check if any pattern matches
                    if col_spec.pattern.fullmatch(raw_clean):
                        rename_map[
                            raw_col] = col  # canonical name class Col(StrEnum)
                        # Then check if we have exact name match:
                        if raw_col != col:
                            logger.debug(f'Column name issue! col = "{col}"')
                            warnings.warn(SheetWarning(
                                f"Assuming '{col_spec.name}' is meant by column name '{raw_col}'.",
                                workbook_name=workbook_name,
                                sheet_name=sheet_name),
                                          stacklevel=2)
                        break
            except Exception as exc:
                raise TypeError(
                    f"Failed to normalise column name:\n"
                    f"  col_spec\t= {col_spec}\n"
                    f"  value   \t= {raw_col!r}\n"  # pyright: ignore
                    f"  type    \t= {type(raw_col).__name__}\n"  # pyright: ignore
                    f"  columns \t= {list(df.columns)!r}") from exc
        return df.rename(columns=rename_map)

    @staticmethod
    def aliases(
        value: object,
        *,  # means keyword only parameters follow.
        column_name: str = "<unknown column>",
        workbook_name: str = "<unknown workbook>",
        sheet_name: str = "<unknown sheet>",
    ) -> tuple[str, ...]:
        """Convert comma-separated aliases into a tuple of strings.
        This doesn't alter the strings' contents just puts them in a tuple."""
        if pd.isna(value):  # type: ignore
            return ()
        return tuple(alias.strip() for alias in str(value).split(",")
                     if alias.strip())

    @staticmethod
    def handicap_blending(
        value: object,
        *,  # means keyword only parameters follow.
        column_name: str = "<unknown column>",
        workbook_name: str = "<unknown workbook>",
        sheet_name: str = "<unknown sheet>",
    ):
        """Normalises values of handicap confidence.
        df["Confidence"] = df["Confidence"].map(partial(handicap_confidence, workbook_name="x", sheet_name="y"))
        returns: None on empty cell, else canonical value if matched.
        """
        patterns: list[tuple] = [
            (re.compile(r"^(Recommend|Normal|Norm|Standard).*",
                        re.I), HandicapBlendingBalance.RECOMMENDED.value),
            (re.compile(r"^(Identical|Matching|Same)",
                        re.I), HandicapBlendingBalance.INDENTICAL.value),
        ]
        if pd.isna(value):  # type: ignore
            return pd.NA
        text = str(value).strip()
        for regex, canonical in patterns:
            if regex.match(text):
                return canonical
        return None

    @staticmethod
    def is_yes_no(value: object) -> bool:
        """Whether a value is permitted in a Yes/No column.
        Used by validation so it always agrees with yes_no_value().
        :param value: raw value read by pandas from Excel sheet.
        :returns: False for anything else including an empty cell.
        """
        return str(value).strip().upper() in YES_NO_VALUES

    @staticmethod
    def yes_no_value(
        value: object,
        *,  # means keyword only parameters follow.
        column_name: str = "<unknown column>",
        workbook_name: str = "<unknown workbook>",
        sheet_name: str = "<unknown sheet>",
    ) -> bool:
        """Normalises values of Yes or No column data to True or False by dataframe map()
        df["Member"] = df["Member"].map(partial(yes_no, workbook_name="x", sheet_name="y"))
        
        :param value: raw value read by pandas from Excel sheet.
        :param workbook_name: source
        :param sheet_name: source
        returns: True for Yes, else False for No or empty.
        """
        # logger.debug(f'value \t= \n{value} in {sheet_name}')
        # Is empty cell?
        if pd.isna(value):  # type: ignore
            return False
        if Normalisation.is_yes_no(value):
            return YES_NO_VALUES[str(value).strip().upper()]
        logger.error(f"Unrecognised value \"{value!r}\".\n"
            f'Use "Yes" OR "No" instead.\n'
            f"See sheet '{sheet_name}' in workbook '{workbook_name}'.") # yapf: disable
        # raise ValueError(
        #     f"Unrecognised value \"{value!r}\".\n"
        #     f'Use "Yes" OR "No" instead.\n'
        #     f"See sheet '{sheet_name}' in workbook '{workbook_name}'.")
        return False  # validation reports this and stops

    @staticmethod
    def is_handicap_check(value: object) -> bool:
        """Whether the scorer asks for a result to be checked as an outlier.
        :param value: raw value from the Col.HANDICAP_EXCLUDE column.
        """
        return str(value).strip().upper() == "CHECK"

    @staticmethod
    def handicap_exclude_value(value: object, **kwargs) -> bool:
        """Like yes_no_value() but also permits "Check".
        A result being checked isn't excluded.
        """
        if Normalisation.is_handicap_check(value):
            return False
        return Normalisation.yes_no_value(value, **kwargs)

    @staticmethod
    def excel_date_value(
        value: object,
        *,
        column_name: str = "<unknown column>",
        workbook_name: str = "<unknown workbook>",
        sheet_name: str = "<unknown sheet>",
    ):  # -> pd.Timestamp
        """Normalise an Excel date to pandas Timestamp.
            df["Member"] = df["Member"].map(partial(date_value, workbook_name="x", sheet_name="y"))

            :param value: raw value read by pandas from Excel sheet.
            :param workbook_name: source
            :param sheet_name: source
            :returns: datetime value
        Handles:
          - Excel serial numbers
          - Datetime/date objects
          - Strings in any locale format
          - Missing / invalid values
        """

        # Missing values
        if value is None or pd.isna(value) or value is pd.NaT:  # type: ignore
            return pd.NaT
        # Already a datetime-like object
        if isinstance(value, (pd.Timestamp, dt.datetime, dt.date)):
            return pd.to_datetime(value)
        # Excel serial date (float or int)
        if isinstance(value, (int, float)):
            return pd.to_datetime(value, unit="D", origin="1899-12-30")
        # Strings (last resort)
        if isinstance(value, str):
            value = value.strip()
            if not value:
                return pd.NaT
            # Let pandas infer, but be explicit about ambiguity
            return pd.to_datetime(
                value,
                errors="coerce",
                dayfirst=True,  # Excel in AU/UK contexts
            )
        # Anything else → NaT
        return pd.NaT

    @staticmethod
    def finish_or_elapsed_time_value(
        value: object,
        *,  # means keyword only parameters follow.
        column_name: str = "<unknown column>",
        workbook_name: str = "<unknown workbook>",
        sheet_name: str = "<unknown sheet>",
    ) -> pd.Timedelta | None:
        """Finish or Elapsed Time values may be a timedelta or a Finish Code string.
        :param value: raw value read by pandas from Excel sheet.
        :param workbook_name: source
        :param sheet_name: source
        :returns: datetime value
        """
        # Empty value:
        if pd.isna(value):  # type: ignore
            return None
        if isinstance(value, str) and TIME_RE.match(value):
            # logger.debug(f'String time value! \t= {value!r}')
            # logger.debug(
            #     f'Normalise.excel_time_value(value) \t= {Normalise.excel_time_value(value)}'
            # )
            return Normalisation.excel_time_value(value)
        if isinstance(value, str):
            fixme('Maybe in validation? 2026-03-25 11:01')
            return None
            logger.error(
                f'DEPRECATED: Finish Code in Time value \t= {value!r}')
            raise ValueError(
                f'DEPRECATED: Finish Code in Time value = {value!r}')
            #return str(value).strip().upper()  # normalise code
            #return None
        return Normalisation.excel_time_value(value)

    @staticmethod
    def excel_time_value(
        value: object,
        *,  # means keyword only parameters follow.
        column_name: str = "<unknown column>",
        workbook_name: str = "<unknown workbook>",
        sheet_name: str = "<unknown sheet>",
    ):
        #logger.debug(f'value \t= {value} of {type(value)}')
        new = Normalisation.excel_time_to_timedelta(value)
        #logger.debug(f'new value \t= {new} of {type(new)}')
        return new

    @staticmethod
    def excel_time_to_timedelta(value) -> pd.Timedelta | None:
        """
        Deal with all the different ways a time might arrive from Excel.
        
        :param value: something from Excel!
        :returns: a pd.Timedelta (this is not really a type??)
        """
        if pd.isna(value):
            return None  # Keeps NA.  Ideally should return pd.NaT or pd.Timedelta(pd.NaT)
        # Case 1 — direct pandas Timedelta
        if isinstance(value, pd.Timedelta):
            return value
        # Case 2 — Excel float (fraction of 1 day)
        if isinstance(value, (float, int)):
            return pd.Timedelta(days=float(value))  # type: ignore
        # Ensure string
        s = str(value).strip()
        # Remove weird uppercase / text like "AM", "PM"
        s = s.upper().replace("AM", "").replace("PM", "").strip()
        # If datetime -> extract time
        try:
            dt = pd.to_datetime(s, dayfirst=True)
            return pd.to_timedelta(dt.strftime("%H:%M:%S"))
        except Exception:
            logger.warning(
                f'Conversion problem. Value = {value} of {type(value)}.')
            pass
        # Final fallback — parse as timedelta
        return pd.to_timedelta(s, errors="coerce")

    @staticmethod
    def boat_no(
        value: object,
        *,
        column_name: str = "<unknown column>",
        workbook_name: str = "<unknown workbook>",
        sheet_name: str = "<unknown sheet>",
    ) -> str | Any:
        """Sail numbers must be converted to strings.  Excel may think they are integers or floats.
        But pandas excel might read them as floats so fix them all to be
        strings without decimals.
        :param value: raw value read by pandas from Excel sheet.
        :param workbook_name: source
        :param sheet_name: source
        :returns: Sail number as a string OR None (Not pd.NA)
         """
        # missing values
        if bool(pd.isna(value)) or (isinstance(value, float)
                                    and np.isnan(value)):
            return pd.NA
        # floats like 2890.0 -> "2890"
        if isinstance(value, float) and value.is_integer():
            return str(int(value))
        # int -> str
        if isinstance(value, int):
            return str(value)
        # everything else -> str
        return str(value).strip() or pd.NA  # or pd.NA replaces "" with pd.NA

    @staticmethod
    def scoring_code(
        value: object,
        *,
        column_name: str = "<unknown column>",
        workbook_name: str = "<unknown workbook>",
        sheet_name: str = "<unknown sheet>",
    ) -> str | Any:  # type(NA):
        """Ensure scoring codes are stings and make uppercase
        :param value: raw value read by pandas from Excel sheet.
        :param workbook_name: source
        :param sheet_name: source
        :returns: Sail number as a string
         """
        # Missing value
        if pd.isna(value):  # type: ignore
            return pd.NA
        # everything else -> str
        return str(
            value).strip().upper() or pd.NA  # or pd.NA replaces "" with pd.NA

    @staticmethod
    def handicap_confidence(
        value: object,
        *,  # means keyword only parameters follow.
        column_name: str = "<unknown column>",
        workbook_name: str = "<unknown workbook>",
        sheet_name: str = "<unknown sheet>",
    ) -> str | Any:
        """Normalises values of handicap confidence.
        df["Confidence"] = df["Confidence"].map(partial(handicap_confidence, workbook_name="x", sheet_name="y"))
        returns: None on empty cell, else canonical value if matched.
        """
        patterns = [
            (re.compile(r"^(Hi|High|H)", re.I), Confidence.HIGH),
            (re.compile(r"^(Med|Medium|M)", re.I), Confidence.MEDIUM),
            (re.compile(r"^(Low|L)", re.I), Confidence.LOW),
            (re.compile(r"^(Zero|None|0)", re.I), Confidence.ZERO),
        ]
        # logger.debug(f'value \t= \n{value} in {sheet_name}')
        # Is empty cell?
        if pd.isna(value):  # pyright: ignore
            return pd.NA
        text = str(value).strip()
        for regex, canonical in patterns:
            if regex.match(text):
                return canonical
        # raise ValueError(
        #     f"\n❌ Invalid value {value!r} in column \"{column_name}\"!\n"
        #     f"  See sheet '{sheet_name}' in workbook '{workbook_name}'.")
        return pd.NA
