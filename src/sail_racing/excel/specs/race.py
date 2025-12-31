"""Schema Only for one a Race sheet of "Race 1", "Race 2" etc."""
import re

from sail_racing.excel.validation import Validator

from .base import ColumnSpec, SheetSpec
from ..normalise import Normalise

RACE = SheetSpec(
    name="Race",  # Note in reality "Race 1", "Race 2" etc.
    pattern=re.compile(r"^(Race\s+)[0-9]+$", re.I),
    columns=[
        ColumnSpec(
            name="Sail No",
            pattern=re.compile(r"^(Sail\s*No|Sail\s*Number|Number).*", re.I),
            dtype=str,
            help="Sail number.  Must be unique to this boat.",
            example="Aus 2872 OR 2872",
            normalise_data_fn=Normalise.sail_no,
        ),
        ColumnSpec(
            name="Start Date",
            pattern=re.compile(r"^(Start\s+Date).*", re.I),
            dtype=object,
            help="Date in any accepted Excel Date format, e.g. dd/mm/yyyy.",
            example="2027-02-30",
            normalise_data_fn=Normalise.excel_date_value,
        ),
        ColumnSpec(
            name="Start Time",
            pattern=re.compile(r"^(Start\s+Time).*", re.I),
            dtype=object,
            help=
            "Time in any accepted Excel Time format, e.g. hh:mm:ss (or fraction of a day).",
            example="13:10:00",
            normalise_data_fn=Normalise.excel_time_value,
        ),
        ColumnSpec(
            name="Finish Time",
            pattern=re.compile(r"^(Finish).*", re.I),
            dtype=object,
            help=
            ("Finish time in any accepted Excel Time format OR a code DNF, DNC, DSQ etc.\n"
             "Have an entry in this column OR in \"Elapsed Time\" but not both."
             ),
            example="DNC",
            normalise_data_fn=Normalise.finish_or_elapsed_time_value,
            validate_data_fn=Validator.finish_or_elapsed_time_value,
        ),
        ColumnSpec(
            name="Elapsed Time",
            pattern=re.compile(r"^(Elapsed).*", re.I),
            dtype=object,  # "Float64",
            help=
            ("Elapsed time in any accepted Excel Time format OR a code DNF, DNC, DSQ etc.\n"
             "Have an entry in this column OR in \"Finish Time\" but not both."
             ),
            example="DSQ",
            normalise_data_fn=Normalise.finish_or_elapsed_time_value,
            validate_data_fn=Validator.finish_or_elapsed_time_value,
        ),
    ])
