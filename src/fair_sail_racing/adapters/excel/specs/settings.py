"""Schema."""
import logging
import re
import sys

from fair_sail_racing.schema import Col, HandicapBlendingBalance, TeamScoring

from ..normalise import Normalise
from .base import ColumnSpec, SheetSpec, sample_sheet_one_value_help, LEFT_ARROW, BULLET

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
    Col.ADDITIONAL_DISCARDS,
    Col.COMMENT_DISCARDS,
    Col.HANDICAP_BLENDING_BALANCE,
    Col.COMMENT,
]
# ==============================================================


SCRATCH_COLUMNS = {
    Col.UP_TO_INCLUDING_RACE: ColumnSpec(
        name=Col.UP_TO_INCLUDING_RACE,
        pattern=re.compile(r"^(Up to and including).*", re.I),
        column_width=10,
        help_text="From previous Race Number up to and including this Race Number."
        ,
        examples=[3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 99],
    ),

    Col.DISCARDS: ColumnSpec(
        name=Col.DISCARDS,
        pattern=re.compile(r"^(Discard).*", re.I),
        column_width=10,
        help_text="Number of discards to apply." ,
        examples=[0, 1, 1, 1, 2, 2, 2, 3, 3, 4, 4],
    ),
    Col.COMMENT: ColumnSpec(
        name=Col.COMMENT,
        pattern=re.compile(r"^(Comment|Note|Help)\s*.*", re.I),
        column_width=35,
        help_text="Optional comments can be added here.\n\n"
        "Permitted Values:\nAnything you like!",
        examples=[#
            "NOTE: This is an example of a discard pattern for scratch races...",
             LEFT_ARROW + " we can start discards around this number of races. One discard, 3 races scored.",
             LEFT_ARROW + " one discard, 4 races scored.",
             LEFT_ARROW + " one discard, 5 races scored.",
             LEFT_ARROW + " two discards, 5 races scored.",
             LEFT_ARROW + " two discards, 6 races scored.",
             "",
             "",
             "",
             "",
             LEFT_ARROW + " this applies to 13 or more races.",
            ],
        is_column_required=False,
    ),
} # yapf: disable

