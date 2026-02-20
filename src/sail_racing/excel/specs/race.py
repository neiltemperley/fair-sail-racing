"""Schema Only for one a Race sheet of "Race 1", "Race 2" etc."""
import re

from ...placing.code_specs import (RRS_CODE_SPECS, USER_CODE_SPECS,
                                   SCORING_PENALTY_CODES, scoring_codes,
                                   scoring_codes_short_help)
from ...columns.canonical import Col
from ..normalise import Normalise
from ..validation import Validator
from .base import ColumnSpec, SheetSpec

td = Normalise.excel_time_to_timedelta  # method alias
edv = Normalise.excel_date_value  # method alias
# ##############################################################

nfc = "\n".join(scoring_codes(is_RRS_only=False))


def sailing_codes_short_help_str():
    """Returns a complete help string.
    :returns: 
    """
    s1 = "\n".join(scoring_codes_short_help(USER_CODE_SPECS))
    s2 = "\n".join(scoring_codes_short_help(RRS_CODE_SPECS))
    return f'\n{"-"*20}\nExtras:\n{s1}\n{"-"*20}\nStandard RRS:\n{s2}'

RACE = SheetSpec(
    name="Race",  # Note in reality "Race 1", "Race 2" etc.
    pattern=re.compile(r"^(Race\s+)[0-9]+$", re.I),
    freeze_panes_corner="A2",    # For template.  Typical is ws.freeze_panes = "A2"
    n_sample_sheet_repeats=2,   # Create sheets "Race 1", "Race 2" etc. Must match len(examples) below.
    generate_samples_from_columns=True,
    columns={
        Col.RACE_NAME: ColumnSpec(
            name=Col.RACE_NAME,
            pattern=re.compile(r"^Race\s*(N|A).*", re.I),
            # normalise_data_fn=Normalise.sail_no,
            is_required=False,
            help=
            "Optional name/abbreviation to further identify this race in printouts, e.g. CC1, PS2.\n"
            "Keep it short!",
            examples=[["CC1",],
                      ["CC2",],
                      ],
        ),
        Col.SAIL_NO: ColumnSpec(
            name=Col.SAIL_NO,
            pattern=re.compile(r"^(Sail\s*No|Sail\s*Number|Number).*", re.I),
            normalise_data_fn=Normalise.sail_no,
            help=
            "Sail Number. Can be anything BUT...\nMust match Sail Number in Competitors sheet!",
            examples=[["AUS 1885", "1234", "5678", "AUS 98765", "2872",],
                      ["AUS 1885", "5678", "AUS 98765", "1234", "2872",],
                      ],
        ),
        Col.START_DATE: ColumnSpec(
            name=Col.START_DATE, # "Start Date",
            pattern=re.compile(r"^(Start\s+Date).*", re.I),
            normalise_data_fn=Normalise.excel_date_value,
            cell_number_format="YYYY-MM-DD",
            column_width=12,
            help="Date in any accepted Excel Date format, e.g. dd/mm/yyyy.",
            examples=[
                [edv("30/01/2027"), None, None, None, None,],
                [edv("31/01/2027"), None, None, None, None,],
            ],
        ),
        Col.START_TIME: ColumnSpec(
            name=Col.START_TIME, # "Start Time",
            pattern=re.compile(r"^(Start\s+Time).*", re.I),
            normalise_data_fn=Normalise.excel_time_value,
            cell_number_format="hh:mm:ss",
            column_width=12,
            help=
            "Time in any accepted Excel Time format, e.g. HH:MM:SS (or fraction of a day).",
            examples=[
                [td("13:10:00"), "", "", "", "",],
                [td("12:15:00"), None, None, None, None,],
            ],
        ),
        Col.FINISH_TIME: ColumnSpec(
        name=Col.FINISH_TIME, # "Finish Time",
            pattern=re.compile(r"^(Fin|Finish)\s*(T|Time).*", re.I),
            normalise_data_fn=Normalise.finish_or_elapsed_time_value,
            validate_data_fn=Validator.finish_or_elapsed_time_value,
            is_required=False,
            cell_number_format="hh:mm:ss",
            column_width=12,
            help=
            ("Finish time in any accepted Excel Time format, e.g. HH:MM:SS\n\n"
             f"Have an entry in this column OR in \"{Col.ELAPSED_TIME}\" but not in both!\n"
             ),
            examples=[
                [None, None, None, None, None,],
                [None, None, None, None, None,],
            ],
        ),
        Col.ELAPSED_TIME: ColumnSpec(
            name=Col.ELAPSED_TIME, # "Elapsed Time",
            pattern=re.compile(r"^(Elapsed).*", re.I),
            normalise_data_fn=Normalise.finish_or_elapsed_time_value,
            validate_data_fn=Validator.finish_or_elapsed_time_value,
            is_required=False,
            cell_number_format="hh:mm:ss",
            column_width=12,
            help=
            ("Elapsed time in any accepted Excel Time format, e.g. HH:MM:SS\n\n"
             "Have an entry in this column OR in \"Finish Time\" but not in both!\n"
             ),
            examples=[
                [td("00:45:00"), td("00:45:30"), td("00:46:00"), td("00:46:25"), td("00:46:30"),],
                [td("00:40:00"), td("00:40:00"), td("00:41:00"), td("00:41:30"), "",],
            ],
        ),
        Col.SCORING_CODE: ColumnSpec(
            name=Col.SCORING_CODE,
            pattern=re.compile(r"^(Scoring|Fin|Finish)\s*(C).*", re.I),
            normalise_data_fn=Normalise.scoring_code,
            #validate_data_fn=Validator.scoring_code, # Validate done elsewhere!
            is_required=True,
            column_width=12,
            help=
            (
            "Scoring (finish) Code DNF, DNC etc.\n\n"
             f'Scoring Codes are:\n{sailing_codes_short_help_str()}.\n'
             f"\nNote: Codes {SCORING_PENALTY_CODES} require an entry in \"{Col.SCORING_PENALTY_OR_REDRESS.value}\"."
             ),
            examples=[
                ["", "", "DSQ", "RDG", "",],
                ["SCP", "", "", "", "DSQ",],
            ],
        ),
        Col.SCORING_PENALTY_OR_REDRESS: ColumnSpec(
            name=Col.SCORING_PENALTY_OR_REDRESS,
            pattern=re.compile(r"^(Scoring)\s*(P).*", re.I),
            #normalise_data_fn=Normalise.scoring_code,
            #validate_data_fn=Validator.scoring_code,
            #is_required=True,
            column_width=12,
            help=
            (
            f"Additional Scoring Penalty or Redress added to a competitor's score when \"{Col.SCORING_CODE.value}\" is one of {SCORING_PENALTY_CODES}.\n"
            "e.g. ZFP = Z Flag Penalty of 20% of DNF score (RRS 44.3c).\n"
            "e.g. SCP for failing to Sign On or Off according to Sailing Instructions.\n"
            "e.g. RDG: For redress set appropriate correction here (e.g. -4.5 to achieve average points).\n"
            "\nPermitted Values:\n"
            "Leave Blank for no scoring penalty OR a penalty value (e.g. 5.2) OR appropriate redress value (e.g. -3.5).\n"
             ),
            examples=[
                ["", "", "", "-2.5", "",],
                ["3", "", "", "",    "",],
            ],
        ),
        Col.COMMENT: ColumnSpec(
            name=Col.COMMENT,
            pattern=re.compile(r"^(Comment|Note).*", re.I),
            column_width=70,
            is_required=False,
            help="Optional comment can be added here.",
            examples=[
                ["",
                 "e.g. This boat ran aground for 5 minutes.",
                 "e.g. Broke rule 42.",
                 "e.g. Rescue boat accidentally interfered.  Redress given.",
                 "See next Race sheet for instructions on quickly creating more races.",
                 ],
                ["Failed to sign off. Three point penalty in accordance with SIs.",
                 "To create a new Race sheet copy an existing one: ",
                 " Right click on the sheet name and select \"Move or Copy Sheet\". ",
                 " Double click on the sheet name to rename it to the next race number, e.g. \"Race 3\".",
                 " Click and hold the sheet name to drag the sheet into the right race order.",
                 ],
            ],
        ),
    })   # yapf: disable
