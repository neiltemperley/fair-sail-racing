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


def normalise_handicap_confidence(
    series: pd.Series,
    workbook: str = "<unknown workbook>",
    sheet_name: str = "<unknown sheet>",
) -> pd.Series:
    patterns = [
        (re.compile(r"^high", re.I), "High"),
        (re.compile(r"^(medium|med)", re.I), "Medium"),
        (re.compile(r"^low", re.I), "Low"),
        (re.compile(r"^zero", re.I), "Zero"),
    ]

    def _map(value):
        if pd.isna(value):
            return pd.NA
        text = str(value).strip()
        for regex, canonical in patterns:
            if regex.match(text):
                return canonical
        #raise ValueError(f"Invalid level value: {value!r}")
        raise ValueError(f"Invalid level value {value!r} "
                         f"in workbook '{workbook}', sheet '{sheet_name}'")

    return series.map(_map)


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
    name: str
    pattern: Pattern  # regexp matches
    dtype: Union[str, type]  # Prefer: str, Int, Float64 etc
    help: Optional[str] = None
    example: Optional[Any] = None
    is_required: bool = True
    normalise_fn: Callable[[pd.Series, str, str], pd.Series] | None = None


@dataclass
class ExcelSheet:
    """Generic class for any type of sheet."""
    df: pd.DataFrame  # dataframe for this worksheet
    workbook_name: str  # for error messages
    sheet_name: str  # for error messages
    COLUMNS: list[ColumnSpec] = field(init=False)  # = None  # pyright: ignore

    def __post_init__(self):
        self._normalize_headers()
        self._match_and_rename_columns()
        self._coerce_types()
        self._normalise_data()

    def _normalise_data(self):
        for spec in self.COLUMNS:
            if spec.name in self.df.columns:
                s = self.df[spec.name]
                # spec.validate(s)
                if spec.normalise_fn is not None:
                    s = spec.normalise_fn(pd.Series(s), self.workbook_name,
                                          self.sheet_name)
                    # spec.validate(s)   # optional stricter check
                    self.df[spec.name] = s
        return

    def _normalize_headers(self):
        self.df.columns = (self.df.columns.astype(str).str.strip())

    def _match_and_rename_columns(self):
        rename_map = {}
        used_columns = set()

        for specification in self.COLUMNS:
            matches = [
                col for col in self.df.columns
                if specification.pattern.fullmatch(col)
            ]

            if not matches and specification.is_required:
                raise SheetError(
                    f"Missing column matching /{specification.pattern.pattern}/ "
                    f"for '{specification.name}'",
                    workbook=self.workbook_name,
                    sheet=self.sheet_name,
                )

            if len(matches) > 1:
                raise SheetError(
                    f"Ambiguous columns {matches} match "
                    f"/{specification.pattern.pattern}/ for '{specification.name}'",
                    workbook=self.workbook_name,
                    sheet=self.sheet_name,
                )

            if matches:
                src = matches[0]
                if src in used_columns:
                    raise SheetError(
                        f"Column '{src}' matched multiple specifications",
                        workbook=self.workbook_name,
                        sheet=self.sheet_name,
                    )
                rename_map[src] = specification.name
                used_columns.add(src)

        self.df = self.df.rename(columns=rename_map)
        # Columns that exist but didn't match any spec
        unmatched_columns = [
            col for col in self.df.columns if col not in used_columns
        ]
        if unmatched_columns:
            logger.warning(
                f'\n ⚠️ Extra columns found in sheet "{self.sheet_name}" of workbook "{self.workbook_name}" that are ignored = \n {unmatched_columns}'
            )
        return

    def _coerce_types(self):
        for spec in self.COLUMNS:
            try:
                if spec.name not in self.df.columns:
                    continue  # Skip columns that aren't present
                if spec.dtype is bool:
                    self.df[spec.name] = self.df[spec.name].astype("boolean")
                else:
                    self.df[spec.name] = self.df[spec.name].astype(spec.dtype)
            except Exception as e:
                raise SheetError(
                    f"Failed to coerce column '{spec.name}' "
                    f"of type '{self.df.dtypes[spec.name]}' "
                    f"to {spec.dtype}: {e}",
                    workbook=self.workbook_name,
                    sheet=self.sheet_name,
                )
        return

    @classmethod
    def column_order(cls):
        return cls.COLUMNS

    @classmethod
    def help_table(cls) -> pd.DataFrame:
        """May be useful...
        Writing help to spreadsheet is better... see elsewhere."""
        df = pd.DataFrame({
            "Column": [c.name for c in cls.COLUMNS],
            "Accepted Names": [c.pattern.pattern for c in cls.COLUMNS],
            "Type": [str(c.dtype) for c in cls.COLUMNS],
            "Description": [c.help or "" for c in cls.COLUMNS],
        })
        with pd.option_context("display.max_rows", None, "display.max_columns",
                               None, "display.width", 0,
                               "display.max_colwidth", None,
                               "display.precision", 3,
                               "display.expand_frame_repr", False):
            logger.debug(f'df \t= \n{df}')
        return df


@dataclass
class EventSheet(ExcelSheet):
    COLUMNS = [
        ColumnSpec(
            name="Event Title",
            pattern=re.compile(r"^(Event|Title)", re.I),
            dtype=str,
            help="Title of the event OR leave blank. Will appear on printouts.",
            example="Tasar State Championships 2027",
        ),
        ColumnSpec(
            name="Location",
            pattern=re.compile(r"^(Location|Host|Club)", re.I),
            dtype=str,
            help=
            "Location where event was held OR leave blank.  Will appear on printouts.",
            example="Stormy Waters Sailing Club",
        ),
        ColumnSpec(name="Sub Title",
                   pattern=re.compile(r"^(Extra|Sub\s*Title)", re.I),
                   dtype=str,
                   help="Optional sub title to appear on printouts.",
                   example="Final Results",
                   is_required=False),
    ]


