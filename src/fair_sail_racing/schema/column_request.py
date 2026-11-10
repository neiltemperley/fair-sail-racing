# Copyright (c) 2025-2026 Neil Temperley
# SPDX-License-Identifier: MIT
# See the LICENSE file in the project root for full license text.
# https://github.com/neiltemperley/fair-sail-racing

import logging
import sys
from dataclasses import dataclass, field
from typing import Callable, Self

import pandas as pd

from .canonical import Col
from .column_spec import (COLUMN_SPECS, COLUMN_TRANSFORM_SPECS, TRANSFORMS,
                          ColumnSpec, TransformKey)

# ##############################################################
logger = logging.getLogger(__name__)
handler = logging.StreamHandler(sys.stdout)
formatter_str: str = '%(levelname)-8s:%(filename)-15s:%(lineno)4d: %(funcName)-12s: %(message)s'
formatter = logging.Formatter(formatter_str)
handler.setFormatter(formatter)
logger.addHandler(handler)
logger.setLevel(logging.WARNING)  # DEBUG, INFO, WARNING, ERROR
# ##############################################################


@dataclass(slots=True)
class ColumnRequest:
    """Request a column name with possible transformation required.
    e.g. Converting from Log to %
    This is intended to optionally convert Log data to something more user-friendly.
    See also COLUMN_TRANSFORM_SPECS
    """
    col: Col
    transform_key: TransformKey = "identity"  # "identity" means no transform.
    # Optional column description for table footnotes.
    description: str = None  # None means use default in ColumnSpec if available. # type: ignore
    column_spec: ColumnSpec | None = field(init=False)
    fn_transform: Callable | None = field(init=False)

    def __post_init__(self) -> None:
        """Resolve colum_spec and transform for requested column.
        """
        self.fn_transform = None
        transform_spec = COLUMN_TRANSFORM_SPECS.get(self.col)
        if transform_spec is None:
            self.column_spec = COLUMN_SPECS.get(self.col)
            if self.column_spec is None:
                raise ValueError(f"No ColumnSpec for column {self.col!r}.")
            return
        self.column_spec = transform_spec.get(self.transform_key)
        if self.column_spec is None:
            raise ValueError(
                f"No ColumnSpec for column {self.col!r} and transform {self.transform_key!r}."
            )
        self.fn_transform = TRANSFORMS.get(self.transform_key)
        if self.fn_transform is None:
            raise ValueError(
                f"No transform function for key {self.transform_key!r}.")
        return

    @classmethod
    def requests(
        cls,
        mixed_cols: list[Col | Self],
        df: pd.DataFrame | None = None,
    ) -> dict[Col, Self]:
        """Convert a mixed list of Col and ColumnRequest into ColumnRequests
        Optionally check that the columns exist in DataFrame
        Permitting mixed_cols to be Cols enables shorthand data entry.
        :param mixed_cols: a mix of types.
        :param df: if not None we only keep requests that match df.columns 
        :returns: an ordered dict that enables lookup by col
        """
        result: dict[Col, Self] = {}
        for item in mixed_cols:
            # Convert any Cols to ColumnRequest with "identity" transform
            req = item if isinstance(item, cls) else cls(item)  # type: ignore
            if req.col in result:
                raise ValueError(f"Duplicate request for {req.col}!")
            if df is None or req.col in df.columns:
                result[req.col] = req
            else:
                logger.error(f'Requested column "{req.col}" not found in DataFrame!..') # yapf: disable
                logger.error(f'DataFrame columns are \t= \n{df.columns}') # yapf: disable
        return result


def col(col: Col, transform: TransformKey = "identity") -> ColumnRequest:
    """Helper to enable 
    cols = [
      Col.BLEND_FACTOR,
      col(Col.PERFORMANCE_FIT_IMPROVEMENT_PER_RACE_LOG, "pct"),
    ]
    :param col: 
    :param transform: 
    :returns: 
    """
    return ColumnRequest(col, transform)


def resolve_column_spec(
    col: Col,
    col_requests: dict[Col, ColumnRequest] | None = None,
) -> tuple[str, ColumnSpec | None, Callable | None]:
    """Resolve display name, matching column spec, and transform function.
    Use this to map a canonical DataFrame column to its display version.
    
    This looks up COLUMN_SPECS or COLUMN_TRANSFORM_SPECS as required
    and is the preferred way to access these two dictionaries.

    It reports errors if lookups fail.
    
    :param col: Canonical column name.
    :param col_requests: Requested display columns for the table.
    :returns: tuple[display_name, column_spec, transform_function,]
        transform_function is None if no transform is required.
    """
    column_spec: ColumnSpec | None = None
    fn_transform: Callable | None = None

    req = col_requests.get(col) if col_requests else None
    spec_col = req.col if req is not None else col
    fn_transform = None

    if req is not None:
        transform_specs = COLUMN_TRANSFORM_SPECS.get(spec_col)
        if transform_specs is not None:
            column_spec = transform_specs.get(req.transform_key)
            if req.transform_key != "identity":
                fn_transform = TRANSFORMS.get(req.transform_key)
        else:
            logger.debug(
                f"Note: transform_specs is None for column \"{spec_col!r}\".")

    if req is None or column_spec is None:
        column_spec = COLUMN_SPECS.get(spec_col)
    if column_spec is None:
        raise ValueError(
            f"Missing COLUMN_SPECS column specification for column \"{spec_col!r}\"."
        )

    display_name = (column_spec.display_name
                    if column_spec is not None else col)

    # logger.debug(f'display_name \t= "{display_name}"')
    # logger.debug(f'col_spec \t= \n{pformat(col_spec)}') # yapf: disable
    # logger.debug(f'fn_transform \t= {fn_transform}') # yapf: disable
    return display_name, column_spec, fn_transform
