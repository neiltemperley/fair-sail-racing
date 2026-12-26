# Copyright (c) 2025-2026 Neil Temperley
# SPDX-License-Identifier: MIT
# See the LICENSE file in the project root for full license text.
# https://github.com/neiltemperley/fair-sail-racing
"""Schema Only for one a Race sheet of "Race 1", "Race 2" etc."""
import re

import pandas as pd
from fair_sail_racing.pipeline.race.code_specs import (
    RRS_CODE_SPECS, SCORING_PENALTY_CODES, INPUT_USER_CODE_SPECS,
    scoring_codes, scoring_codes_short_help)
from fair_sail_racing.schema import Code, Col

from ..normalisation import Normalisation
from .base import (BULLET, InputColumnSpec, SheetSpec,
                   sample_sheet_one_value_help)

td = Normalisation.excel_time_to_timedelta  # method alias
edv = Normalisation.excel_date_value  # method alias
# ##############################################################

nfc = "\n".join(scoring_codes(is_RRS_only=False))


def sailing_codes_short_help_str():
    """Returns a complete help string.
    :returns: 
    """
    s1 = "\n".join(scoring_codes_short_help(INPUT_USER_CODE_SPECS))
    s2 = "\n".join(scoring_codes_short_help(RRS_CODE_SPECS))
    s = f'\n{"-"*20}\nExtras:\n{s1}'
    s += f'\n{"-"*20}\nStandard Racing Rules of Sailing codes:\n{s2}'
    return s


