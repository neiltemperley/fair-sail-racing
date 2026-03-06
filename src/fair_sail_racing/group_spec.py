import logging
import sys
from dataclasses import dataclass
from enum import StrEnum

from .columns.canonical import Col
from typing import Callable, Literal, Optional

# # ##############################################################
# logger = logging.getLogger(__name__)
# handler = logging.StreamHandler(sys.stdout)
# formatter_str: str = '%(levelname)-8s:%(filename)-15s:%(lineno)4d: %(funcName)-12s: %(message)s'
# formatter = logging.Formatter(formatter_str)
# handler.setFormatter(formatter)
# logger.addHandler(handler)
# logger.setLevel(logging.DEBUG)  # DEBUG, INFO, WARNING, ERROR

# # ##############################################################

# @dataclass
# class GroupSpec:
#     """Groupings for scoring, e.g. by Col.CLUB"""
#     col: Col
#     name: str
#     min_size: int  # min number.  If fewer members make-up members on max points are added.


class GroupType(StrEnum):
    """These are conceptually different.
    Membership is read from columns in Competitors sheet."""
    TEAM = "Team"  # Collaboration group within a race.
    DIVISION = "Division"  # Competition division within a race


@dataclass
class GroupSpec:
    """Sub-groups for competing, e.g. Col.AGE_GROUP, FEMALE_HELM
    Boats can be members of multiple groups.

    Usage:
    Used to support
    df_group_membership
    Note: NOT MULTI_INDEX for easier management.
    Use groupby() to access members IDs.
    RACE_NO | ID | group_type | group
    ---------------------------------
    1       | A  | division   | Apprentice
    1       | A  | division   | Female
    1       | A  | club       | RPAYC
    1       | B  | division   | Masters


    """
    name: str
    group_type: GroupType
    scoring: Literal["individual", "aggregate"]

    # How membership is defined
    # mask_func: Optional[Callable] = None  # for categories
    group_col: Optional[str] = None  # in Competitors sheet.

    # Rules
    min_entries: Optional[int] = None
    aggregation: Optional[str] = None  # e.g. "sum", "best_n"
