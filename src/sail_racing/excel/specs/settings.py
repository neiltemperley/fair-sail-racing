"""Schema Only"""
import logging
import re
import sys

from .base import ColumnSpec, SheetSpec
from ..normalise import Normalise

# ##############################################################
logger = logging.getLogger(__name__)
handler = logging.StreamHandler(sys.stdout)
formatter_str: str = '%(levelname)-8s:%(filename)-15s:%(lineno)4d: %(funcName)-12s: %(message)s'
formatter = logging.Formatter(formatter_str)
handler.setFormatter(formatter)
logger.addHandler(handler)
logger.setLevel(logging.DEBUG)  # DEBUG, INFO, WARNING, ERROR
# ##############################################################


def order_columns(columns: list[ColumnSpec],
                  order: list[str]) -> list[ColumnSpec]:
    by_name = {c.name: c for c in columns}

    missing = set(order) - by_name.keys()
    if missing:
        logger.error(f'columns \t= \n{columns}')
        logger.error(f'order \t= \n{order}')
        raise ValueError(f"Unknown columns in order: {missing}")

    return [by_name[name] for name in order]


# ==============================================================
# Column Order in Setting sheets
SCRATCH_SETTING_ORDER = [
    "Up to and including Race",
    "Discards",
    "Comment",
]

HANDICAP_SETTING_ORDER = [
    "Up to and including Race",
    "Handicap Establishment Races",
    "Discards",
    "Comment - Discards",
    "Handicap Blending Balance",
    "Comment",
]
# ==============================================================


COMMON_SETTING_COLUMNS = [
    ColumnSpec(
        name="Up to and including Race",
        pattern=re.compile(r"^(Up to and including).*", re.I),
        column_width=10,
        dtype="Int64",
        help="From previous Race Number up to and including this Race Number.",
        examples=[6, 99],
    ),
    ColumnSpec(
        name="Discards",
        pattern=re.compile(r"^(Discard).*", re.I),
        dtype="Int64",
        help="Number of discards to apply.",
        examples=[1, 2],
    ),
]                               # yapf: disable

SCRATCH_EXTRA_COLUMNS = [
    ColumnSpec(
        name="Comment",
        pattern=re.compile(r"^(Comment|Note|Help)\s*.*", re.I),
        column_width=35,
        dtype=str,
        help="Optional comment can be added here.",
        examples=["", ""],
        is_required=False,
    ),
]                              # yapf: disable

HANDICAP_EXTRA_COLUMNS = [
        ColumnSpec(
            name="Handicap Establishment Races",
            pattern=re.compile(r"^Handicap\s*Establish.*", re.I),
            column_width=14,
            dtype="Int64",
            help=
            "No. of additional handicap races to discard or drop when establishing a valid handicap.  Usually 1-3 extra discards. One is a minimum.",
            examples=[1, 2],
        ),
        ColumnSpec(
            name="Comment - Discards",
            pattern=re.compile(r"^(Comment|Note|Help)\s*-\s*[D].*", re.I),
            column_width=35,
            dtype=str,
            help="Optional comment can be added here.",
            examples=[
                "Unless confidence in \"Pre-Series Handicaps\" for ALL boats is High, we must have \"Handicap Establishment Races\" (HERs).",
                ""
            ],
            is_required=False,
        ),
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
            pattern=re.compile(r"^(Comment|Note)$", re.I),
            column_width=60,
            dtype="string",
            is_required=False,
            help="Optional comment can be added here.",
            examples=["Recommend value assumes a worse-than-average performance is twice as likely as a better-than-average one."
                      ,
                    ],
        ),
]                               # yapf: disable

# ==============================================================

SCRATCH_SETTINGS = SheetSpec(
    name="Scratch Settings",
    pattern=re.compile(r"^(Scratch).*", re.I),
    help="Contains settings and discard pattern for scratch races.",
    generate_samples_from_columns=True,
    columns=order_columns(
        COMMON_SETTING_COLUMNS + SCRATCH_EXTRA_COLUMNS,
        SCRATCH_SETTING_ORDER,
    ),
)

HANDICAP_SETTINGS = SheetSpec(
    name="Handicap Settings",
    pattern=re.compile(r"^(Handicap).*", re.I),
    help="Contains settings and discard pattern for handicap races.",
    generate_samples_from_columns=True,
    columns=order_columns(
        COMMON_SETTING_COLUMNS + HANDICAP_EXTRA_COLUMNS,
        HANDICAP_SETTING_ORDER,
    ),
)

# ==============================================================