HANDICAP_COLUMNS = {
     Col.UP_TO_INCLUDING_RACE: ColumnSpec(
        name=Col.UP_TO_INCLUDING_RACE,
        pattern=re.compile(r"^(Up to and including).*", re.I),
        column_width=10,
        help_text="From previous Race Number up to and including this Race Number.",
        examples=[1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 99],
    ),
    Col.HANDICAP_ESTABLISHMENT_RACES: ColumnSpec(
        name=Col.HANDICAP_ESTABLISHMENT_RACES,
        pattern=re.compile(r"^Handicap\s*Establish.*", re.I),
        column_width=12,
        help_text=
        "No. of handicap races to discard or drop when establishing a valid handicap.  Usually 1-3.",
        examples=[0, 1, 2, 2, 2, 3, 3, 3, 3, 3, 4, 4, 4],
    ),
    Col.ADDITIONAL_DISCARDS: ColumnSpec(
        name=Col.ADDITIONAL_DISCARDS,
        pattern=re.compile(r"^(Additional Discard).*", re.I),
        column_width=12,
        help_text=f"Extra discards to apply over and above number of \"{Col.HANDICAP_ESTABLISHMENT_RACES}\".\n"
        f"Total number of discards will be \"{Col.HANDICAP_ESTABLISHMENT_RACES}\" + \"{Col.ADDITIONAL_DISCARDS}\".",
        # f"Should be GREATER THAN OR EQUAL TO the number of \"{Col.HANDICAP_ESTABLISHMENT_RACES}\" and LESS THAN the number of races in the series.",
        examples=[0, 0, 0, 0, 0, 0, 0, 0, 1, 1, 2, 2, 2],
    ),
    Col.COMMENT_DISCARDS: ColumnSpec(
        name=Col.COMMENT_DISCARDS,
        pattern=re.compile(r"^(Comment|Note|Help)\s*-\s*[D].*", re.I),
        column_width=55,
        help_text="Optional comments can be added here.\n\n"
        "Permitted Values:\nAnything you like!",
        examples=[
            LEFT_ARROW + " we can only count a lone race like this if all competitor's \"Pre-Series Handicaps\" are valid!",
            LEFT_ARROW + " doing the best we can. Only one race to establish handicaps (one discard)! 1 of 2 races scored.",
            LEFT_ARROW + " doing the best we can. Only two races to establish handicaps (two discards)! 1 of 3 races scored.",
            LEFT_ARROW + " still a compromise. Only two races to establish handicaps (two discards). 2 of 4 races scored.",
            LEFT_ARROW + " compromise. Only two races to establish handicaps (two discards). 3 of 5 races scored.",
            LEFT_ARROW + " good. Three races to establish handicaps (three discards). 3 of 6 races scored.",
            LEFT_ARROW + " good. Three races to establish handicaps (three discards). 4 of 7 races scored.",
            LEFT_ARROW + " good. Three races to establish handicaps plus one additional discard = four discards. 4 of 8 races scored.",
            LEFT_ARROW + " good. Three races to establish handicaps plus one additional discard = four discards. 5 of 9 races scored.",
            LEFT_ARROW + " good. Three races to establish handicaps plus two additional discards = five discards. 5 of 10 races scored.",
            LEFT_ARROW + " very good. Four races to establish handicaps plus two additional discards = six discards. 5 of 11 races scored.",
            LEFT_ARROW + " very good. Four races to establish handicaps plus two additional discards = six discards. 6 of 12 races scored.",
            LEFT_ARROW + " this applies to 13 or more races.  But you may want to adjust this.",
        ],
        is_column_required=False,
    ),
    Col.HANDICAP_BLENDING_BALANCE: ColumnSpec(
        name=Col.HANDICAP_BLENDING_BALANCE,
        pattern=re.compile(r"^(Handicap\s+Blend).*", re.I),
        column_width=14,
        value_range=(HandicapBlendingBalance.RECOMMENDED.value, HandicapBlendingBalance.INDENTICAL.value),
        help_text=f"{sample_sheet_one_value_help}"
        "Sets balance between Handicap Blend Factor applied for Improving vs Declining race performance"
        " (after Handicap Establishment Races have been completed).\n\n"
        "Permitted Values:\n"
        f"{HandicapBlendingBalance.RECOMMENDED.value}\n"
        f"{HandicapBlendingBalance.INDENTICAL.value}\n\n"
        "Meaning = Improving:Declining..\n"
        f'{HandicapBlendingBalance.RECOMMENDED.value} = 100%:50%\n'
        f'{HandicapBlendingBalance.INDENTICAL.value} = 100%:100%\n\n'
        f"Note: Value during Handicap Establishment Races always = {HandicapBlendingBalance.INDENTICAL.value}."
        ,
        examples=[0],           # default. Index to value_range tuple.
        normalise_data_fn=Normalise.handicap_blending,
    ),
    Col.COMMENT: ColumnSpec(
        name=Col.COMMENT,
        pattern=re.compile(r"^(Comment|Note)$", re.I),
        column_width=60,
        is_column_required=False,
        help_text="Optional comments can be added here.\n\n"
        "Permitted Values:\nAnything you like!",
        examples=[LEFT_ARROW + "Recommend value assumes a worse-than-average performance is twice as likely as a better-than-average one."
                  ,
                  ],
    ),
} # yapf: disable

# ==============================================================

SCRATCH_SETTINGS = SheetSpec(
    name="Scratch Settings",
    pattern=re.compile(r"^(Scratch).*", re.I),
    help_text="Contains settings and discard pattern for scratch races.",
    generate_samples_from_columns=True,
    columns=order_columns(
        SCRATCH_COLUMNS,
        SCRATCH_SETTING_ORDER,
    ),
)

