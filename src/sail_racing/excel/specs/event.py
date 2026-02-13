"""Schema Only"""
import re

from .base import ColumnSpec, SheetSpec
from ...columns.canonical import Col

# ##############################################################

EVENT = SheetSpec(
    name="Event",
    pattern=re.compile(r"^(Event)$", re.I),
    help="Event details.",
    generate_samples_from_columns=True,
    columns={
        Col.EVENT_TITLE: ColumnSpec(
            name=Col.EVENT_TITLE,
            pattern=re.compile(r"^(Event|Title).*", re.I),
            dtype=str,
            help="Title of the event OR leave blank. Will appear on printouts.",
            examples=["Tasar State Championships 2027"],
            column_width=40,
        ),
        Col.EVENT_SUBTITLE: ColumnSpec(
            name=Col.EVENT_SUBTITLE,
            pattern=re.compile(r"^(Subtitle|Sub[- ]*Title).*", re.I),
            dtype=str,
            help="Optional subtitle to appear on printouts.",
            examples=["Preliminary Results"],
            is_required=False,
            column_width=20,
        ),
        Col.EVENT_VENUE: ColumnSpec(
            name=Col.EVENT_VENUE,
            pattern=re.compile(r"^(Venue|Location|Host|Club).*", re.I),
            dtype=str,
            help=
            "Venue or location where event was held OR leave blank.\n"
            "This will appear on printouts.",
            examples=["Stormy Waters Sailing Club"],
            column_width=28,
        ),
        Col.COMMENT: ColumnSpec(
            name=Col.COMMENT,
            pattern=re.compile(r"^(Comment|Note).*", re.I),
            column_width=40,
            dtype="string",
            is_required=False,
            help="Optional comment can be added here.",
            examples=["This event featured many visitors.",],
        ),
    }) # yapf: disable
