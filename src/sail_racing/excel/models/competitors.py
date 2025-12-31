from functools import partial
import logging
import sys
from dataclasses import dataclass
from pathlib import Path

import pandas as pd

from ...utils import create_unique_id_index, normalise_member, normalize_sail_no, sail_no_to_ID
from ..normalise import Normalise
from ..specs.base import SheetSpec
from ..specs.competitors import COMPETITORS
from ..validation import Validator
from ..validators.confidence import handicap_confidence_series
from ..workbook import ExcelWorkbook
from .base import Sheet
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
class CompetitorsSheet(Sheet):

    def __post_init__(self):
        super().__post_init__()  # do normalisation and validation
        self.process(self.df,
                     workbook_name=self.workbook_name,
                     sheet_name=self.SPEC.name)

    @classmethod
    def from_workbook(cls, wb: ExcelWorkbook) -> "CompetitorsSheet":
        df = wb.get_sheet(COMPETITORS.name)  # resolved canonical name
        return cls(df, wb.name, COMPETITORS.name, SPEC=COMPETITORS)

    # @classmethod
    # def normalise(
    #     cls,
    #     df: pd.DataFrame,
    #     workbook_name: str = "<unknown workbook>",
    #     sheet_name: str = "<unknown sheet>",
    # ):
    #     Normalise.columns(df,
    #                       specs=cls.SPEC.columns,
    #                       workbook_name=workbook_name,
    #                       sheet_name=sheet_name)
    #     # Apply data normalisers:
    #     for spec in cls.SPEC.columns:
    #         if spec.normalise_data_fn:
    #             df[spec.name] = df[spec.name].map(
    #                 partial(
    #                     spec.normalise_data_fn,
    #                     workbook_name=workbook_name,  # pyright: ignore
    #                     sheet_name=sheet_name))  # pyright: ignore
    #     logger.debug(f'df \t= \n{df}')
    # df["Member"] = df["Member"].apply(normalise_member)
    # df["Include"] = df["Include"].apply(normalise_member)
    # df['Sail No'] = df['Sail No'].apply(normalize_sail_no)

    # @classmethod
    # def validate(
    #     cls,
    #     df: pd.DataFrame,
    #     workbook_name: str = "<unknown workbook>",
    #     sheet_name: str = "<unknown sheet>",
    # ):
    #     Validator.validate_columns(df,
    #                                specs=cls.SPEC.columns,
    #                                workbook_name=workbook_name,
    #                                sheet_name=sheet_name)
    #     for spec in cls.SPEC.columns:
    #         if spec.validate_data_fn:
    #             df[spec.name] = df[spec.name].map(
    #                 partial(
    #                     spec.validate_data_fn,
    #                     workbook_name=workbook_name,  # pyright: ignore
    #                     sheet_name=sheet_name))  # pyright: ignore
    #     return

    @classmethod
    def process(
        cls,
        df: pd.DataFrame,
        workbook_name: str = "<unknown workbook>",
        sheet_name: str = "<unknown sheet>",
    ) -> pd.DataFrame:
        """
            Load competitors from Excel or CSV.
            Must have: 'Sail No', 'Skipper', 'Crew', 'Club', optional 'Yardstick'.
            Does basic column names cleaning.
            """
        # Remove rows with missing Sail No
        df = df.dropna(subset=["Sail No"])
        df = create_unique_id_index(df,
                                    workbook_name=workbook_name,
                                    sheet_name=sheet_name)
        logger.debug(f'Competitor df \t= \n{df}')
        df = df.astype({
            "Handicap Confidence": str,
            "Comments": str,
            "Pre-Series Handicap": "Float64",
        })
        logger.debug(f'df.types \t= {df.dtypes}')
        return df
