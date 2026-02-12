"""Schema Only for one a Race sheet of "Race 1", "Race 2" etc."""
import re

from sail_racing.excel.validation import Validator
from ...code_specs import scoring_codes
from ..normalise import Normalise
from .base import ColumnSpec, SheetSpec
from ...columns.canonical import Col

td = Normalise.excel_time_to_timedelta  # method alias
edv = Normalise.excel_date_value  # method alias
# ##############################################################

nfc = "\n".join(scoring_codes(is_RRS_only=False))

RACE = SheetSpec(
    name="Race",  # Note in reality "Race 1", "Race 2" etc.
    pattern=re.compile(r"^(Race\s+)[0-9]+$", re.I),
    freeze_panes_corner="A2",    # For template.  Typical is ws.freeze_panes = "A2"
    n_sample_sheet_repeats=2,   # Create sheets "Race 1", "Race 2" etc. Must match len(examples) below.
    generate_samples_from_columns=True,
    columns=[
        ColumnSpec(
            name=Col.SAIL_NO.value, # "Sail No",
            pattern=re.compile(r"^(Sail\s*No|Sail\s*Number|Number).*", re.I),
            dtype=str,
            normalise_data_fn=Normalise.sail_no,
            help=
            "Sail Number. Can be anything BUT...\nMust match Sail Number in Competitors sheet!",
            examples=[["AUS 1885", "1234", "5678", "AUS 98765", "2872",],
                      ["AUS 1885", "5678", "AUS 98765", "1234", "2872",],
                      ],
        ),
        ColumnSpec(
            name=Col.START_DATE.value, # "Start Date",
            pattern=re.compile(r"^(Start\s+Date).*", re.I),
            dtype=object,
            normalise_data_fn=Normalise.excel_date_value,
            cell_number_format="YYYY-MM-DD",
            column_width=12,
            help="Date in any accepted Excel Date format, e.g. dd/mm/yyyy.",
            examples=[
                [edv("30/01/2027"), None, None, None, None,],
                [edv("31/01/2027"), None, None, None, None,],
            ],
        ),
        ColumnSpec(
            name=Col.START_TIME.value, # "Start Time",
            pattern=re.compile(r"^(Start\s+Time).*", re.I),
            dtype=object,
            normalise_data_fn=Normalise.excel_time_value,
            cell_number_format="hh:mm:ss",
            column_width=12,
            help=
            "Time in any accepted Excel Time format, e.g. hh:mm:ss (or fraction of a day).",
            examples=[
                [td("13:10:00"), "", "", "", "",],
                [td("12:15:00"), None, None, None, None,],
            ],
        ),
        ColumnSpec(
            name=Col.FINISH_TIME.value, # "Finish Time",
            pattern=re.compile(r"^(Fin|Finish)\s*(T|Time).*", re.I),
            dtype=object,
            normalise_data_fn=Normalise.finish_or_elapsed_time_value,
            validate_data_fn=Validator.finish_or_elapsed_time_value,
            is_required=False,
            cell_number_format="hh:mm:ss",
            column_width=12,
            help=
            ("Finish time in any accepted Excel Time format, e.g. HH:MM:SS\n\n"
             "Have an entry in this column OR in \"Elapsed Time\" but not in both!\n"
             ),
            examples=[
                [None, None, None, None, None,],
                [None, None, None, None, None,],
            ],
        ),
        ColumnSpec(
            name=Col.ELAPSED_TIME.value, # "Elapsed Time",
            pattern=re.compile(r"^(Elapsed).*", re.I),
            dtype=object,  # "Float64",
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
                [td("00:45:00"), td("00:45:30"), td("00:46:00"), "", td("00:46:30"),],
                [td("00:40:00"), td("00:40:00"), td("00:41:00"), td("00:41:30"), "",],
            ],
        ),
        ColumnSpec(
            name=Col.FINISH_CODE.value, # "Finish Code",
            pattern=re.compile(r"^(Fin|Finish)\s*(C).*", re.I),
            dtype="string",
            normalise_data_fn=Normalise.scoring_code,
            validate_data_fn=Validator.scoring_code,
            is_required=True,
            column_width=12,
            help=
            (
            "Scoring (finish) Code DNF, DNC etc.\n\n"
            "If relevant include \"Unsigned\" to indicate Missing Sign On or Sign Off\n"
            "e.g. \"Unsigned, RET\"\n\n"
             f'Scoring Codes are:\n{nfc}'
             ),
            examples=[
                ["",         "", "", "DSQ", "",],
                ["Unsigned", "", "", "",    "DSQ",],
            ],
        ),
        ColumnSpec(
            name=Col.COMMENT.value, # "Comment",
            pattern=re.compile(r"^(Comment|Note).*", re.I),
            column_width=70,
            dtype="string",
            is_required=False,
            help="Optional comment can be added here.",
            examples=[
                ["",
                 "e.g. This boat ran aground and finished well behind.",
                 "",
                 "",
                 "See next Race sheet for instructions on quickly creating more races.",
                 ],
                ["To create a new Race sheet copy an existing one: ",
                 " Right click on the sheet name and select \"Move or Copy Sheet\". ",
                 " Double click on the sheet name to rename it to the next race number, e.g. \"Race 3\".",
                 " Click and hold the sheet name to drag the sheet into the right race order.",
                 "",
                 ],
            ],
        ),
    ])   # yapf: disable