# SheetSpec contains columns in a Race Sheet.
# These are in order they will appear in a sample sheet.
# Each ColumnSpec() has a matching matrix of examples, rows=races, cols=competitors.
RACE = SheetSpec(
    name="Race",  # Note in reality "Race 1", "Race 2" etc.
    pattern=re.compile(r"^(Race\s+)[0-9]+$", re.I),
    freeze_panes_corner="A2",    # For template.  Typical is ws.freeze_panes = "A2"
    n_sample_sheet_repeats=7,   # Create sheets "Race 1", "Race 2" etc. Must match len(examples) below.
    generate_samples_from_columns=True,
    columns={
        Col.RACE_NAME: InputColumnSpec(
            name=Col.RACE_NAME,
            pattern=re.compile(r"^Race\s*(N|A).*", re.I),
            is_column_required=False,
            create_missing_col_fn=lambda df: df.assign(
                **{Col.RACE_NAME: pd.Series(pd.NA, index=df.index, dtype="string",)}),
            column_width=7,
            help_text=
            f"{sample_sheet_one_value_help}"
            "Optional name/abbreviation/date to further identify this race in printouts, e.g. CC1, PS2, MT1/3.\n"
            "Keep it short!",
            examples=[
                ["Day 1/1", None, None, None, None, None, None, None,],
                ["Day 1/2", None, None, None, None, None, None, None,],
                ["Day 1/3", None, None, None, None, None, None, None,],
                ["Day 2/1", None, None, None, None, None, None, None,],
                ["Day 3/1", None, None, None, None, None, None, None,],
                ["Day 3/2", None, None, None, None, None, None, None,],
                ["Day 3/3", None, None, None, None, None, None, None,],
            ],
        ),
        Col.START_DATE: InputColumnSpec(
            name=Col.START_DATE, # "Start Date",
            pattern=re.compile(r"^(Start\s+Date).*", re.I),
            normalise_data_fn=Normalisation.excel_date_value,
            cell_number_format="YYYY-MM-DD",
            column_width=11,
            help_text=f"{sample_sheet_one_value_help}"
            "Date in any accepted Excel Date format, e.g. DD/MM/YYYY.\n"
            "Safest is always a year-first International format: YYYY-MM-DD.",
            examples=[
                [edv("31/01/2027"), None, None, None, None, None, None, None,],
                [edv("01/02/2027"), None, None, None, None, None, None, None,],
                [edv("02/02/2027"), None, None, None, None, None, None, None,],
                [edv("03/02/2027"), None, None, None, None, None, None, None,],
                [edv("04/02/2027"), None, None, None, None, None, None, None,],
                [edv("05/02/2027"), None, None, None, None, None, None, None,],
                [edv("06/02/2027"), None, None, None, None, None, None, None,],
            ],
        ),
        Col.TIME_START_HMS: InputColumnSpec(
            name=Col.TIME_START_HMS, # "Start Time",
            pattern=re.compile(r"^(Start\s+Time).*", re.I),
            normalise_data_fn=Normalisation.excel_time_value,
            cell_number_format="hh:mm:ss",
            help_text=f"{sample_sheet_one_value_help}"
            "Time in any accepted Excel Time format, e.g. HH:MM:SS (or fraction of a day).",
            examples=[
                [td("12:00:00"), None, None, None, None, None, None, None,],
                [td("12:00:00"), None, None, None, None, None, None, None,],
                [td("12:05:00"), None, None, None, None, None, None, None,],
                [td("12:05:00"), None, None, None, None, None, None, None,],
                [td("12:05:00"), None, None, None, None, None, None, None,],
                [td("12:05:00"), None, None, None, None, None, None, None,],
                [td("12:05:00"), None, None, None, None, None, None, None,],
            ],
        ),
        Col.IGNORE: InputColumnSpec(
            name=Col.IGNORE,
            pattern=re.compile(r"^Ignore.*", re.I),
            normalise_data_fn=Normalisation.yes_no_value,
            column_width=8,
            is_column_required=False,
            create_missing_col_fn=lambda df: df.assign(
                **{Col.IGNORE: pd.Series("No", index=df.index, dtype="string",)}),
            help_text=(
            "Optional column to optionally ignore a race data entry.\n"
            "This enables you to temporarily ignore rather than delete a suspect result "
            "(that may be a recording error) and still keep it for discussion.\n\n"
            "Permitted Values:\nYes OR No.\n"
            "To switch this column off start its heading with \"#\". "
            "You can safely delete this column if you don't need it."),
            examples=[
                ["No", "No", "No", "No", "No", "No", "No", "No",],
                ["No", "No", "No", "No", "No", "No", "No", "No",],
                ["No", "No", "No", "No", "No", "No", "No", "No",],
                ["No", "No", "No", "No", "No", "No", "No", "No",],
                ["No", "No", "No", "No", "No", "No", "No", "No",],
                ["No", "No", "No", "No", "No", "No", "No", "No",],
                ["No", "No", "No", "No", "No", "No", "No", "No",],
            ],
        ),
        Col.HANDICAP_EXCLUDE: InputColumnSpec(
            name=Col.HANDICAP_EXCLUDE,
            pattern=re.compile(r"^(Handicap|Hcp)\s*Exclu.*", re.I),
            normalise_data_fn=Normalisation.handicap_exclude_value,
            column_width=10,
            is_column_required=False,
            create_missing_col_fn=lambda df: df.assign(
                **{Col.HANDICAP_EXCLUDE: pd.Series("No", index=df.index, dtype="string",)}),
            help_text=(
            "Optional column to leave an unrepresentative result out of the handicap calculations, "
            "e.g. after gear failure or stopping to help another boat.\n\n"
            "The boat keeps its place and points for this race, but the result isn't used in the "
            "race's reference time and the boat's handicap doesn't change.\n"
            "A Handicap Establishment Race (HER) still scores maximum points, "
            "and still counts as one of the boat's HERs.\n"
            f"Give the reason in the \"{Col.COMMENT}\" column.\n"
            "Decide before publishing the next race: this affects every boat's later handicaps.\n\n"
            "Permitted Values:\nYes OR No OR Check.\n"
            "Check: the program tells you whether the result is unusual for this boat. "
            "The result counts as normal until you enter Yes.\n"
            "To switch this column off start its heading with \"#\". "
            "You can safely delete this column if you don't need it."),
            examples=[
                ["No", "No", "No", "No", "No", "No", "No", "No",],
                ["No", "No", "No", "No", "No", "No", "No", "No",],
                ["No", "No", "No", "No", "No", "No", "No", "No",],
                ["No", "No", "No", "No", "No", "No", "No", "No",],
                ["No", "No", "No", "No", "No", "No", "No", "No",],
                ["No", "No", "No", "No", "No", "No", "No", "No",],
                ["No", "No", "No", "No", "No", "No", "No", "No",],
            ],
        ),
        Col.BOAT_NO: InputColumnSpec(
            name=Col.BOAT_NO,
            pattern=re.compile(r"^(Sail\s*No|Sail\s*Number|Number).*", re.I),
            normalise_data_fn=Normalisation.boat_no,
            help_text=(
            "Sail, Hull or Bow Number, or a combination of those.\n"
            f"Can be anything BUT it must match one of the values in the \"{Col.ALIASES}\" "
            "column in the Competitors sheet for this competitor!"),
            examples=[
                ["IRL 1982", "AUS 98765", "5678", "UK 2000", "1234", "USA 1984", "AUS 1885", "2872",],
                ["IRL 1982", "AUS 98765", "UK 2000", "1234", "5678", "2872", "AUS 1885", "USA 1984",],
                ["AUS 98765", "IRL 1982", "5678", "UK 2000", "AUS 1885", "1234", "2872", "USA 1984",],
                ["IRL 1982", "5678", "UK 2000", "AUS 98765", "AUS 1885", "2872", "1234", "USA 1984",],
                ["5678", "IRL 1982", "AUS 98765", "UK 2000", "AUS 1885", "1234", "2872", "USA 1984",],
                ["IRL 1982", "5678", "UK 2000", "AUS 98765", "AUS 1885", "2872", "USA 1984", "1234",],
                ["5678", "AUS 98765", "IRL 1982", "UK 2000", "AUS 1885", "2872", "1234", "USA 1984",],
                      ],
        ),
        Col.TIME_FINISH_HMS: InputColumnSpec(
        name=Col.TIME_FINISH_HMS, # "Finish Time",
            pattern=re.compile(r"^(Fin|Finish)\s*(T|Time).*", re.I),
            normalise_data_fn=Normalisation.finish_or_elapsed_time_value,
            is_column_required=False,
            cell_number_format="hh:mm:ss",
            column_width=9,
            help_text=
            ("Finish times in any accepted Excel Time format, e.g. HH:MM:SS\n\n"
             f"Have an entry in this column OR in \"{Col.TIME_ELAPSED_HMS}\" but not in both!"
             ),
            examples=[
                [td("13:33:02"), td("13:34:07"), td("13:38:37"), td("13:38:53"), td("13:40:43"), td("13:45:43"), td("13:46:54"), td("13:47:16"),],
                [None, None, None, None, None, None, None, None,],
                [td("13:36:02"), td("13:42:36"), td("13:43:02"), td("13:44:28"), td("13:47:25"), td("13:52:12"), td("13:52:53"), td("13:55:21"),],
                [td("13:38:18"), td("13:39:54"), td("13:40:10"), td("13:41:30"), td("13:48:05"), td("13:48:33"), td("13:49:37"), td("13:51:01"),],
                [td("13:39:16"), td("13:41:47"), td("13:41:54"), td("13:43:38"), td("13:48:24"), td("13:51:58"), td("13:52:00"), td("13:54:25"),],
                [td("13:38:00"), td("13:39:32"), td("13:39:51"), td("13:43:02"), td("13:46:41"), td("13:48:12"), td("13:50:40"), td("13:51:13"),],
                [td("13:40:23"), td("13:40:34"), td("13:42:18"), td("13:44:09"), td("13:44:21"), td("13:52:33"), td("13:54:23"), td("13:55:00"),],
            ],
        ),
        Col.TIME_ELAPSED_HMS: InputColumnSpec(
            name=Col.TIME_ELAPSED_HMS, # "Elapsed Time",
            pattern=re.compile(r"^(Elapsed).*", re.I),
            normalise_data_fn=Normalisation.finish_or_elapsed_time_value,
            # validate_data_fn=Validator.finish_or_elapsed_time_value, # FIXME: TEST REMOVAL 2026-10-07 10:46
            is_column_required=False,
            cell_number_format="hh:mm:ss",
            column_width=8,
            help_text=
            ("Elapsed times in any accepted Excel Time format, e.g. HH:MM:SS\n\n"
             f"Have an entry in this column OR in \"{Col.TIME_FINISH_HMS}\" but not in both!"
             ),
            examples=[
                [None, None, None, None, None, None, None, None,],
                [td("01:33:17"), td("01:34:19"), td("01:35:09"), td("01:39:26"), td("01:41:02"), td("01:43:32"), td("01:44:14"), td("01:46:00"),],
                [None, None, None, None, None, None, None, None,],
                [None, None, None, None, None, None, None, None,],
                [None, None, None, None, None, None, None, None,],
                [None, None, None, None, None, None, None, None,],
                [None, None, None, None, None, None, None, None,],
            ],
        ),
        Col.SCORING_CODE: InputColumnSpec(
            name=Col.SCORING_CODE,
            pattern=re.compile(r"^(Scoring|Fin|Finish)\s*(C).*", re.I),
            normalise_data_fn=Normalisation.scoring_code,
            #validate_data_fn=Validator.scoring_code, # Validate done elsewhere!
            is_column_required=True,
            column_width=7,
            help_text=
            (
            f"Optional Scoring (finish) Codes {Code.DID_NOT_FINISH.value}, {Code.DID_NOT_COMPETE.value} etc.\n\n"
             f'Valid Scoring Codes are:{sailing_codes_short_help_str()}.\n'
             f"\nNote: Codes {SCORING_PENALTY_CODES} require an entry in \"{Col.SCORING_ADJUSTMENT.value}\"."
             ),
            examples=[
                ["", "", Code.DISQUALIFIED, "", "", Code.REDRESS, "", "",],
                [Code.SCORING_PENALTY, "", "", "", Code.DISQUALIFIED, "", "", "",],
                ["", "", "", "", "", "", "", "",],
                ["", "", "", "", "", "", "", "",],
                ["", "", "", "", "", "", "", "",],
                ["", "", "", "", "", "", "", "",],
                ["", "", "", "", "", "", "", "",],
            ],
        ),
        Col.SCORING_ADJUSTMENT: InputColumnSpec(
            name=Col.SCORING_ADJUSTMENT,
            pattern=re.compile(r"^Scoring\s*(P.*|A.*)", re.I),
            is_column_required=True,
            column_width=10,
            help_text=
            (
            f"Optional scoring adjustment.\n"
            f"\n{BULLET} Value is ADDED to a competitor's score when \"{Col.SCORING_CODE}\" is one of {SCORING_PENALTY_CODES}.\n"
            f"e.g. {Code.Z_FLAG_PENALTY} is a Z Flag Penalty usually equal to 20% of DNF score (RRS 44.3c).\n"
            f"e.g. {Code.SCORING_PENALTY} for failing to Sign On or Off according to Sailing Instructions.\n"
            f"e.g. {Code.REDRESS}. For redress, set an appropriate NEGATIVE correction here (e.g. -4.5 to achieve average points).\n"
            f"\n{BULLET} Value is directly USED as a competitor's race score when \"{Col.SCORING_CODE}\" = {Code.POINTS_ALLOCATED}, "
            "e.g. to allocate average points to a competitor.\n"
            "\nPermitted Values:\n"
            "Leave Blank for no adjustment\n OR an appropriate positive Penalty or PTS value, e.g. 5.2\n OR an appropriate negative Redress value, e.g. -3.5"
             ),
            examples=[
                [None, None, None, None, None, -1.5, None, None,],
                [2, None, None, None, None, None, None, None,],
                [None, None, None, None, None, None, None, None,],
                [None, None, None, None, None, None, None, None,],
                [None, None, None, None, None, None, None, None,],
                [None, None, None, None, None, None, None, None,],
                [None, None, None, None, None, None, None, None,],
            ],
        ),
        Col.COMMENT: InputColumnSpec(
            name=Col.COMMENT,
            pattern=re.compile(r"^(Comment|Note).*", re.I),
            # Keep this column narrow; wide columns causes Excel to scroll column 1
            # off-screen when the cursor moves into it!..
            column_width=20,
            is_column_required=False,
            help_text="Optional comments can be added here.\n\n"
            "Permitted Values:\nAnything you like!",
            examples=[
                ["",
                 "This boat ran aground for 5 minutes.",
                 "Broke rule 42.",
                 "",
                 "",
                 "Rescue boat accidentally interfered.  Redress given.",
                 "",
                 "",
                 ],
                ["Failed to sign off. Points penalty in accordance with SIs.",
                 "",
                 "",
                 "",
                 "",
                 "",
                 # "[See next Race sheet for instructions on quickly creating more races.]",
                 "",
                 "",
                 ],
                ["",
                 "",
                 "To create a new Race sheet copy an existing one: ",
                 "  Right click on the sheet name and select \"Move or Copy Sheet\". ",
                 "  Double click on the sheet name to rename it to the next race number, e.g. \"Race 4\".",
                 "  Click and hold the sheet name to drag the sheet into the correct race order.",
                 "",
                 "",
                 ],
                ["", "", "", "", "", "", "", "",],
                ["", "", "", "", "", "", "", "",],
                ["", "", "", "", "", "", "", "",],
                ["", "", "", "", "", "", "", "",],
            ],
        ),
    })   # yapf: disable
