# Copyright (c) 2025-2026 Neil Temperley
# SPDX-License-Identifier: MIT
# See the LICENSE file in the project root for full license text.
# https://github.com/neiltemperley/fair-sail-racing

"""Schema."""
import re

from fair_sail_racing.schema import Col, HandicapBlendingBalance

from ..normalisation import Normalisation
from ..validation.validation import Validator
from .base import (LEFT_ARROW, InputColumnSpec, SheetSpec,
                   sample_sheet_one_value_help)

# ##############################################################

HANDICAP_SETTINGS = SheetSpec(
    name="Handicap Settings",
    pattern=re.compile(r"^(Handicap).*", re.I),
    help_text="Contains settings and discard pattern for handicap races.",
    generate_samples_from_columns=True,
    columns={ #
        Col.UP_TO_INCLUDING_RACE: InputColumnSpec(
            name=Col.UP_TO_INCLUDING_RACE,
            pattern=re.compile(r"^(Up to and including).*", re.I),
            column_width=10,
            help_text="From previous Race Number up to and including this Race Number.",
            examples=[1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 99],
        ),
        Col.HANDICAP_ESTABLISHMENT_RACES: InputColumnSpec(
            name=Col.HANDICAP_ESTABLISHMENT_RACES,
            pattern=re.compile(r"^Handicap\s*Establish.*", re.I),
            # validate_data_fn=Validator.integer_not_string,
            column_width=12,
            help_text=
            "No. of handicap races to discard or drop when establishing a valid handicap.  Usually 1-3.",
            examples=[0, 1, 2, 2, 2, 3, 3, 3, 3, 3, 4, 4, 4],
        ),
        Col.ADDITIONAL_DISCARDS: InputColumnSpec(
            name=Col.ADDITIONAL_DISCARDS,
            pattern=re.compile(r"^(Additional Discard).*", re.I),
            column_width=12,
            help_text=f"Extra discards to apply over and above number of \"{Col.HANDICAP_ESTABLISHMENT_RACES}\".\n"
            f"Total number of discards will be \"{Col.HANDICAP_ESTABLISHMENT_RACES}\" + \"{Col.ADDITIONAL_DISCARDS}\".",
            # f"Should be GREATER THAN OR EQUAL TO the number of \"{Col.HANDICAP_ESTABLISHMENT_RACES}\" and LESS THAN the number of races in the series.",
        examples=[0, 0, 0, 0, 0, 0, 0, 0, 1, 1, 2, 2, 2],
        ),
        Col.COMMENT_DISCARDS: InputColumnSpec(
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
        Col.HANDICAP_BLENDING_BALANCE: InputColumnSpec(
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
            normalise_data_fn=Normalisation.handicap_blending,
        ),
        Col.COMMENT: InputColumnSpec(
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
    }) # yapf: disable
