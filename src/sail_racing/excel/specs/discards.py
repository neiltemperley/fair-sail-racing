"""Schema Only"""
import re

from .base import ColumnSpec, SheetSpec

DISCARDS = SheetSpec(
    name="Discards",
    pattern=re.compile(r"^(discard).*", re.I),
    help="Contains the discards or drop pattern.",
    columns=[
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
            name="Extra Handicap Establishment Discards",
            pattern=re.compile(r"(^Extra\s+Handicap|Establishment).*", re.I),
            dtype="Int64",
            help=
            "No. of additional handicap races to discard or drop when establishing a valid handicap.  Usually 1-3 extra discards. One is a minimum.",
            example="2",
        ),
        ColumnSpec(
            name="Comment",
            pattern=re.compile(r"^(Comment|Note|Help).*", re.I),
            dtype=str,
            help="Optional comment can be added here.",
            example=
            "Unless confidence in Pre-Series Handicaps is High, we must have \"Handicap Establishment Races\" (HERs).",
            is_required=False,
        ),
    ])
