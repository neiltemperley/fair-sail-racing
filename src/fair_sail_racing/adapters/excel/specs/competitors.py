"""Schema Only"""
import re

import pandas as pd
from fair_sail_racing.schema import Col, Confidence, GroupType

from ..normalisation import Normalisation
from .base import (
    BULLET,  # , sample_sheet_one_value_help
    EXAMPLE_COLUMN_PREFIX,
    GroupInputColumnSpec,
    InputColumnSpec,
    SheetSpec)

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
        Col.CLASS: InputColumnSpec(
            name=Col.CLASS,
            pattern=re.compile(r"^Class", re.I),
            column_width=8,
            help_text="Class of boat.\n"
            "Must match class names in the \"Yardsticks\" sheet!\n"
            "Use \"Unknown\" if yardsticks aren't of interest.",
            examples=["Tasar", "Tasar", "Corsair", "Tasar", "49er", "Corsair"],
        ),
        Col.COMPETITOR_ID: InputColumnSpec(
            name=Col.COMPETITOR_ID,
            pattern=re.compile(r"^Competitor\s+ID", re.I),
            validate = False,
            help_text=("Unique identifier for this boat/team.\n"
                       f"{BULLET} You select this. "
                       "A suggestion is to use skipper and crew intials combined with the hull number, "
                       "e.g. \"NTDT2872\", \"JLPM-AUS1234\", \"DS??-1234\".\n"
                       f"{BULLET} These IDs will help you organise handicaps for competitors over time and "
                       "cater for differences such as different crews at different events."),
            is_column_required=True,
            examples=["HNTH2872", "GDWH1885", "IPJT1234", "HLFL5678", "CCBWAUS98765", "BXEXIRL1982"],
            #normalise_data_fn=Normalisation.sail_no,
        ),
        Col.ALIASES: InputColumnSpec(
            name=Col.ALIASES,
            pattern=re.compile(r"^Aliases", re.I),
            normalise_data_fn=Normalisation.aliases,
            validate = False,
            help_text=("Aliases separated by commas.\n"
            f"{BULLET} Typically there might be three: hull number, sail number, bow number - e.g. \"1234, AUS 1234, 34\".\n"
            f"{BULLET} These are values that a race recorder might use for this boat in race results.\n"
            f"{BULLET} All aliases should be unique to this boat/team.\n"
            f"{BULLET} Values in Race Sheets must match an alias!"),
            is_column_required=True,
            examples=["2872, 72", "85", "NTDT1234, 1234", "HLFL5678, 5678", "AUS 98765", "IRL 1982"],
            #normalise_data_fn=Normalisation.sail_no,
        ),
        Col.DISPLAY_NO: InputColumnSpec(
            name=Col.DISPLAY_NO,
            pattern=re.compile(r"^(Display\s+Number|Number)", re.I),
            validate = False,
            help_text=("This is the number displayed in printouts for this competitor.\n"
                       f"{BULLET} This can be anything you like, however it is usually a: Sail Number; or a Bow Number; "
                       "or a combination of the two, e.g. \"AUS 1234\", \"Bow 23\", \"AUS 1234/23\",  etc.\n"
                       f"{BULLET} It doesn't have to match the value in race sheets - they match \"{Col.ALIASES}\" instead.\n"
                       f"{BULLET} To avoid confusion make this unique to each boat."),
            examples=["2872a", "AUS 1885", "1234", "5678", "AUS 98765", "IRL 1982"],
        ),
        Col.SAIL_NO: InputColumnSpec(
            name=Col.SAIL_NO,
            pattern=re.compile(r"^(Sail\s*No|Sail\s*Number|Number|ID)", re.I),
            validate = False,
            help_text="Sail numbers.  This identifies this boat here and in race sheets.\n"
            f"Every boat must have a unique \"{Col.SAIL_NO}\".\n"
            f"Must match value used in Race Sheets!\n"
            f'If two boats shave the same "{Col.SAIL_NO}" add an "a" (for example) to one.'
            ,
            examples=["2872", "AUS 1885", "1234", "5678", "AUS 98765", "IRL 1982"],
            normalise_data_fn=Normalisation.sail_no,
        ),
        Col.BOAT_NAME: InputColumnSpec(
            name=Col.BOAT_NAME,
            pattern=re.compile(r"^(Boat|Name).*", re.I),
            validate = False,
            help_text="Name of the boat.",
            examples=[
                "Victory", "Mars", "Conquerer", "Slowly Doesit", "Downside Up", "You Too"
            ],
        ),
        Col.HELM: InputColumnSpec(
            name=Col.HELM,
            pattern=re.compile(r"^(Helm|Skipper).*", re.I),
            validate = False,
            help_text="Skipper or helm's full name.",
            examples=[
                "Horatio Nelson", "George Duff", "Israel Pellew", "Hedy Lamar", "Yahoo Serious", "Bono"
            ],
        ),
        Col.CREW: InputColumnSpec(
            name=Col.CREW,
            pattern=re.compile(r"^(Crew).*", re.I),
            is_column_required=False,
            validate = False,
            create_missing_col_fn=lambda df: df.assign(
                **{Col.CREW: pd.Series(pd.NA, index=df.index, dtype="string",)}),
            help_text="Crew's full name(s).",
            examples=[
                "Tom Hardy", "William Hennah", "John Tancock", "Frank Lamar", "Charles Chaplin", "Edge"
            ],
        ),
        Col.CLUB: InputColumnSpec(
            name=Col.CLUB,
            pattern=re.compile(r"^(Club).*", re.I),
            is_column_required=False,
            validate = False,
            create_missing_col_fn=lambda df: df.assign(
                **{Col.CLUB: pd.Series(pd.NA, index=df.index, dtype="string",)}),
            help_text="Boat's club's name or abbreviation.",
            examples=[
                "Stormy Bay SC", "Quiet Bay SC", "Dumpy Waves SC", "Stormy Bay SC", "Balmy Waters SC", "Rocky Roll SC"
            ],
        ),
    Col.EXAMPLE_DIVISION_AGE: InputColumnSpec(
            name=Col.EXAMPLE_DIVISION_AGE,
            template_col_prefix=EXAMPLE_COLUMN_PREFIX,
            pattern=re.compile(r"^(Division).*", re.I),
            column_width=11,
            is_column_required=False,
            validate = False,
            create_missing_col_fn=None, # example! Don't create on read if missing!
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
    Col.TEAM_NAME: InputColumnSpec(
            name=Col.TEAM_NAME,
            template_col_prefix=EXAMPLE_COLUMN_PREFIX,
            pattern=re.compile(r"^(Team).*", re.I),
            is_column_required=False,
            column_width=7,
            # Empty team column if teams not present.
            create_missing_col_fn=lambda df: df.assign(
                **{Col.TEAM_NAME: pd.Series(pd.NA, index=df.index, dtype="string",)}),
            help_text=f"[Note: Any # in front of a column name, e.g. \"# {Col.TEAM_NAME}\" means it will be ignored.  Remove it to make an example active.]\n\n"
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
        Col.HANDICAP_PRE_SERIES: InputColumnSpec(
            name=Col.HANDICAP_PRE_SERIES,
            pattern=re.compile(r"^Pre-Series\s+Handicap", re.I),
            column_width=10,  # Excel template
            cell_number_format="0.000",  # Excel template
            help_text="Performance handicap.\n\n"
            "Ideally all boats should be scaled to the same reference such that the \n\"Class Average Boat\" = 1.000\n\n"
            "Values typically range between 1.100 (world champ) to 0.950 (entry level).",
            examples=[1.060, 1.020, 1.00, 0.955, 1.00, 1.05],
        ),
        Col.HANDICAP_CONFIDENCE_PRE_SERIES: InputColumnSpec(
            name=Col.HANDICAP_CONFIDENCE_PRE_SERIES,
            pattern=re.compile(r"^(Pre-Series\s+Handicap\s+Confidence)", re.I),
            column_width=10,
            value_range = confidence_values,
            help_text=
            f"Confidence level in \"{Col.HANDICAP_PRE_SERIES}\" of (which might be an estimate).\n"
            "For new rows you can Cut & Paste the drop down selector or simply type text instead, e.g. \"High\".\n\n"
            "Permitted Values:\n"
            f"{Confidence.HIGH}\n{Confidence.MEDIUM}\n{Confidence.LOW}\n{Confidence.ZERO}\n\n"
            f"Confidence Meanings:\n"
            f"{Confidence.HIGH} = 100%\n"
            f"{Confidence.MEDIUM} = 50%\n"
            f"{Confidence.LOW} = 33%\n"
            f"{Confidence.ZERO} = 0%\n\n"  #
            f"Use Zero when a \"{Col.HANDICAP_PRE_SERIES}\" is not known, e.g. strangers.\n"
            f"When Zero the \"{Col.HANDICAP_PRE_SERIES}\" is ignored!"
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
            normalise_data_fn=Normalisation.handicap_confidence,
        ),
        Col.REGISTERED: InputColumnSpec(
            name=Col.REGISTERED,
            pattern=re.compile(r"^(Register|Include).*", re.I),
            column_width=10,
            is_column_required=True,
            help_text=
            "Whether this competitor was registered for this event.\n"
            "Unregistered competitor's results are ignored when scoring.\n\n"
            "Permitted Values:\nYes OR No.",
            examples=["Yes", "No", "Yes", "Yes", "Yes", "Yes"],
            normalise_data_fn=Normalisation.yes_no_value,
        ),
        Col.COMMENT: InputColumnSpec(
            name=Col.COMMENT,
            pattern=re.compile(r"^(Comment).*", re.I),
            column_width=18,
            is_column_required=False,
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
        # # Sheet can contain none, one or more of these column types:
        # GroupColumnSpec(
        #     # Will come from pattern match on column header.
        #     name=None,            # type: ignore
        #     group_type=GroupType.TEAM,
        #     pattern=re.compile(r"^(Team|Teams)[-: ].*", re.I),
        #     rename_pattern = re.compile(
        #         r"^(?:Team|Teams)\.?\s*[-: ]*\s*(.+)$",
        #         re.I,
        #     ),
        #     column_width=10,
        #     is_column_required=False,
        #     help_text="Optional column(s) to specify team groupings.\n"
        #     "A Team is a group where there will be team scoring per race.\n"
        #     "There can only be one Team column.\n"
        #     "This column heading MUST start with the word \"Team\", e.g. \"Team: Club\", \"Team: Flag\".\n"
        #     "Leave entries blank for Not Applicable.\n"
        #     ,
        #     example_name = "Team: Club",
        #     examples=[
        #         "DAC",
        #         "DAC",
        #         "NSC",
        #         "NSC",
        #         "GRSC"
        #     ],
        # ),
        GroupInputColumnSpec(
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
