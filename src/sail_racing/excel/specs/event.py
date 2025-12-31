"""Schema Only"""
import re

from .base import ColumnSpec, SheetSpec

EVENT = SheetSpec(
    name="Event",
    pattern=re.compile(r"^(Event)$", re.I),
    help="Event details.",
    columns=[
        ColumnSpec(
            name="Event Title",
            pattern=re.compile(r"^(Event|Title).*", re.I),
            dtype=str,
            help="Title of the event OR leave blank. Will appear on printouts.",
            example="Tasar State Championships 2027",
        ),
        ColumnSpec(
            name="Location",
            pattern=re.compile(r"^(Location|Host|Club).*", re.I),
            dtype=str,
            help=
            "Location where event was held OR leave blank.  Will appear on printouts.",
            example="Stormy Waters Sailing Club",
        ),
        ColumnSpec(name="Sub Title",
                   pattern=re.compile(r"^(Extra|Sub\s*Title).*", re.I),
                   dtype=str,
                   help="Optional sub title to appear on printouts.",
                   example="Final Results",
                   is_required=False),
    ])
