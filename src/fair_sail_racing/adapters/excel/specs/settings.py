"""Schema."""
import logging
import re
import sys

from fair_sail_racing.schema import Col, HandicapBlendingBalance

from ..normalise import Normalise
from .base import ColumnSpec, SheetSpec, sample_sheet_one_value_help

# ##############################################################
logger = logging.getLogger(__name__)
handler = logging.StreamHandler(sys.stdout)
formatter_str: str = '%(levelname)-8s:%(filename)-15s:%(lineno)4d: %(funcName)-12s: %(message)s'
formatter = logging.Formatter(formatter_str)
handler.setFormatter(formatter)
logger.addHandler(handler)
logger.setLevel(logging.DEBUG)  # DEBUG, INFO, WARNING, ERROR
# ##############################################################

ARROW = "←"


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
    # Col.UP_TO_INCLUDING_RACE: ColumnSpec(
    #     name=Col.UP_TO_INCLUDING_RACE,
    #     pattern=re.compile(r"^(Up to and including).*", re.I),
    #     column_width=10,
    #     help="From previous Race Number up to and including this Race Number.",
    #     examples=[6, 99],
    # ),

} # yapf: disable

SCRATCH_EXTRA_COLUMNS = {
    Col.UP_TO_INCLUDING_RACE: ColumnSpec(
        name=Col.UP_TO_INCLUDING_RACE,
        pattern=re.compile(r"^(Up to and including).*", re.I),
        column_width=10,
        help="From previous Race Number up to and including this Race Number."
        ,
        examples=[3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 99],
    ),

    Col.DISCARDS: ColumnSpec(
        name=Col.DISCARDS,
        pattern=re.compile(r"^(Discard).*", re.I),
        help="Number of discards to apply." ,
        examples=[0, 1, 1, 1, 2, 2, 2, 3, 3, 4, 4],
    ),
    Col.COMMENT: ColumnSpec(
        name=Col.COMMENT,
        pattern=re.compile(r"^(Comment|Note|Help)\s*.*", re.I),
        column_width=35,
        help="Optional comments can be added here.",
        examples=[#
            "NOTE: This is an example of a discard pattern for scratch races...",
             ARROW + " we can start discards around this number of races. One discard, 3 races scored.",
             ARROW + " one discard, 4 races scored.",
             ARROW + " one discard, 5 races scored.",
             ARROW + " two discards, 5 races scored.",
             ARROW + " two discards, 6 races scored.",
             "",
             "",
             "",
             "",
             ARROW + " this applies to 13 or more races.",
            ],
        is_column_required=False,
    ),
} # yapf: disable

HANDICAP_EXTRA_COLUMNS = {
     Col.UP_TO_INCLUDING_RACE: ColumnSpec(
        name=Col.UP_TO_INCLUDING_RACE,
        pattern=re.compile(r"^(Up to and including).*", re.I),
        column_width=10,
        help="From previous Race Number up to and including this Race Number.",
        examples=[1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 99],
    ),

   # logger.warning('FIXME: Maybe switch to 2026-05-18 11:33')
    Col.DISCARDS: ColumnSpec(
        name=Col.DISCARDS,
        pattern=re.compile(r"^(Discard).*", re.I),
        help="Total number of discards to apply."
        f"Should be GREATER THAN OR EQUAL TO the number of \"{Col.HANDICAP_ESTABLISHMENT_RACES}\" and LESS THAN the number of races in the series.",
        examples=[0, 1, 2, 2, 2, 3, 3, 4, 4, 5, 6, 6, 6],
    ),
    Col.HANDICAP_ESTABLISHMENT_RACES: ColumnSpec(
        name=Col.HANDICAP_ESTABLISHMENT_RACES,
        pattern=re.compile(r"^Handicap\s*Establish.*", re.I),
        column_width=14,
        help=
        "No. of handicap races to discard or drop when establishing a valid handicap.  Usually 1-3 extra discards compared to scratch settings.\n"
        "One is a minimum.",
        examples=[0, 1, 2, 2, 2, 3, 3, 3, 3, 3, 4, 4, 4],
    ),
    Col.COMMENT_DISCARDS: ColumnSpec(
        name=Col.COMMENT_DISCARDS,
        pattern=re.compile(r"^(Comment|Note|Help)\s*-\s*[D].*", re.I),
        column_width=55,
        help="Optional comments can be added here.",
        examples=[
            ARROW + " we can only count a lone race like this if all competitor's \"Pre-Series Handicaps\" are valid!",
            ARROW + " doing the best we can. Only one race to establish handicaps (one discard)! 1 of 2 races scored.",
            ARROW + " doing the best we can. Only two races to establish handicaps (two discards)! 1 of 3 races scored.",
            ARROW + " still a compromise. Only two races to establish handicaps (two discards). 2 of 4 races scored.",
            ARROW + " compromise. Only two races to establish handicaps (two discards). 3 of 5 races scored.",
            ARROW + " good. Three races to establish handicaps (three discards). 3 of 6 races scored.",
            ARROW + " good. Three races to establish handicaps (three discards). 4 of 7 races scored.",
            ARROW + " good. Three races to establish handicaps plus one extra discard = four discards. 4 of 8 races scored.",
            ARROW + " good. Three races to establish handicaps plus one extra discard = four discards. 5 of 9 races scored.",
            ARROW + " good. Three races to establish handicaps plus two extra discards = five discards. 5 of 10 races scored.",
            ARROW + " very good. Four races to establish handicaps plus two extra discards = six discards. 5 of 11 races scored.",
            ARROW + " very good. Four races to establish handicaps plus two extra discards = six discards. 6 of 12 races scored.",
            ARROW + " this applies to 13 or more races.  But you may want to adjust this.",
            "NOTE: The process of establishing valid handicaps unavoidably uses up discards!\n"
            "We need at least one dicard per Handicap Establishment Race (HER)\n"
            "This can only be avoided by having better quality (higher confidence) \"Pre-Series Handicaps\"!",
            "NOTE: For short series try and get \"Pre-Series Handicap\" data for your competitors!",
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
        examples=[ARROW + "Recommend value assumes a worse-than-average performance is twice as likely as a better-than-average one."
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
