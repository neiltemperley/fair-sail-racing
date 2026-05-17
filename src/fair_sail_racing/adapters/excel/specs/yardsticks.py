"""Schema Only"""
import re

from fair_sail_racing.columns import Col

from .base import ColumnSpec, SheetSpec

# ##############################################################

YARDSTICKS = SheetSpec(
    name="Yardsticks",
    pattern=re.compile(r"^(Yardstick).*", re.I),
    help="Yardsticks.",
    generate_samples_from_columns=True,
    is_required=False,
    columns={
        Col.CLASS: ColumnSpec(
            name=Col.CLASS,
            pattern=re.compile(r"^(Class)", re.I),
            help="Class of boat.",
            examples=["Tasar", "Tasar", "Corsair", "Tasar", "49er", "Corsair"],
            #normalise_data_fn=Normalise.sail_no,
            is_column_required=True,
            column_width=8,
        ),
        Col.YARDSTICK: ColumnSpec(
            name=Col.YARDSTICK,
            pattern=re.compile(r"^(Yardstick|Rating).*", re.I),
            help="Yarkstick rating.",
            examples=[1080, 998],
            is_column_required=True,
            column_width=20,
        ),
        Col.COMMENT: ColumnSpec(
            name=Col.COMMENT,
            pattern=re.compile(r"^(Comment|Note).*", re.I),
            column_width=40,
            is_column_required=False,
            help="Optional comments can be added here.",
            examples=["Club adjusted yardstick.",],
        ),
    }) # yapf: disable
