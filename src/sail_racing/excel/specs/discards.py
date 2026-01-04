"""Schema Only"""
import re

from .base import ColumnSpec, SheetSpec
from ..normalise import Normalise

DISCARDS = SheetSpec(
    name="Discards",
    pattern=re.compile(r"^(Discard).*", re.I),
    help="Contains the discards or drop pattern.",
    generate_samples_from_columns=True,
    columns=[
        ColumnSpec(
            name="Up to and including Race",
            pattern=re.compile(r"^(Up to and including).*", re.I),
            column_width=10,
            dtype="Int64",
            help=
            "From previous Race Number up to and including this Race Number.",
            examples=[6, 99],
        ),
        ColumnSpec(
            name="Discards",
            pattern=re.compile(r"^(Discards|Drop).*", re.I),
            column_width=None,
            dtype="Int64",
            help="No. of races to discard or drop.",
            examples=[1, 2],
        ),
        ColumnSpec(
            name="Extra Handicap Establishment Discards",
            pattern=re.compile(r"(^Extra\s+Handicap|Establishment).*", re.I),
            column_width=14,
            dtype="Int64",
            help=
            "No. of additional handicap races to discard or drop when establishing a valid handicap.  Usually 1-3 extra discards. One is a minimum.",
            examples=[1, 2],
        ),
        ColumnSpec(
            name="Comment",
            pattern=re.compile(r"^(Comment|Note|Help).*", re.I),
            column_width=35,
            dtype=str,
            help="Optional comment can be added here.",
            examples=[
                "Unless confidence in Pre-Series Handicaps is High, we must have \"Handicap Establishment Races\" (HERs).",
                ""
            ],
            is_required=False,
        ),
    ])                          # yapf: disable
