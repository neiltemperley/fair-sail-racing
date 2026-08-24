"""Schema Only"""
import re

from fair_sail_racing.schema import Col

from .base import ColumnSpec, SheetSpec

# ##############################################################

YARDSTICKS = SheetSpec(
    name="Yardsticks",
    pattern=re.compile(r"^(Yardstick).*", re.I),
    help_text="Yardsticks.",
    generate_samples_from_columns=True,
    is_required=False,
    columns={
        Col.CLASS: ColumnSpec(
            name=Col.CLASS,
            pattern=re.compile(r"^(Class)", re.I),
            help_text="Class of boat.",
            examples=["29er", "49er", "Corsair", "ILCA 7", "Tasar", ],
            #normalise_data_fn=Normalise.sail_no,
            is_column_required=True,
            column_width=8,
        ),
        Col.YARDSTICK: ColumnSpec(
            name=Col.YARDSTICK,
            pattern=re.compile(r"^(Yardstick|Rating).*", re.I),
            help_text="Yarkstick rating.",
            examples=[840, 740, 1135, 1100, 1020],
            is_column_required=True,
            column_width=20,
        ),
        Col.COMMENT: ColumnSpec(
            name=Col.COMMENT,
            pattern=re.compile(r"^(Comment|Note).*", re.I),
            column_width=40,
            is_column_required=False,
            help_text="Optional comments can be added here.\n\n"
            "Permitted Values:\nAnything you like!",
            examples=["",
                      "",
                      "De Havilland 16' Corsair.",],
        ),
    }) # yapf: disable
