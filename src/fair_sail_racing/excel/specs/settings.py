"""Schema Only"""
import logging
import re
import sys

from .base import ColumnSpec, SheetSpec, sample_sheet_one_value_help
from ..normalise import Normalise
from ...columns.canonical import Col, HandicapBlendingBalance

# ##############################################################
logger = logging.getLogger(__name__)
handler = logging.StreamHandler(sys.stdout)
formatter_str: str = '%(levelname)-8s:%(filename)-15s:%(lineno)4d: %(funcName)-12s: %(message)s'
formatter = logging.Formatter(formatter_str)
handler.setFormatter(formatter)
logger.addHandler(handler)
logger.setLevel(logging.DEBUG)  # DEBUG, INFO, WARNING, ERROR
# ##############################################################


def order_columns(
    columns: dict[Col, ColumnSpec],
    order: list[Col],
) -> dict[Col, ColumnSpec]:
    """Return a new dict reordered according to `order`."""
    missing = set(order) - set(columns)
    if missing:
        logger.error("columns = %s", columns)
        logger.error("order   = %s", order)
        raise ValueError(f"Unknown columns in order: {missing}")

    return {name: columns[name] for name in order}


# ==============================================================
# Column Order in Setting sheets
SCRATCH_SETTING_ORDER = [
    Col.UP_TO_INCLUDING_RACE,
    Col.DISCARDS,
    Col.COMMENT,
]

HANDICAP_SETTING_ORDER = [
    Col.UP_TO_INCLUDING_RACE,
    Col.HANDICAP_ESTABLISHMENT_RACES,
    Col.DISCARDS,
    Col.COMMENT_DISCARDS,
    Col.HANDICAP_BLENDING_BALANCE,
    Col.COMMENT,
]
# ==============================================================


COMMON_SETTING_COLUMNS = {
    Col.UP_TO_INCLUDING_RACE: ColumnSpec(
        name=Col.UP_TO_INCLUDING_RACE,
        pattern=re.compile(r"^(Up to and including).*", re.I),
        column_width=10,
        help="From previous Race Number up to and including this Race Number.",
        examples=[6, 99],
    ),
    Col.DISCARDS: ColumnSpec(
        name=Col.DISCARDS,
        pattern=re.compile(r"^(Discard).*", re.I),
        help="Number of discards to apply.",
        examples=[1, 2],
    ),
} # yapf: disable

SCRATCH_EXTRA_COLUMNS = {
    Col.COMMENT: ColumnSpec(
        name=Col.COMMENT,
        pattern=re.compile(r"^(Comment|Note|Help)\s*.*", re.I),
        column_width=35,
        help="Optional comments can be added here.",
        examples=["", ""],
        is_column_required=False,
    ),
} # yapf: disable

HANDICAP_EXTRA_COLUMNS = {
        Col.HANDICAP_ESTABLISHMENT_RACES: ColumnSpec(
            name=Col.HANDICAP_ESTABLISHMENT_RACES,
            pattern=re.compile(r"^Handicap\s*Establish.*", re.I),
            column_width=14,
            help=
            "No. of additional handicap races to discard or drop when establishing a valid handicap.  Usually 1-3 extra discards. One is a minimum.",
            examples=[1, 2],
        ),
        Col.COMMENT_DISCARDS: ColumnSpec(
            name=Col.COMMENT_DISCARDS,
            pattern=re.compile(r"^(Comment|Note|Help)\s*-\s*[D].*", re.I),
            column_width=35,
            help="Optional comments can be added here.",
            examples=[
                "Unless confidence in \"Pre-Series Handicaps\" for ALL boats is High, we must have \"Handicap Establishment Races\" (HERs).",
                ""
            ],
            is_column_required=False,
        ),
        Col.HANDICAP_BLENDING_BALANCE: ColumnSpec(
            name=Col.HANDICAP_BLENDING_BALANCE,
            pattern=re.compile(r"^(Handicap\s+Blend).*", re.I),
            column_width=14,
            value_range="Recommended, Identical",
            help=f"{sample_sheet_one_value_help}"
            "Sets balance between Handicap Blend Factor applied for Improving vs Declining race performance.\n\n"
            "Permitted Values:\n"
            f"{HandicapBlendingBalance.RECOMMENDED.value}\n"
            f"{HandicapBlendingBalance.INDENTICAL.value}\n\n"
            "Meaning = Improving:Declining..\n"
            f'{HandicapBlendingBalance.RECOMMENDED.value} = 100%:50%\n'
            f'{HandicapBlendingBalance.INDENTICAL.value} = 100%:100%\n\n'
            f"Note: Value during Handicap Establishment Races always = {HandicapBlendingBalance.INDENTICAL.value}."
            ,
            examples=[HandicapBlendingBalance.RECOMMENDED.value],
            normalise_data_fn=Normalise.handicap_blending,
        ),
        Col.COMMENT: ColumnSpec(
            name=Col.COMMENT,
            pattern=re.compile(r"^(Comment|Note)$", re.I),
            column_width=60,
            is_column_required=False,
            help="Optional comments can be added here.",
            examples=["Recommend value assumes a worse-than-average performance is twice as likely as a better-than-average one."
                      ,
                    ],
        ),
} # yapf: disable

# ==============================================================

SCRATCH_SETTINGS = SheetSpec(
    name="Scratch Settings",
    pattern=re.compile(r"^(Scratch).*", re.I),
    help="Contains settings and discard pattern for scratch races.",
    generate_samples_from_columns=True,
    columns=order_columns(
        COMMON_SETTING_COLUMNS | SCRATCH_EXTRA_COLUMNS,
        SCRATCH_SETTING_ORDER,
    ),
)

HANDICAP_SETTINGS = SheetSpec(
    name="Handicap Settings",
    pattern=re.compile(r"^(Handicap).*", re.I),
    help="Contains settings and discard pattern for handicap races.",
    generate_samples_from_columns=True,
    columns=order_columns(
        COMMON_SETTING_COLUMNS | HANDICAP_EXTRA_COLUMNS,
        HANDICAP_SETTING_ORDER,
    ),
)

# ==============================================================
