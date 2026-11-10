# Copyright (c) 2025-2026 Neil Temperley
# SPDX-License-Identifier: MIT
# See the LICENSE file in the project root for full license text.
# https://github.com/neiltemperley/fair-sail-racing

from __future__ import annotations

import logging
import sys
# from typing import TYPE_CHECKING

# ##############################################################
logger = logging.getLogger(__name__)
handler = logging.StreamHandler(sys.stdout)
formatter_str: str = '%(levelname)-8s:%(filename)-15s:%(lineno)4d: %(funcName)-12s: %(message)s'
formatter = logging.Formatter(formatter_str)
handler.setFormatter(formatter)
logger.addHandler(handler)
logger.setLevel(logging.DEBUG)  # DEBUG, INFO, WARNING, ERROR

# ##############################################################

# TODO: 2026-08-20 12:53: Not fully implemented!
# How much is required!


# @dataclass
# class ScoreCodeScoring:
# Used by CodeSpec:
def score_add_delta_OLD(placing, context):
    return placing + context.delta


def score_max_points(placing, context: dict):
    return context["fleet_size"] + 1


def score_average_points_OLD(placing, context):
    return context.series_average


def score_handicap_establishment_race(placing, context: dict):
    return context["fleet_size"]


def score_not_registered(placing, context: dict):
    return context["fleet_size"] + 1