@dataclass
class DiscardsSheet(ExcelSheet):
    COLUMNS = [
        ColumnSpec(
            name="Up to and including Race",
            pattern=re.compile(r"^(Up to and including).*", re.I),
            dtype="Int64",
            help=
            "From previous Race Number up to and including this Race Number.",
            example="6",
        ),
        ColumnSpec(
            name="Discards",
            pattern=re.compile(r"^(Discards|Drop).*", re.I),
            dtype="Int64",
            help="No. of races to discard or drop.",
            example="2",
        ),
        ColumnSpec(
            name="Handicap Discards",
            pattern=re.compile(r"^(Handicap\s+Discards|Drop).*", re.I),
            dtype="Int64",
            help=
            "No. of handicap races to discard or drop.  Factor in extra \"Handicap Establishment Races\" here, usually 1-3 extra discards.",
            example="3",
        ),
        ColumnSpec(
            name="Comment",
            pattern=re.compile(r"^(Comment|Note).*", re.I),
            dtype=str,
            help="Optional comment can be added here.",
            example="We want use \"Handicap Establishment Races\" (HERs).",
            is_required=False,
        ),
    ]


@dataclass
class CompetitorsSheet(ExcelSheet):
    COLUMNS = [
        ColumnSpec(
            name="Sail No",
            pattern=re.compile(r"^(Sail\s*No|Sail\s*Number)", re.I),
            dtype=str,
            help="Sail number.  Must be unique to this boat.",
            example="2872",
        ),
        ColumnSpec(
            name="Boat Name",
            pattern=re.compile(r"^(Boat|Name).*", re.I),
            dtype=str,
            help="Name of the boat.",
            example="Titanic",
        ),
        ColumnSpec(
            name="Skipper",
            pattern=re.compile(r"^(Helm|Skipper)", re.I),
            dtype=str,
            help="Skipper or helm's full name.",
            example="Horatio Nelson",
        ),
        ColumnSpec(
            name="Crew",
            pattern=re.compile(r"^(Crew)", re.I),
            dtype=str,
            help="Crew's full name.",
            example="Thomas Hardy",
        ),
        ColumnSpec(
            name="Club",
            pattern=re.compile(r"^(Club)", re.I),
            dtype=str,
            help="Boat's club's full name with Sailing Club abbreviated to SC.",
            example="Stormy Bay SC",
        ),
        ColumnSpec(
            name="Pre-Series Handicap",
            pattern=re.compile(r"^(Pre-Series\s+Handicap)", re.I),
            dtype="Float64",
        ),
        ColumnSpec(
            name="Pre-Series Handicap Confidence",
            pattern=re.compile(r"^(Handicap\s+Confidence)", re.I),
            dtype=str,
            help=
            "Confidence level in \"Pre-Series Handicap\". Permitted values are High OR Medium OR Low OR Zero.",
            example="High",
            normalise_fn=normalise_handicap_confidence,
        ),
        ColumnSpec(
            name="Include",
            pattern=re.compile(r"^(Include).*", re.I),
            dtype=str,
            help=
            "Whether to include this competitor in the series.  Yes OR No.",
            example="Yes",
        ),
        ColumnSpec(
            name="Member",
            pattern=re.compile(r"^(Member).*", re.I),
            dtype=str,
            help="Whether this is a member of organising body.  Yes OR No.",
            example="Yes",
            is_required=False,
        ),
        ColumnSpec(
            name="Comment",
            pattern=re.compile(r"^(Comment|Note).*", re.I),
            dtype=str,
            is_required=False,
            help="Optional comment can be added here.",
            example="Only members will be included in this scoring!",
        ),
    ]


@dataclass
class RaceSheet(ExcelSheet):
    COLUMNS = [
        ColumnSpec(
            name="Sail No",
            pattern=re.compile(r"^(Sail\s*No|Sail\s*Number)", re.I),
            dtype=str,
            help="Sail number.  Must be unique to this boat.",
            example="Aus 2872",
        ),
        ColumnSpec(
            name="Start Date",
            pattern=re.compile(r"^(Start\s+Date).*", re.I),
            dtype=object,
            help="Date in any accepted Excel Date format, e.g. dd/mm/yyyy.",
            example="2027-02-30",
        ),
        ColumnSpec(
            name="Start Time",
            pattern=re.compile(r"^(Start\s+Time).*", re.I),
            dtype=object,
            help=
            "Time in any accepted Excel Time format, e.g. hh:mm:ss (or fraction of a day).",
            example="13:10:00",
        ),
        ColumnSpec(
            name="Finish Time",
            pattern=re.compile(r"^(Finish).*", re.I),
            dtype=object,
            help=
            ("Finish time in any accepted Excel Time format OR a code DNF, DNC, DSQ etc.\n"
             "Have this column OR an \"Elapsed Time\" column not both."),
            example="DNC",
        ),
        ColumnSpec(
            name="Elapsed Time",
            pattern=re.compile(r"^(Elapsed).*", re.I),
            dtype=object,  # "Float64",
            help=
            ("Elapsed time in any accepted Excel Time format OR a code DNF, DNC, DSQ etc.\n"
             "Have this column OR a \"Finish Time\" column not both."),
            example="DSQ",
        ),
    ]
