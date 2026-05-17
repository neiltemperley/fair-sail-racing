import logging
import sys
from dataclasses import dataclass, field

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
