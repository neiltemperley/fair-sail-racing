import logging
import sys
from dataclasses import dataclass, field
from enum import StrEnum

import pandas as pd
from fair_sail_racing.schema import Col
from fair_sail_racing.utils import SheetError, issue_table  # , SheetWarning

# ##############################################################
logger = logging.getLogger(__name__)
handler = logging.StreamHandler(sys.stdout)
formatter_str: str = '%(levelname)-8s:%(filename)-15s:%(lineno)4d: %(funcName)-12s: %(message)s'
formatter = logging.Formatter(formatter_str)
handler.setFormatter(formatter)
logger.addHandler(handler)
logger.setLevel(logging.DEBUG)  #ERROR)  # DEBUG, INFO, WARNING, ERROR
# ##############################################################


class Severity(StrEnum):
    WARNING = "Warning"
    ERROR = "Error"
    FATAL = "Fatal"


@dataclass
class ValidationIssues:
    # Has relevant columns of raw invalid data, a Col.ISSUE and Col.SEVERITY
    # Each row reports a data issue for a sheet.
    workbook_name: str
    sheet_name: str
    df_raw: pd.DataFrame
    df_invalid: pd.DataFrame = field(default_factory=pd.DataFrame)

    def report(self) -> None:
        """Report any column data issues.
        :returns: N/A
        """
        if self.df_invalid.empty:
            return
        df_invalid = self.df_invalid.copy()
        ordered_cols = [
            col for col in self.df_raw.columns if col in df_invalid.columns
        ]

        ordered_cols.extend(col for col in (Col.ISSUE, Col.SEVERITY,
                                            Col.EXCEL_ROW_NO)
                            if col in self.df_invalid.columns)
        df_invalid = df_invalid[ordered_cols]
        # Move to LHS:
        df_invalid.insert(0, Col.EXCEL_ROW_NO,
                          df_invalid.pop(Col.EXCEL_ROW_NO))
        df_invalid = df_invalid.sort_values(Col.EXCEL_ROW_NO)
        table_str, _ = issue_table(df_invalid)  # type: ignore
        mask_fatal = self.df_invalid[Col.SEVERITY].eq(Severity.ERROR)
        if bool(mask_fatal.any()):
            raise SheetError(
                "Probable incorrect or conflicting entry data:\n"
                "  Please fix and try again.\n" + table_str,
                workbook_name=self.workbook_name,
                sheet_name=self.sheet_name,
            )
        else:
            logger.warning(
                "Issues!\n" + table_str +
                f'\n  See sheet \'{self.sheet_name}\' in workbook \'{self.workbook_name}\'.'
            )

    def add_issue(self, df_issue: pd.DataFrame) -> None:
        """Appends issue DataFrame to self.df_invalid
        :param df_issue: issue concerning data in a row
        :returns: None
        """
        # logger.debug('df_issue \t= \n%s', df_issue.to_string(max_rows=14, float_format=lambda x: f"{x:.3f}")) # yapf: disable
        self.df_invalid = pd.concat([self.df_invalid, df_issue],
                                    ignore_index=True)
        # logger.debug('self.df_invalid \t= \n%s', self.df_invalid.to_string(max_rows=14, float_format=lambda x: f"{x:.3f}")) # yapf: disable
        return
