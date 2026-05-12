from typing import Literal
import logging
import sys

import pandas as pd

from ...columns.column_spec import rename_canonical_to_display_DEPRECATED, rename_labels

from typing import TYPE_CHECKING
if TYPE_CHECKING:
    from .html_tables import HtmlTableSpec
# ##############################################################
logger = logging.getLogger(__name__)
handler = logging.StreamHandler(sys.stdout)
formatter_str: str = '%(levelname)-8s:%(filename)-15s:%(lineno)4d: %(funcName)-12s: %(message)s'
formatter = logging.Formatter(formatter_str)
handler.setFormatter(formatter)
logger.addHandler(handler)
logger.setLevel(logging.DEBUG)  # DEBUG, INFO, WARNING, ERROR
# ##############################################################


def rename_for_display_DEPRECATED(
    df: pd.DataFrame,
    table_spec: "HtmlTableSpec",
    axis: Literal["columns", "rows"],
) -> pd.DataFrame:
    """Rename a dataframe column headers or row indexes ready for display as an HTML table.
    This is the first step of styling a dataframe.

    :param df:
    :param table_spec:
    :param axis:

    :returns:
    """
    all_cols = ((table_spec.series_cols_lhs or []) +  #
                (table_spec.competitor_cols or []) +
                (table_spec.race_cols or []) +  #
                (table_spec.series_cols_rhs or []))

    rename_map = rename_canonical_to_display_DEPRECATED(all_cols)

    df_display = df.copy()
    df_display = rename_labels(df_display, rename_map, axis=axis)

    # with pd.option_context("display.max_rows", 10, "display.max_columns", None, "display.width", 0, "display.max_colwidth", None, "display.precision", 3, "display.expand_frame_repr", False): # yapf: disable
    #     logger.debug(f'df \t= \n{df}')
    #     logger.debug(f'df_display \t= \n{df_display}')
    return df_display
