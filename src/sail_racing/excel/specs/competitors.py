"""Schema Only"""
import re

from .base import ColumnSpec, SheetSpec
from ..validators.confidence import handicap_confidence
from ..normalise import Normalise

COMPETITORS = SheetSpec(
    name="Competitors",
    pattern=re.compile(r"^Competitor.*", re.I),
    help="List of all competitors. May include sailing members not competing.",
    columns=[
        ColumnSpec(
            name="Sail No",
            pattern=re.compile(r"^(Sail\s*No|Sail\s*Number|Number|ID)", re.I),
            dtype="string",
            help="Sail number.  Must be unique to this boat.",
            example="2872",
            normalise_data_fn=Normalise.sail_no,
        ),
        ColumnSpec(
            name="Boat Name",
            pattern=re.compile(r"^(Boat|Name).*", re.I),
            dtype=str,
            help="Name of the boat.",
            example="Victory",
        ),
        ColumnSpec(
            name="Skipper",
            pattern=re.compile(r"^(Helm|Skipper).*", re.I),
            dtype=str,
            help="Skipper or helm's full name.",
            example="Horatio Nelson",
        ),
        ColumnSpec(
            name="Crew",
            pattern=re.compile(r"^(Crew).*", re.I),
            dtype=str,
            help="Crew's full name.",
            example="Tom Hardy",
        ),
        ColumnSpec(
            name="Club",
            pattern=re.compile(r"^(Club).*", re.I),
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
            name="Handicap Confidence",
            pattern=re.compile(r"^(Handicap\s+Confidence)", re.I),
            dtype=
            "string",  # better understands Python None and pd.NA for empty cells.
            help=
            "Confidence level in \"Pre-Series Handicap\". Permitted values are High OR Medium OR Low OR Zero.",
            example="High",
            normalise_data_fn=handicap_confidence,
        ),
        ColumnSpec(
            name="Include",
            pattern=re.compile(r"^(Include).*", re.I),
            dtype="string",
            help=
            "Whether to include this competitor in the series.  Yes OR No.",
            example="Yes",
            normalise_data_fn=Normalise.yes_no_value,
        ),
        ColumnSpec(
            name="Member",
            pattern=re.compile(r"^(Member).*", re.I),
            dtype="string",
            help=
            "Whether this boat is a member of the organising body instead of a visitor.  Yes OR No.",
            example="Yes",
            is_required=False,
            normalise_data_fn=Normalise.yes_no_value,
        ),
        ColumnSpec(
            name="Comment",
            pattern=re.compile(r"^(Comment|Note).*", re.I),
            dtype="string",
            is_required=False,
            help="Optional comment can be added here.",
            example="Only members will be included in this scoring!",
        ),
    ])