HANDICAP_SETTINGS = SheetSpec(
    name="Handicap Settings",
    pattern=re.compile(r"^(Handicap).*", re.I),
    help_text="Contains settings and discard pattern for handicap races.",
    generate_samples_from_columns=True,
    columns=order_columns(
        HANDICAP_COLUMNS,
        HANDICAP_SETTING_ORDER,
    ),
)

TEAM_SETTINGS = SheetSpec(
    name="Team Settings",
    pattern=re.compile(r"^(Team).*", re.I),
    help_text="Contains settings and discard pattern for team races.",
    generate_samples_from_columns=True,
    columns={ #
        Col.UP_TO_INCLUDING_RACE: ColumnSpec(
        name=Col.UP_TO_INCLUDING_RACE,
        pattern=re.compile(r"^(Up to and including).*", re.I),
        column_width=10,
        help_text="From previous Race Number up to and including this Race Number."
        ,
        examples=[3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 99],
    ),
    Col.DISCARD_TEAM_SCRATCH: ColumnSpec(
        name=Col.DISCARD_TEAM_SCRATCH,
        # Col.DISCARDS: ColumnSpec(
        #     name=Col.DISCARDS,
        pattern=re.compile(r"^(Discard|Team Discard).*", re.I),
        column_width=10,
        help_text="Number of discards to apply." ,
        examples=[0, 1, 1, 1, 2, 2, 2, 3, 3, 4, 4],
    ),
    Col.COMMENT_DISCARDS: ColumnSpec(
        name=Col.COMMENT_DISCARDS,
        pattern=re.compile(r"^(Comment|Note|Help)\s*-\s*[D].*", re.I),
        column_width=55,
        help_text="Optional comments can be added here.\n\n"
        "Permitted Values:\nAnything you like!",
        examples=[#
            "NOTE: This is an example of a discard pattern for scratch races...",
             LEFT_ARROW + " we can start discards around this number of races. One discard, 3 races scored.",
             LEFT_ARROW + " one discard, 4 races scored.",
             LEFT_ARROW + " one discard, 5 races scored.",
             LEFT_ARROW + " two discards, 5 races scored.",
             LEFT_ARROW + " two discards, 6 races scored.",
             "",
             "",
             "",
             "",
             LEFT_ARROW + " this applies to 13 or more races.",
            ],
        is_column_required=False,
    ),
    Col.TEAM_SIZE: ColumnSpec(
        name=Col.TEAM_SIZE,
        pattern=re.compile(r"^(Team Size|Size).*", re.I),
        column_width=8,
        help_text=f"{sample_sheet_one_value_help}"
        "Number in each team.\n\n"
        f"{BULLET} If a team has more members only the best \"{Col.TEAM_SIZE}\" number are counted.\n"
        f"{BULLET} If a team has less members a dummy member(s) is added to make up numbers usually scoring maximum points.\n"
        ,
        examples=[4],
        is_column_required=True,
        # normalise_data_fn=Normalise.handicap_blending, # FIXME
    ),
   Col.TEAM_SCORING: ColumnSpec(
        name=Col.TEAM_SCORING,
        pattern=re.compile(r"(Scoring|Team Scoring).*", re.I),
        column_width=14,
        value_range=(TeamScoring.BY_RACE.value, TeamScoring.OTHER.value),
        help_text=f"{sample_sheet_one_value_help}"
        "Teams can be scored a variety of ways.... TBA\n\n"
        "Permitted Values: TBA!\n"
        f"{TeamScoring.BY_RACE.value}\n"
        f"{TeamScoring.OTHER.value}\n\n",
        examples=[0],           # default. Index to value_range tuple.
        is_column_required=True,
        # normalise_data_fn=Normalise.handicap_blending, # FIXME
    ),
    Col.COMMENT: ColumnSpec(
        name=Col.COMMENT,
        pattern=re.compile(r"^(Comment|Note)$", re.I),
        column_width=60,
        is_column_required=False,
        help_text="Optional comments can be added here.\n\n"
        "Permitted Values:\nAnything you like!",
        examples=[#
            "", "", "", "", "", "", "", "", "", "", "", "", "",
             # ARROW + " this applies to 13 or more races.",
            ],
    ),
    })
# ==============================================================
