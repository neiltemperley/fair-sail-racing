"""Details of a boat including all it states along a track."""
from __future__ import annotations

import logging
import sys

#import numpy as np  # Note: type is np.ndarray
import pandas as pd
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


@dataclass
class RaceResult:
    race_number: int
    finish_time: Optional[datetime] = None
    start_time: Optional[datetime] = None
    yardstick: Optional[float] = None
    elapsed: Optional[float] = None
    corrected: Optional[float] = None
    position: Optional[int] = None
    points: Optional[float] = None
    status: str = "OK"  # OK, DNS, DNF, OCS, etc.

    def compute_times(self):
        if self.finish_time and self.start_time:
            self.elapsed = (self.finish_time - self.start_time).total_seconds()
            self.corrected = (self.elapsed * 1000.0 / self.yardstick if self.yardstick else self.elapsed)
        else:
            self.elapsed = None
            self.corrected = None
