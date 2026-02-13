"""Schema Only"""
import re
from ...columns.canonical import Col

from ..normalise import Normalise
from ..validators.confidence import handicap_confidence
from .base import ColumnSpec, SheetSpec

# ##############################################################

COMPETITORS = SheetSpec(
    name="Competitors",
    pattern=re.compile(r"^Competitor.*", re.I),
    freeze_panes_corner="A2",   # For template.  Typical is ws.freeze_panes = "A2"
    help="List of all competitors. May include boats not registered for competing in this event which can be useful.",
    generate_samples_from_columns=True,
    columns={
        Col.SAIL_NO: ColumnSpec(
            name=Col.SAIL_NO,
            pattern=re.compile(r"^(Sail\s*No|Sail\s*Number|Number|ID)", re.I),
            dtype="string",
            help="Sail number.  Must be unique to this boat.",
            examples=["2872", "AUS 1885", "1234", "5678", "AUS 98765"],
            normalise_data_fn=Normalise.sail_no,
        ),
        Col.BOAT_NAME: ColumnSpec(
            name=Col.BOAT_NAME,
            pattern=re.compile(r"^(Boat|Name).*", re.I),
            dtype=str,
            help="Name of the boat.",
            examples=[
                "Victory", "Mars", "Conquerer", "Slowly Doesit", "Downside Up"
            ],
        ),
        Col.HELM: ColumnSpec(
            name=Col.HELM,
            pattern=re.compile(r"^(Helm|Skipper).*", re.I),
            dtype=str,
            help="Skipper or helm's full name.",
            examples=[
                "Horatio Nelson", "George Duff", "Israel Pellew", "Hedy Lamar", "Yahoo Serious"
            ],
        ),
        Col.CREW: ColumnSpec(
            name=Col.CREW,
            pattern=re.compile(r"^(Crew).*", re.I),
            dtype=str,
            help="Crew's full name.",
            examples=[
                "Tom Hardy", "William Hennah", "John Tancock", "Frank Lamar", "Charles Chaplin"
            ],
        ),
        Col.CLUB: ColumnSpec(
            name=Col.CLUB,
            pattern=re.compile(r"^(Club).*", re.I),
            dtype=str,
            help="Boat's club's full name with Sailing Club abbreviated to SC.",
            examples=[
                "Stormy Bay SC", "Quiet Bay SC", "Dumpy Waves SC", "Choppy Seas SC", "Balmy Waters SC"
            ],
        ),
        Col.PRE_SERIES_HANDICAP: ColumnSpec(
            name=Col.PRE_SERIES_HANDICAP,
            pattern=re.compile(r"^(Pre-Series\s+Handicap)", re.I),
            dtype="Float64",
            column_width=10,  # Excel template
            cell_number_format="0.000",  # Excel template
            help="Performance handicap.\n\n"
            "Ideally all boats should be scaled to the same reference such that the \n\"Class Average Boat\" = 1.000\n\n"
            "Values typically range between 1.100 (world champ) to 0.950 (entry level).",
            examples=[1.060, 1.020, 1.00, 0.955, 1.00],
        ),
        Col.PRE_SERIES_HANDICAP_CONFIDENCE: ColumnSpec(
            name=Col.PRE_SERIES_HANDICAP_CONFIDENCE,
            pattern=re.compile(r"^(Pre-Series\s+Handicap\s+Confidence)", re.I),
            column_width=10,
            dtype=
            "string",
            is_required=True,
            help=
            f"Confidence level in \"{Col.PRE_SERIES_HANDICAP}\" of (which might be an estimate).\n\n"
            "Permitted Values:\nHigh\nMedium\nLow\nZero\n\n"
            "Confidence Meanings:\nHigh = 100%\nMedium = 50%\nLow = 33%\nZero = 0%\n\n"  #
            f"Use Zero when a \"{Col.PRE_SERIES_HANDICAP}\" is not known, e.g. strangers.\n"
            f"When Zero the \"{Col.PRE_SERIES_HANDICAP}\" is ignored!"#
            ,
            examples=["High", "Low", "Zero", "Medium", "Zero"],
            normalise_data_fn=handicap_confidence,
        ),
        Col.REGISTERED: ColumnSpec(
            name=Col.REGISTERED,
            pattern=re.compile(r"^(Register|Include).*", re.I),
            column_width=10,
            dtype="string",
            is_required=True,
            help=
            "Whether this competitor was registered for this event.\n"
            "Unregistered competitor's results are ignored when scoring.\n"
            "Yes OR No.",
            examples=["Yes", "No", "Yes", "Yes", "Yes"],
            normalise_data_fn=Normalise.yes_no_value,
        ),
        # "Member": ColumnSpec(
        #     name="Member",
        #     pattern=re.compile(r"^(Member).*", re.I),
        #     column_width=10,
        #     dtype="string",
        #     is_required=False,
        #     help=
        #     "DEPRECATED! Whether this boat is a member of the organising body instead of a visitor.\nYes OR No.",
        #     examples=["Yes", "Yes", "Yes", "No", "Yes"],
        #     normalise_data_fn=Normalise.yes_no_value,
        # ),
        Col.COMMENT: ColumnSpec(
            name=Col.COMMENT,
            pattern=re.compile(r"^(Comment).*", re.I),
            column_width=40,
            dtype="string",
            is_required=False,
            help="Optional comment can be added here.",
            examples=[
                "",
                "e.g. Member Slowly Doesit missed the entry deadline so is not included in the series!",
                "",
                "e.g. Not a member but a visitor to the event.",
                ""
            ],
        ),
    }) # yapf: disable
