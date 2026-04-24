import logging
import sys
from dataclasses import dataclass, field

import pandas as pd

from .canonical import Col
from .group_spec import GroupType

# # ##############################################################
logger = logging.getLogger(__name__)
handler = logging.StreamHandler(sys.stdout)
formatter_str: str = '%(levelname)-8s:%(filename)-15s:%(lineno)4d: %(funcName)-12s: %(message)s'
formatter = logging.Formatter(formatter_str)
handler.setFormatter(formatter)
logger.addHandler(handler)
logger.setLevel(logging.DEBUG)  # DEBUG, INFO, WARNING, ERROR

# # ##############################################################


@dataclass
class FoundGroup:
    column_name: str
    group_type: GroupType
    # dtype: str  # e.g., 'int64', 'object', 'category'


@dataclass
class GroupTracker:
    found_groups: list[FoundGroup] = field(init=False)

    def __post_init__(self):
        self.found_groups = []

    def add_found_group(self, column_name, group_type: GroupType):
        self.found_groups.append(FoundGroup(column_name, group_type))

    # def to_dataframe_OLD(self, df_competitors: pd.DataFrame) -> pd.DataFrame:
    #     """
    #     Create a DataFrame showing the various groups registered Competitors belong to.
    #     :param df_competitors: Competitor dataframe.
    #     :returns: Memberships for registered competitors.  Single index dataframe index (Col.ID)

    #     """
    #     # --------------------------------------------------------------
    #     # Mapping dict:
    #     grouping_to_group_type: dict = {
    #         fg.column_name: fg.group_type
    #         for fg in self.found_groups
    #     }
    #     # Registered competitors only:
    #     df_registered = df_competitors[df_competitors[Col.REGISTERED]]
    #     df_registered = df_competitors.copy()
    #     group_col_names = [fg.column_name for fg in self.found_groups]
    #     df_registered_memberships = (
    #         df_registered.reset_index()  # moves index (Col.ID) into a column
    #         .melt(id_vars=[Col.ID],
    #               value_vars=group_col_names,
    #               var_name=Col.GROUPING,
    #               value_name=Col.GROUP))
    #     df_registered_memberships[Col.GROUP_TYPE] = df_registered_memberships[
    #         Col.GROUPING].map(grouping_to_group_type)  # pyright: ignore
    #     df_registered_memberships = (df_registered_memberships.set_index(
    #         Col.ID).sort_index())
    #     # with pd.option_context("display.max_rows", None, "display.max_columns", None, "display.width", 0, "display.max_colwidth", None, "display.precision", 3, "display.expand_frame_repr", False): # yapf: disable
    #     #     logger.debug(
    #     #         f'df_registered_memberships \t= \n{df_registered_memberships}')
    #     # assert not df_registered_memberships.duplicated([Col.ID, Col.GROUP
    #     #                                                  ]).any()
    #     return df_registered_memberships
