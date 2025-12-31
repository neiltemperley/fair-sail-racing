import logging
import sys
from dataclasses import dataclass

import pandas as pd

from ..normalise import Normalise
from ..specs.base import SheetSpec
from ..specs.discards import DISCARDS
from ..validation import Validator
from ..workbook import ExcelWorkbook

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
class DiscardsSheet:
    df: pd.DataFrame
    workbook_name: str
    SPEC: SheetSpec = DISCARDS

    @classmethod
    def from_workbook(cls, wb: ExcelWorkbook) -> "DiscardsSheet":
        df = wb.get_sheet(cls.SPEC.name)
        cls.normalise(df, workbook_name=wb.name, sheet_name=cls.SPEC.name)
        cls.validate(df, workbook_name=wb.name, sheet_name=cls.SPEC.name)
        return cls(df, wb.name)

    @classmethod
    def normalise(
        cls,
        df: pd.DataFrame,
        workbook_name: str = "<unknown workbook>",
        sheet_name: str = "<unknown sheet>",
    ):
        Normalise.columns(df,
                          specs=cls.SPEC.columns,
                          workbook_name=workbook_name,
                          sheet_name=sheet_name)

    @classmethod
    def validate(
        cls,
        df: pd.DataFrame,
        workbook_name: str = "<unknown workbook>",
        sheet_name: str = "<unknown sheet>",
    ):
        Validator.validate_columns(df,
                                   specs=cls.SPEC.columns,
                                   workbook_name=workbook_name,
                                   sheet_name=sheet_name)
        df = df.dropna(subset=[
            "Up to and including Race", "Discards",
            "Extra Handicap Establishment Discards"
        ]).astype(int).sort_values("Up to and including Race")

    def process(
        self,
        # workbook_path: Path,
        # sheet_name="Discards",
        # is_members_only: bool = True,
    ) -> pd.DataFrame:
        """
            Load discards from Excel or CSV.
            Must have: 'Sail No', 'Skipper', 'Crew', 'Club', optional 'Yardstick'.
            Does basic column names cleaning.
            """
        # Remove rows with missing Sail No
        # self.df = self.df.dropna(subset=["Sail No"])
        # self.df = self.df[self.df["Sail No"].astype(str).str.strip() != ""]
        # # logger.debug(f'df["Sail No"] \t= \n{df["Sail No"]}')
        # # --------------------------------------------------------------
        # create_unique_ids(self.df,
        #                   Path(self.workbook_name),
        #                   sheetname=sheet_name)  # pyright: ignore
        # # df.insert(0, "ID", df.pop("ID"))  # move ID column to 1st column
        # self.df = self.df.set_index("ID")  # use this for lookups.
        # # logger.debug(f'Competitor df \t= \n{df}')
        # self.df = self.df.astype({
        #     "Handicap Confidence": str,
        #     "Comments": str,
        #     "Pre-Series Handicap": "Float64",
        # })
        self.df["Handicap Discards"] = self.df["Discards"] + self.df[
            "Extra Handicap Establishment Discards"]
        logger.debug(f'df.types \t= {self.df.dtypes}')
        return self.df
