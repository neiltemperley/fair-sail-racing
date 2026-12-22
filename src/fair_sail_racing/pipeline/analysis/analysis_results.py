# Copyright (c) 2025-2026 Neil Temperley
# SPDX-License-Identifier: MIT
# See the LICENSE file in the project root for full license text.
# https://github.com/neiltemperley/fair-sail-racing

"""Lightweight container for analysis results"""
import logging
from dataclasses import dataclass

import pandas as pd

# ##############################################################
logger = logging.getLogger(__name__)
# ##############################################################


@dataclass
class AnalysisResults:
    df_event_metrics_by_competitor: pd.DataFrame = None  # type: ignore # Index level (Col.ID) x (Pandas Default)
    df_fleet_metrics_by_race: pd.DataFrame = None  # type: ignore # Index level (Col.RACE_NO) x (Pandas Default)
    df_fleet_metrics_event: pd.DataFrame = None  # type: ignore Index level (Pandas Default) x (Pandas Default)

    # ##############################################################
    # KEEP!! UNCOMMENT TO SHOW VALUES:
    # ==============================================================
    # def __setattr__(self, name, value):
    #     """Called automatically by python. Comment out when not needed.
    #     :param name: Attribute name
    #     :param value: Attribute value
    #     """
    #     ignore = {""}  # use a set for speed
    #     if name not in ignore:
    #         with pd.option_context("display.max_rows", 15, "display.max_columns", None, "display.width", 0, "display.max_colwidth", None, "display.precision", 5, "display.expand_frame_repr", False): # yapf: disable
    #             logger.debug(f'SETTING: {name} \t= \n{value}') # yapf: disable
    #             # logger.debug(f'{name} = {type(value)}') # yapf: disable
    #     super().__setattr__(name, value) # set it
    # ##############################################################
