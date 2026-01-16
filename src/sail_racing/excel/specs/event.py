"""Schema Only"""
import re

from .base import ColumnSpec, SheetSpec

# ##############################################################

EVENT = SheetSpec(
    name="Event",
    pattern=re.compile(r"^(Event)$", re.I),
    help="Event details.",
    generate_samples_from_columns=True,
    columns=[
        ColumnSpec(
            name="Event Title",
            pattern=re.compile(r"^(Event|Title).*", re.I),
            dtype=str,
            help="Title of the event OR leave blank. Will appear on printouts.",
            examples=["Tasar State Championships 2027"],
            column_width=40,
        ),
        ColumnSpec(
            name="Subtitle",
            pattern=re.compile(r"^(Extra|Subtitle|Sub[- ]*Title).*", re.I),
            dtype=str,
            help="Optional sub title to appear on printouts.",
            examples=["Preliminary Results"],
            is_required=False,
            column_width=20,
        ),
        ColumnSpec(
            name="Location",
            pattern=re.compile(r"^(Location|Host|Club).*", re.I),
            dtype=str,
            help=
            "Location where event was held OR leave blank.  Will appear on printouts.",
            examples=["Stormy Waters Sailing Club"],
            column_width=28,
        ),
    ])
