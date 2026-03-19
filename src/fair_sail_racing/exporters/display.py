from typing import Literal

import pandas as pd

from ..columns.html import rename_canonical_to_display, rename_labels

from typing import TYPE_CHECKING
if TYPE_CHECKING:
    from ..exporters.html_tables import HtmlResultTableSpec
# ##############################################################


def rename_for_display(
    df: pd.DataFrame,
    table_spec: "HtmlResultTableSpec",
    axis: Literal["columns", "rows"],
) -> pd.DataFrame:
    """Rename a dataframe column headers or row indexes ready for display as an HTML table.
    This is the first step of styling a dataframe.

    :param df:
    :param table_spec:
    :param axis:

    :returns:
    """
    all_cols = ((table_spec.competitor_cols or []) +
                (table_spec.race_cols or []) +  #
                (table_spec.series_cols or []))

    rename_map = rename_canonical_to_display(all_cols)

    df_display = df.copy()
    df_display = rename_labels(df_display, rename_map, axis=axis)

    return df_display
