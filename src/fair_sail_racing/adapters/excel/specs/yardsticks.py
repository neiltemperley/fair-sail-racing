# Copyright (c) 2025-2026 Neil Temperley
# SPDX-License-Identifier: MIT
# See the LICENSE file in the project root for full license text.
# https://github.com/neiltemperley/fair-sail-racing

"""Schema Only"""
import re

from fair_sail_racing.schema import Col

from .base import InputColumnSpec, SheetSpec

# ##############################################################

YARDSTICKS = SheetSpec(
    name="Yardsticks",
    pattern=re.compile(r"^(Yardstick).*", re.I),
    help_text="Yardsticks.",
    generate_samples_from_columns=True,
    is_required=False,
    columns={
        Col.CLASS: InputColumnSpec(
            # Note: We don't use 'None' or 'N/A' as suggested user values for 'Unknown' because
            # they are interpreted by the Excel reader.
            name=Col.CLASS,
            pattern=re.compile(r"^(Class)", re.I),
            help_text="Class of boat.\n"
            "Must have one entry for each class name in the \"Competitors\" sheet!\n"
            f"Use \"{Col.CLASS}\" = Unknown and \"{Col.YARDSTICK}\" = 1000\n"
            "when all competing boats are the same class.",
            examples=["Unknown", "29er", "49er", "Corsair", "ILCA 7", "MG", "Tasar", ],
            is_column_required=True,
            column_width=8,
        ),
        Col.YARDSTICK: InputColumnSpec(
            name=Col.YARDSTICK,
            pattern=re.compile(r"^(Yardstick|Rating).*", re.I),
            help_text="Yarkstick rating.",
            examples=[1000, 965, 773, 1195, 1140, 1060, 1080],
            is_column_required=True,
            column_width=9,
        ),
        Col.COMMENT: InputColumnSpec(
            name=Col.COMMENT,
            pattern=re.compile(r"^(Comment|Note).*", re.I),
            column_width=60,
            is_column_required=False,
            help_text="Optional comments can be added here.\n\n"
            "Permitted Values:\nAnything you like!",
            examples=["Unknown: Use this when all competing boats are the same class and yardsticks aren't really required.", "", "",
                      "De Havilland 16' Corsair.",
                      "","",
                      "Note: These are example (Australian) yardsticks. Check before using!!",],
        ),
    }) # yapf: disable
