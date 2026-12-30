# Copyright (c) 2025-2026 Neil Temperley
# SPDX-License-Identifier: MIT
# See the LICENSE file in the project root for full license text.
# https://github.com/neiltemperley/fair-sail-racing

"""Schema."""
import re

from fair_sail_racing.schema import Col, TeamScoring, Code

from .base import (BULLET, LEFT_ARROW, InputColumnSpec, SheetSpec,
                   sample_sheet_one_value_help)

# ##############################################################

TEAM_SETTINGS = SheetSpec(
    name="Team Settings",
    pattern=re.compile(r"^(Team).*", re.I),
    help_text="Contains settings and discard pattern for team races.",
    generate_samples_from_columns=True,
    columns={ #
        Col.UP_TO_INCLUDING_RACE: InputColumnSpec(
        name=Col.UP_TO_INCLUDING_RACE,
        pattern=re.compile(r"^(Up to and including).*", re.I),
        column_width=10,
        help_text="From previous Race Number up to and including this Race Number."
        ,
        examples=[3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 99],
    ),
    Col.DISCARD_TEAM_SCRATCH: InputColumnSpec(
        name=Col.DISCARD_TEAM_SCRATCH,
        # Col.DISCARDS: ColumnSpec(
        #     name=Col.DISCARDS,
        pattern=re.compile(r"^(Discard|Team Discard).*", re.I),
        column_width=10,
        help_text="Number of discards to apply." ,
        examples=[0, 1, 1, 1, 2, 2, 2, 3, 3, 4, 4],
    ),
    Col.COMMENT_DISCARDS: InputColumnSpec(
        name=Col.COMMENT_DISCARDS,
        pattern=re.compile(r"^(Comment|Note|Help)\s*-\s*[D].*", re.I),
        is_column_required=False,
        column_width=55,
        help_text="Optional comments can be added here.\n\n"
        "Permitted Values:\nAnything you like!",
        examples=[#
            "NOTE: This is an example of a discard pattern for team races...",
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
    ),
    Col.TEAM_SIZE: InputColumnSpec(
        name=Col.TEAM_SIZE,
        pattern=re.compile(r"^(Team Size|Size).*", re.I),
        column_width=8,
        help_text=f"{sample_sheet_one_value_help}"
        "Number in each team.\n\n"
        f"{BULLET} If a team has more members only the best \"{Col.TEAM_SIZE}\" number are counted.\n"
        "  This isn't recommended because extra boats can gang up on smaller teams.\n"
        f"{BULLET} If a team has less members a dummy member(s) is added to make up numbers usually scoring maximum points.\n"
        ,
        examples=[4],
        is_column_required=True,
    ),
    Col.N_TEAMS_PER_RACE: InputColumnSpec(
        name=Col.N_TEAMS_PER_RACE,
        pattern=re.compile(r"^(Teams per|N teams).*", re.I),
        column_width=8,
        help_text=f"{sample_sheet_one_value_help}"
        "Number of teams participating in each race.\n\n"
        f"\"{Col.N_TEAMS_PER_RACE}\" times \"{Col.TEAM_SIZE}\" plus one, sets penalties, e.g. for \"{Code.DISQUALIFIED}\".\n"
        ,
        examples=[2],
        is_column_required=True,
    ),
    Col.TEAM_SCORING: InputColumnSpec(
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
    ),
    Col.COMMENT: InputColumnSpec(
        name=Col.COMMENT,
        pattern=re.compile(r"^(Comment|Note)$", re.I),
        is_column_required=False,
        column_width=60,
        help_text="Optional comments can be added here.\n\n"
        "Permitted Values:\nAnything you like!",
        examples=[#
            "", "", "", "", "", "", "", "", "", "", "", "", "",
             # ARROW + " this applies to 13 or more races.",
            ],
    ),
    }) # yapf: disable
