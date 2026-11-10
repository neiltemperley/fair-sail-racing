# Copyright (c) 2025-2026 Neil Temperley
# SPDX-License-Identifier: MIT
# See the LICENSE file in the project root for full license text.
# https://github.com/neiltemperley/fair-sail-racing

"""Schema Only"""
import re

from fair_sail_racing.schema import Col

from .base import InputColumnSpec, SheetSpec, sample_sheet_one_value_help

# ##############################################################

EVENT = SheetSpec(
    name="Event",
    pattern=re.compile(r"^(Event)$", re.I),
    help_text="Event details.",
    generate_samples_from_columns=True,
    columns={
        Col.EVENT_TITLE: InputColumnSpec(
            name=Col.EVENT_TITLE,
            pattern=re.compile(r"^(Event|Title).*", re.I),
            help_text=f"{sample_sheet_one_value_help}"
            "Title of the event OR leave blank. Will appear on printouts.",
            examples=["Legends Championships 2027"],
            column_width=30,
        ),
        Col.EVENT_SUBTITLE: InputColumnSpec(
            name=Col.EVENT_SUBTITLE,
            pattern=re.compile(r"^(Subtitle|Sub[- ]*Title).*", re.I),
            help_text=f"{sample_sheet_one_value_help}"
            "Optional subtitle to appear on printouts.",
            examples=["Provisional Results"],
            is_column_required=False,
            column_width=24,
        ),
        Col.EVENT_VENUE: InputColumnSpec(
            name=Col.EVENT_VENUE,
            pattern=re.compile(r"^(Venue|Location|Host|Club).*", re.I),
            help_text=f"{sample_sheet_one_value_help}"
            "Venue or location where event was held OR leave blank.\n"
            "This will appear on printouts.",
            examples=["Stormy Waters Sailing Club"],
            column_width=24,
        ),
        Col.COMMENT: InputColumnSpec(
            name=Col.COMMENT,
            pattern=re.compile(r"^(Comment|Note).*", re.I),
            column_width=20,
            is_column_required=False,
            help_text="Optional comments can be added here.\n\n"
            "Permitted Values:\nAnything you like!",
            examples=["This event featured many visitors.",],
        ),
    }) # yapf: disable
