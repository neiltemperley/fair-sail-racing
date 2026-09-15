"""Schema Only"""
import re

import pandas as pd
from fair_sail_racing.schema import Col, GroupType, Confidence

from ..normalise import Normalise
from .base import ColumnSpec, BULLET  # , sample_sheet_one_value_help
from .base import GroupColumnSpec, SheetSpec

# ##############################################################
confidence_values = (
    Confidence.HIGH.value,
    Confidence.MEDIUM.value,
    Confidence.LOW.value,
    Confidence.ZERO.value,
)

COMPETITORS = SheetSpec(
    name="Competitors",
    pattern=re.compile(r"^Competitor.*", re.I),
    freeze_panes_corner="A2",   # For template.  Typical is ws.freeze_panes = "A2"
    help_text="List of all competitors. May include boats not registered for competing in this event which can be useful.",
    generate_samples_from_columns=True,
    columns={
        Col.CLASS: ColumnSpec(
            name=Col.CLASS,
            pattern=re.compile(r"^(Class)", re.I),
            help_text="Class of boat.\n"
            "Must match class names in the \"Yardsticks\" sheet!\n"
            "Use N/A if all competing boats are the same class \n"
            "and yardsticks aren't of interest.",
            examples=["Tasar", "Tasar", "Corsair", "Tasar", "49er", "Corsair"],
        ),
        Col.SAIL_NO: ColumnSpec(
            name=Col.SAIL_NO,
            pattern=re.compile(r"^(Sail\s*No|Sail\s*Number|Number|ID)", re.I),
            help_text="Sail numbers.  This identifies this boat here and in race sheets.\n"
            f"Every boat must have a unique \"{Col.SAIL_NO}\".\n"
            f"Must match value used in Race Sheets!\n"
            f'If two boats shave the same "{Col.SAIL_NO}" add an "a" (for example) to one.\n'
            ,
            examples=["2872", "AUS 1885", "1234", "5678", "AUS 98765", "IRL 1982"],
            normalise_data_fn=Normalise.sail_no,
        ),
        Col.BOAT_NAME: ColumnSpec(
            name=Col.BOAT_NAME,
            pattern=re.compile(r"^(Boat|Name).*", re.I),
            help_text="Name of the boat.",
            examples=[
                "Victory", "Mars", "Conquerer", "Slowly Doesit", "Downside Up", "You Too"
            ],
        ),
        Col.HELM: ColumnSpec(
            name=Col.HELM,
            pattern=re.compile(r"^(Helm|Skipper).*", re.I),
            help_text="Skipper or helm's full name.",
            examples=[
                "Horatio Nelson", "George Duff", "Israel Pellew", "Hedy Lamar", "Yahoo Serious", "Bono"
            ],
        ),
        Col.CREW: ColumnSpec(
            name=Col.CREW,
            pattern=re.compile(r"^(Crew).*", re.I),
            is_column_required=False,
            create_col_fn=lambda df: df.assign(
                **{Col.CREW: pd.Series(pd.NA, index=df.index, dtype="string",)}),
            help_text="Crew's full name(s).",
            examples=[
                "Tom Hardy", "William Hennah", "John Tancock", "Frank Lamar", "Charles Chaplin", "Edge"
            ],
        ),
        Col.CLUB: ColumnSpec(
            name=Col.CLUB,
            pattern=re.compile(r"^(Club).*", re.I),
            is_column_required=False,
            create_col_fn=lambda df: df.assign(
                **{Col.CLUB: pd.Series(pd.NA, index=df.index, dtype="string",)}),
            help_text="Boat's club's name or abbreviation.",
            examples=[
                "Stormy Bay SC", "Quiet Bay SC", "Dumpy Waves SC", "Stormy Bay SC", "Balmy Waters SC", "Rocky Roll SC"
            ],
        ),
    Col.EXAMPLE_DIVISION_AGE: ColumnSpec(
            name=Col.EXAMPLE_DIVISION_AGE,
            pattern=re.compile(r"^(Division).*", re.I),
            column_width=14,
            is_column_required=False,
            create_col_fn=lambda df: df.assign(
                **{Col.EXAMPLE_DIVISION_AGE: pd.Series(pd.NA, index=df.index, dtype="string",)}),
            help_text="[Note: Any # in front of a column name, e.g. \"# Division: Age\", means it will be ignored.  Remove it to make an example active.]\n\n"
            "Optional column(s) to specify Division memberships begin with the name \"Division:\", e.g. \"Division: Age\", \"Division: Performance\".\n"
            "A Division is an additional competition grouping within the fleet, e.g. \"Age\".\n"
            "Each Division column contains unique category names that you choose.\n"
            "Additional scoring is done for category within each Division column.\n\n"
            "EXAMPLES:\n"
            f"{BULLET} Column name \"Divison: Age\". Categories: \"Grand Masters\", \"Masters\", \"Youth\" or \"N/A\"\n"
            f"{BULLET} Column name \"Divison: Helm\". Categories: \"Lady Helm\", \"N/A\" or \"\" (blank).\n"
            f"{BULLET} Column name \"Divison: Performance\". Categories: \"1\", \"2\".\n\n"
            "NOTE:\n"
            f"{BULLET} Use consistent category spelling because each unique value is a different category!\n"
            f"{BULLET} Leave entries blank or use \"N/A\" for Not Applicable.\n"
            f"{BULLET} You can create as many different Division columns, i.e. types of division, as you like!\n"
            ,
            examples=[
                "Apprentice",
                "Apprentice",
                "Masters",
                "N/A",
                "Masters",
                "",
            ],
        ),
    Col.EXAMPLE_TEAM: ColumnSpec(
            name=Col.EXAMPLE_TEAM,
            pattern=re.compile(r"^(Team).*", re.I),
            column_width=9,
            is_column_required=False,
            create_col_fn=lambda df: df.assign(
                **{Col.EXAMPLE_TEAM: pd.Series(pd.NA, index=df.index, dtype="string",)}),
            help_text="[Note: Any # in front of a column name, e.g. \"# Team\" means it will be ignored.  Remove it to make an example active.]\n\n"
            "Optional column to specify Team memberships.\n"
            "If present additional scoring is done by Team vs Team.\n"
            "A Team column contains unique team names that you choose, e.g.\n"
            "\"Red\", \"Blue\", \"Green\", \"N/A\" or \"\" (blank).\n\n"
            "NOTE:\n"
            f"{BULLET} Use consistent spelling because each unique value is a different team!\n"
            f"{BULLET} Leave entries blank or use \"N/A\" for a competitor not in a team.\n"
            f"{BULLET} Make numbers equal if you can. (The software will add dummy members to balance numbers but this is not ideal!)\n"
            ,
            examples=[
                "Red",
                "N/A",
                "Blue",
                "",
                "Red",
                "Blue",
            ],
        ),
        Col.HANDICAP_PRE_SERIES: ColumnSpec(
            name=Col.HANDICAP_PRE_SERIES,
            pattern=re.compile(r"^(Pre-Series\s+Handicap)", re.I),
            column_width=10,  # Excel template
            cell_number_format="0.000",  # Excel template
            help_text="Performance handicap.\n\n"
            "Ideally all boats should be scaled to the same reference such that the \n\"Class Average Boat\" = 1.000\n\n"
            "Values typically range between 1.100 (world champ) to 0.950 (entry level).",
            examples=[1.060, 1.020, 1.00, 0.955, 1.00, 1.05],
        ),
        # Col.HANDICAP_CONFIDENCE_PRE_SERIES: ColumnSpec(
        #     name=Col.HANDICAP_CONFIDENCE_PRE_SERIES,
        #     pattern=re.compile(r"^(Pre-Series\s+Handicap\s+Confidence)", re.I),
        #     column_width=10,
        #     is_column_required=True,
        #     help_text=
        #     f"Confidence level in \"{Col.HANDICAP_PRE_SERIES}\" of (which might be an estimate).\n\n"
        #     "Permitted Values:\nHigh\nMedium\nLow\nZero\n\n"
        #     "Confidence Meanings:\nHigh = 100%\nMedium = 50%\nLow = 33%\nZero = 0%\n\n"  #
        #     f"Use Zero when a \"{Col.HANDICAP_PRE_SERIES}\" is not known, e.g. strangers.\n"
        #     f"When Zero the \"{Col.HANDICAP_PRE_SERIES}\" is ignored!"#
        #     ,
        #     examples=["High", "Low", "Zero", "Medium", "Zero", "Low"],
        #     normalise_data_fn=Normalise.handicap_confidence,
        # ),
        Col.HANDICAP_CONFIDENCE_PRE_SERIES: ColumnSpec(
            name=Col.HANDICAP_CONFIDENCE_PRE_SERIES,
            pattern=re.compile(r"^(Pre-Series\s+Handicap\s+Confidence)", re.I),
            column_width=10,
            # value_range = ", ".join(confidence_values),
            value_range = confidence_values,
            help_text=
            f"Confidence level in \"{Col.HANDICAP_PRE_SERIES}\" of (which might be an estimate).\n\n"
            "Permitted Values:\n"
            f"{Confidence.HIGH}\n{Confidence.MEDIUM}\n{Confidence.LOW}\n{Confidence.ZERO}\n\n"
            f"Confidence Meanings:\n"
            f"{Confidence.HIGH} = 100%\n"
            f"{Confidence.MEDIUM} = 50%\n"
            f"{Confidence.LOW} = 33%\n"
            f"{Confidence.ZERO} = 0%\n\n"  #
            f"Use Zero when a \"{Col.HANDICAP_PRE_SERIES}\" is not known, e.g. strangers.\n"
            f"When Zero the \"{Col.HANDICAP_PRE_SERIES}\" is ignored!"#
            ,
            # Indexes to drop-down list:
            examples = [
                confidence_values.index(Confidence.HIGH.value),
                confidence_values.index(Confidence.LOW.value),
                confidence_values.index(Confidence.ZERO.value),
                confidence_values.index(Confidence.MEDIUM.value),
                confidence_values.index(Confidence.ZERO.value),
                confidence_values.index(Confidence.LOW.value),
            ],
            normalise_data_fn=Normalise.handicap_confidence,
        ),
        Col.REGISTERED: ColumnSpec(
            name=Col.REGISTERED,
            pattern=re.compile(r"^(Register|Include).*", re.I),
            column_width=10,
            is_column_required=True,
            help_text=
            "Whether this competitor was registered for this event.\n"
            "Unregistered competitor's results are ignored when scoring.\n\n"
            "Permitted Values:\nYes OR No.",
            examples=["Yes", "No", "Yes", "Yes", "Yes", "Yes"],
            normalise_data_fn=Normalise.yes_no_value,
        ),
        Col.COMMENT: ColumnSpec(
            name=Col.COMMENT,
            pattern=re.compile(r"^(Comment).*", re.I),
            column_width=40,
            is_column_required=False,
            create_col_fn=lambda df: df.assign(
                **{Col.COMMENT: pd.Series(pd.NA, index=df.index, dtype="string",)}),
            help_text="Optional comments can be added here.\n\n"
            "Permitted Values:\nAnything you like!",
            examples=[
                "",
                "Missed the entry deadline so is not registered for this series!",
                "",
                "Visitor to the event.",
                "",
                "",
            ],
        ),
    },
    group_columns=[
        # Sheet can contain none, one or more of these column types:
        GroupColumnSpec(
            # Will come from pattern match on column header.
            name=None,            # type: ignore 
            group_type=GroupType.TEAM,
            pattern=re.compile(r"^(Team|Teams)[-: ].*", re.I),
            rename_pattern = re.compile(
                r"^(?:Team|Teams)\.?\s*[-: ]*\s*(.+)$",
                re.I,
            ),
            column_width=10,
            is_column_required=False,
            help_text="Optional column(s) to specify team groupings.\n"
            "A Team is a group where there will be team scoring per race.\n"
            "There can only be one Team column.\n"
            "This column heading MUST start with the word \"Team\", e.g. \"Team: Club\", \"Team: Flag\".\n"
            "Leave entries blank for Not Applicable.\n"
            ,
            example_name = "Team: Club",
            examples=[
                "DAC",
                "DAC",
                "NSC",
                "NSC",
                "GRSC"
            ],
        ),
        GroupColumnSpec(
            # Will come from pattern match on column header.
            name=None,          # type: ignore 
            group_type=GroupType.DIVISION,
            pattern=re.compile(r"^(Division|Div)[-: ].*", re.I),
            rename_pattern = re.compile(
                r"^(?:Division|Div)\.?\s*[-: ]*\s*(.+)$",
                re.I,
            ),
            column_width=10,
            is_column_required=False,
            help_text="Optional column(s) to specify Division memberships.\n"
            "A Division is a special competition group within a race, e.g. Age.\n"
            "There can be any number of Division columns with unique names.\n"
            "This column heading MUST start with the word \"Division\", e.g. \"Division: Age\", \"Division Performance\".\n"
            "Leave entries blank for Not Applicable.\n"
            "You can create as many different Division columns, i.e. types of division, as you like."
            ,
            example_name = "Division: Age",
            examples=[
                "Masters",
                "Apprentice",
                "Masters",
                "Grand Masters",
                ""
            ],
        ),
    ],
) # yapf: disable
