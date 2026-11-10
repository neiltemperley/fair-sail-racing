# Copyright (c) 2025-2026 Neil Temperley
# SPDX-License-Identifier: MIT
# See the LICENSE file in the project root for full license text.
# https://github.com/neiltemperley/fair-sail-racing

from enum import StrEnum

# TODO: 2026-09-21 07:58: May not be required.


class GroupType(StrEnum):
    """These are conceptually different.
    Membership is read from columns in Competitors sheet."""
    # TEAM = "Team"  # DEPRECATED 2026-09-29 07:47 Collaboration group within a race.
    DIVISION = "Division"  # Competition division within a race
