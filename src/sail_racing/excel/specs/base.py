"""Schema
Doesn't know about render, e.g. openpyxl"""
import logging
import sys
from dataclasses import dataclass
from typing import Any, Callable, Optional, Pattern, Union

import pandas as pd

# ##############################################################
logger = logging.getLogger(__name__)
handler = logging.StreamHandler(sys.stdout)
formatter_str: str = '%(levelname)-8s:%(filename)-15s:%(lineno)4d: %(funcName)-12s: %(message)s'
formatter = logging.Formatter(formatter_str)
handler.setFormatter(formatter)
logger.addHandler(handler)
logger.setLevel(logging.DEBUG)  # DEBUG, INFO, WARNING, ERROR
# ##############################################################


@dataclass(frozen=True)
class ColumnSpec:
    """Usage:
    ColumnSpec(
        name="Helm",
        pattern=re.compile(r"^(Helm|Skipper|Driver)$", re.I),
        dtype=str,
        help="Full name of the person helming the boat.",
        example="June Smith",
    )
    """
    name: str  # canonical name
    pattern: Pattern  # regexp matches
    dtype: Union[str, type]  # Prefer: str, Int64, Float64 etc
    help: Optional[str] = None
    example: Optional[Any] = None
    is_required: bool = True
    # Convert to canonical dataframe values, e.g. datetime to timedelta
    normalise_data_fn: Callable[[object], object | None] | None = None
    validate_data_fn: Callable[[object], object
                               | None] | None = None  # check missing data


@dataclass(frozen=True)
class SheetSpec:
    """Usage:
    """
    name: str  # canonical name
    columns: list[ColumnSpec]
    pattern: Pattern  # regexp matches
    normalise_fn: Callable[[str, str, str], str] | None = None
    help: Optional[str] = None


@dataclass(frozen=True)
class WorkbookSpec:
    sheets: list[SheetSpec]
    template_name: str = "RaceSeries-Template.xlxs"


# @dataclass
# class ExcelSheet:
#     """Generic class for any type of sheet."""
#     df: pd.DataFrame  # dataframe for this worksheet
#     workbook_name: str  # for error messages
#     sheet_name: str  # for error messages
#     COLUMNS: list[ColumnSpec] = field(init=False)  # = None  # pyright: ignore

#     def __post_init__(self):
#         self._normalize_headers()
#         self._match_and_rename_columns()
#         self._coerce_types()
#         self._normalise_data()

#     def _normalise_data(self):
#         for spec in self.COLUMNS:
#             if spec.name in self.df.columns:
#                 s = self.df[spec.name]
#                 # spec.validate(s)
#                 if spec.validate_fn is not None:
#                     s = spec.validate_fn(pd.Series(s), self.workbook_name,
#                                           self.sheet_name)
#                     # spec.validate(s)   # optional stricter check
#                     self.df[spec.name] = s
#         return

#     def _normalize_headers(self):
#         self.df.columns = (self.df.columns.astype(str).str.strip())

#     def _match_and_rename_columns(self):
#         rename_map = {}
#         used_columns = set()

#         for specification in self.COLUMNS:
#             matches = [
#                 col for col in self.df.columns
#                 if specification.pattern.fullmatch(col)
#             ]

#             if not matches and specification.is_required:
#                 raise SheetError(
#                     f"Missing column matching /{specification.pattern.pattern}/ "
#                     f"for '{specification.name}'",
#                     workbook=self.workbook_name,
#                     sheet=self.sheet_name,
#                 )

#             if len(matches) > 1:
#                 raise SheetError(
#                     f"Ambiguous columns {matches} match "
#                     f"/{specification.pattern.pattern}/ for '{specification.name}'",
#                     workbook=self.workbook_name,
#                     sheet=self.sheet_name,
#                 )

#             if matches:
#                 src = matches[0]
#                 if src in used_columns:
#                     raise SheetError(
#                         f"Column '{src}' matched multiple specifications",
#                         workbook=self.workbook_name,
#                         sheet=self.sheet_name,
#                     )
#                 rename_map[src] = specification.name
#                 used_columns.add(src)

#         self.df = self.df.rename(columns=rename_map)
#         # Columns that exist but didn't match any spec
#         unmatched_columns = [
#             col for col in self.df.columns if col not in used_columns
#         ]
#         if unmatched_columns:
#             logger.warning(
#                 f'\n ⚠️ Extra columns found in sheet "{self.sheet_name}" of workbook "{self.workbook_name}" that are ignored = \n {unmatched_columns}'
#             )
#         return

#     def _coerce_types(self):
#         for spec in self.COLUMNS:
#             try:
#                 if spec.name not in self.df.columns:
#                     continue  # Skip columns that aren't present
#                 if spec.dtype is bool:
#                     self.df[spec.name] = self.df[spec.name].astype("boolean")
#                 else:
#                     self.df[spec.name] = self.df[spec.name].astype(spec.dtype)
#             except Exception as e:
#                 raise SheetError(
#                     f"Failed to coerce column '{spec.name}' "
#                     f"of type '{self.df.dtypes[spec.name]}' "
#                     f"to {spec.dtype}: {e}",
#                     workbook=self.workbook_name,
#                     sheet=self.sheet_name,
#                 )
#         return

#     @classmethod
#     def column_order(cls):
#         return cls.COLUMNS

#     @classmethod
#     def help_table(cls) -> pd.DataFrame:
#         """May be useful...
#         Writing help to spreadsheet is better... see elsewhere."""
#         df = pd.DataFrame({
#             "Column": [c.name for c in cls.COLUMNS],
#             "Accepted Names": [c.pattern.pattern for c in cls.COLUMNS],
#             "Type": [str(c.dtype) for c in cls.COLUMNS],
#             "Description": [c.help or "" for c in cls.COLUMNS],
#         })
#         with pd.option_context("display.max_rows", None, "display.max_columns",
#                                None, "display.width", 0,
#                                "display.max_colwidth", None,
#                                "display.precision", 3,
#                                "display.expand_frame_repr", False):
#             logger.debug(f'df \t= \n{df}')
#         return df
