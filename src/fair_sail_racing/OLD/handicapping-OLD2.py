"""Schema Only"""
import re

from .base import ColumnSpec, SheetSpec
from ..normalise import Normalise

HANDICAPPING = SheetSpec(
    name="Handicapping",
    pattern=re.compile(r"^(Handicap).*", re.I),
    help="Contains handicap settings.",
    generate_samples_from_columns=True,
    columns=[
        ColumnSpec(
            name="Handicap Blending Balance",
            pattern=re.compile(r"^(Handicap\s+Blend).*", re.I),
            column_width=14,
            dtype="string",  # better understands Python None and pd.NA for empty cells.
            value_range="Recommended, Identical",
            help=
            "Sets balance between Handicap Blend Factor applied for Improving vs Declining race performance.\n\n"
            "Permitted Values:\nRecommended\nIdentical\n\n"
            "Meaning = Improving:Declining..\nRecommended = 100%:50%\nIdentical = 100%:100%\n\n"
            "Note: Value during Handicap Establishment Races always = Identical."
            ,
            examples=["Recommended"],
            normalise_data_fn=Normalise.handicap_blending,
        ),
        ColumnSpec(
            name="Comment",
            pattern=re.compile(r"^(Comment|Note).*", re.I),
            column_width=65,
            dtype="string",
            is_required=False,
            help="Optional comment can be added here.",
            examples=["Recommend value assumes a worse-than-average performance is twice as likely as a better-than-average one."
                      ,
                    ],
        ),
    ])                          # yapf: disable
