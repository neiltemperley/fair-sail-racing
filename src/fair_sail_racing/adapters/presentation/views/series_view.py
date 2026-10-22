import logging
import sys
from dataclasses import dataclass
from pprint import pformat
from typing import Any

import numpy as np
import pandas as pd
from fair_sail_racing.annotations import NoteType
from fair_sail_racing.pipeline import SCORING_PENALTY_CODES
from fair_sail_racing.schema import (COLUMN_SPECS, TRANSFORMS, Code, Col,
                                     ColumnRequest, ColumnSpec, Grp, Lvl,
                                     SemanticCol, canonical,
                                     resolve_column_spec, Confidence)
from fair_sail_racing.series import Series
from fair_sail_racing.utils import FleetType, format_time

from ..specs.html_tables import HtmlTableSpec
from ..styling.series_styler import SeriesStyler

# ##############################################################
logger = logging.getLogger(__name__)
handler = logging.StreamHandler(sys.stdout)
formatter_str: str = '%(levelname)-8s:%(filename)-15s:%(lineno)4d: %(funcName)-12s: %(message)s'
formatter = logging.Formatter(formatter_str)
handler.setFormatter(formatter)
logger.addHandler(handler)
logger.setLevel(logging.INFO)  # DEBUG, INFO, WARNING, ERROR
# logger.setLevel(logging.DEBUG)  # DEBUG, INFO, WARNING, ERROR
# ##############################################################

# Race Nos 1, 2, 3... become R1, R2, R3...
RACE_DISPLAY_HEADER_PREFIX = "R"
RACE_DISPLAY_HEADER_SEPARATOR = "<br>"  # OR ": " e.g. R1<br>CC1


@dataclass(frozen=True)
class DivisionInfo:
    """
    These are ways to identify and describe divisions so we can create
    captions and unique filenames.
    """
    type_raw: str  # e.g. "Division: Age"
    name_raw: str

    @staticmethod
    def _slugify(s: str) -> str:
        """Convert to safe filename text

        :param s: 
        :returns: 

        """
        import re

        # return re.sub(r"[^a-z0-9]+", "_", s.lower()).strip("_")
        return re.sub(r"[^A-Za-z0-9]+", "_", s).strip("_")

    @property
    def type_clean(self) -> str:
        return self.type_raw.replace("Division:", "").strip()

    @property
    def caption(self) -> str:
        return f"Division: ({self.type_clean}) - {self.name_raw.strip()}"

    @property
    def filename_key(self) -> str:
        return (f"{self._slugify(self.type_clean)}_"
                f"{self._slugify(self.name_raw)}")


@dataclass
class SeriesView:
    """
    Manipulate series results to form tables suitable for styling
    then presentation.
    Columns are selected from required DataFrames, and DataFrames transformed etc
    to make DataFrame representing a table for viewing.
    A map is created mapping new (often multi-index) names back to original canonical
    names and formatting and styling information.  This map simplifys the styling step
    that follows these.
    Note: Styling cannot rename or reshape DataFrames... so all that is done here."""
    series: Series
    df_races_scored: pd.DataFrame
    df_series_scores: pd.DataFrame
    table_spec: HtmlTableSpec

    def _convert_to_three_level_dataframe(
        self,
        df: pd.DataFrame,
        col_requests: dict[Col, ColumnRequest],
    ) -> pd.DataFrame:
        """Convert a MultiIndex DataFrame of one column level to three column levels.
        Only a subset matching col_requests is converted.
        e.g. (FIELD) to (Lvl.GROUP, Lvl.RACE = np.nan, Lvl.FIELD)
        This keeps the canonical names.  Renaming is done elsewhere!

        :param df: single header level (FIELD)
        :param col_requests: Dict of requested columns
        :returns: df_subset of columns matching col_requests converted to: 3 header level (Lvl.GROUP, Lvl.RACE, Lvl.FIELD)
        """
        df = df.copy()
        cols_in_df = [c for c in col_requests.keys() if c in df.columns]
        df_subset = df.loc[:, cols_in_df]

        if df_subset.empty:
            logger.error(f'No columns found!') # yapf: disable
            logger.error(f'col_requests \t= \n{col_requests}') # yapf: disable
            logger.error('df \t= \n%s', df.to_string(max_rows=14, float_format=lambda x: f"{x:.3f}")) # yapf: disable

        new_cols = []
        for col in df_subset.columns:
            _, col_spec, _ = resolve_column_spec(col,
                                                 col_requests=col_requests)
            if col_spec is not None:
                new_col = (col_spec.group, np.nan, col)
                new_cols.append(new_col)
            else:
                logger.error(
                    f'No column specification matching "{col}" found!')

        df_subset.columns = pd.MultiIndex.from_tuples(
            new_cols,
            names=[Lvl.GROUP, Lvl.RACE, Lvl.FIELD],
        )
        return df_subset

    def _reorder_and_rename_columns(
        self,
        df: pd.DataFrame,
        race_col_requests: dict[Col, ColumnRequest],
        table_spec: HtmlTableSpec,
        is_team: bool = False,
    ) -> tuple[pd.DataFrame, dict[str | tuple[Grp, ...], dict[str,
                                                              ColumnSpec]]]:
        """Reorder, reshape and rename display DataFrame columns according to table_spec.
        Renames from canonical names to display names.
        :param df: display multi-index 3-level dataframe 
        :param races_cols: in order
        :param table_spec: other columns in order
        :returns: 
        """
        # with pd.option_context("display.max_rows", 10, "display.max_columns", None, "display.width", 0, "display.max_colwidth", None, "display.precision", 3, "display.expand_frame_repr", False): # yapf: disable
        #     logger.debug(f'INITIAL df \t= \n{df}') # yapf: disable

        non_race_val = np.nan

        # ==============================================================
        # Build a map of old to new:

        # ++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++
        def get_canonical_col_specs(mixed_cols: list[Col | ColumnRequest],
                                    group: Grp) -> dict:
            """Helper function.
            :returns: dict of existing 3 level columns names mapped to new 2 level names and col_spec."""
            col_requests = ColumnRequest.requests(mixed_cols=mixed_cols)
            all_cols: dict = {}
            for col in col_requests.keys():
                display_name, spec, _ = resolve_column_spec(
                    col, col_requests=col_requests)
                all_cols[(group, non_race_val, col)] = {
                    "new": (group.value, display_name), # new name for renaming
                    "col_spec": spec,                   # spec for formatting
                }
            return all_cols
        # ++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++

        competitor_grp = Grp.TEAM if is_team else Grp.COMPETITOR
        lhs_block_cols = get_canonical_col_specs(
            table_spec.series_cols_lhs or [], Grp.SERIES)
        competitor_block_cols = get_canonical_col_specs(
            table_spec.competitor_cols or [], competitor_grp)
        rhs_block_cols = get_canonical_col_specs(
            table_spec.series_cols_rhs or [], Grp.SERIES)

        # --------------------------------------------------------------
        # Create ordered dict of tuples for race blocks:
        # logger.warning('FIXME: This kind of sort fails at R10 vs R9')
        # logger.debug('df \t= \n%s', df.to_string(max_rows=14, float_format=lambda x: f"{x:.3f}")) # yapf: disable
        cols = df.columns
        mask_races = (cols.get_level_values(Lvl.GROUP) == Grp.RACE)
        race_vals = cols[mask_races].get_level_values(Lvl.RACE).unique()
        # ordered_races = sorted(r for r in race_vals if pd.notna(r))
        ordered_races = [r for r in race_vals if pd.notna(r)]
        race_blocks_cols: dict = {}
        for r in ordered_races:
            for col in race_col_requests.keys():
                display_name, col_spec, _ = resolve_column_spec(
                    col, col_requests=race_col_requests)
                race_blocks_cols[(Grp.RACE, r, col)] = {
                    # "new": (f'R{r:.0f}', display_name), # new name for renaming
                    "new": (r, display_name), # new name for renaming
                    "col_spec": col_spec,              # spec for formatting
                }

        # --------------------------------------------------------------
        map_cols = lhs_block_cols | competitor_block_cols | race_blocks_cols | rhs_block_cols

        # ==============================================================
        # Re-order columns in desired order:

        # --------------------------------------------------------------
        def normalise_col(col):
            """Helper function to remove np.nan from column labels."""
            return tuple(None if pd.isna(x) else str(x) for x in col)

        # --------------------------------------------------------------
        df_set = {normalise_col(c) for c in df.columns}
        new_set = {normalise_col(c) for c in map_cols.keys()}
        missing = new_set - df_set
        extra = df_set - new_set
        if missing:
            logger.error(f'missing from df \t= \n{pformat(missing, width=140, sort_dicts=False)}') # yapf: disable
            logger.error('df \t= \n%s', df.to_string(max_rows=14, float_format=lambda x: f"{x:.3f}")) # yapf: disable
        if extra:
            logger.error(f'extra in df \t= \n{pformat(extra, width=140, sort_dicts=False)}') # yapf: disable
            logger.error('df \t= \n%s', df.to_string(max_rows=14, float_format=lambda x: f"{x:.3f}")) # yapf: disable
        assert not missing, f"Missing columns: {missing}!"
        assert not extra, f"Extra columns: {extra}!"
        #
        # Reorder columns to match new_cols order:
        df = df.reindex(columns=map_cols.keys())
        # OR df = df[map_cols.keys()]

        # with pd.option_context("display.max_rows", 10, "display.max_columns", None, "display.width", 0, "display.max_colwidth", None, "display.precision", 3, "display.expand_frame_repr", False): # yapf: disable
        #     logger.debug(f'REORDERED df \t= \n{df}') # yapf: disable

        # ==============================================================
        # Reshape and rename from 3 to 2 level columns (assumes columns order matches new_cols):
        new_2level_cols = [new["new"] for new in map_cols.values()]
        df.columns = pd.MultiIndex.from_tuples(
            new_2level_cols,
            names=[Lvl.GROUP, Lvl.FIELD],
        )
        # --------------------------------------------------------------
        # Used by styler for formats etc:
        col_spec_map = {
            val["new"]: val["col_spec"]
            for val in map_cols.values()
        }

        # with pd.option_context("display.max_rows", 10, "display.max_columns", None, "display.width", 0, "display.max_colwidth", None, "display.precision", 3, "display.expand_frame_repr", False): # yapf: disable
        #     logger.debug(f'RENAMED df \t= \n{df}') # yapf: disable

        return df, col_spec_map

    def _find_missing_requested_columns(
        self,
        col_requests: dict[Col, ColumnRequest],
        df: pd.DataFrame,
        df_alternatives: list[pd.DataFrame],
        # fleet: FleetType,
    ) -> pd.DataFrame:
        """Reduces df to just the requested columsn.
        If columns are missing from df, attempts to find them in the list
        of provided dataframes.
        :param col_requests: 
        :param df: e.g. df_races
        :param df_alternatives: e.g. df_analytics
        # :param fleet: 
        :returns: df with all requested columns only.

        """

        requested_cols = [req.col for req in col_requests.values()]
        missing_cols = [col for col in requested_cols if col not in df.columns]
        join_cols = [Col.RACE_NO, Col.ID]
        # if missing_cols:
        #     logger.debug(f'missing_cols \t= \n{missing_cols}') # yapf: disable

        for df_alternative in df_alternatives:
            cols_to_add = [
                col for col in missing_cols
                if col in df_alternative.columns
            ]

            if cols_to_add:
                df = df.merge(
                    df_alternative[[*join_cols, *cols_to_add]],
                    on=join_cols,
                    how="left",
                    validate="many_to_one",
                )
                missing_cols = [
                    col for col in missing_cols
                    if col not in cols_to_add
                ]

            if not missing_cols:
                break

        if missing_cols:
            logger.error("Requested columns unavailable: %s", missing_cols)
            raise ValueError(
                f"Requested columns unavailable in the dataframe or alternatives: {missing_cols}"
            )
        df = df[list(dict.fromkeys([*join_cols, *requested_cols]))] # type: ignore prevent duplicates
        return df


    # def _find_race_result_column_DEPRECATED(self, request: ColumnRequest,
    #                              df: pd.DataFrame,
    #                             fleet: FleetType):
    #     """Get the column matching request by searching the pipeline of DataFrames.
    #     The results dataframes contain mostly result data but not all inputs.
    #     So search starting at raw dataframe and finish with the dataframe provided.
    #     Result is MultiIndex ready for concat operation.
    #     df_display = pd.concat(
    #     [get_column(c) for c in requested_columns],
    #     axis=1
    #     )
    #     NOTE:
    #     This guarantees safe concatenation via pd.concat(axis=1) with no
    #     index drift or accidental row expansion (e.g. other Divisions leakage).

    #     :param request:
    #     :param df: Default index race dataframe. Must have cols [Col.ID, Col.RACE_NO]
    #     :param fleet:
    #     :returns: MultiIndex series column index = [Col.ID, Col.RACE_NO]
    #     """
    #     # TODO: Mon 21 Sep 2026 16:49:35 AEST Maybe deprecate this whole concept
    #     # and copy across desired columns instead?

    #     idx_cols = [Col.RACE_NO, Col.ID]
    #     logger.debug(f'request.col \t= {request.col}') # yapf: disable
    #     if request.col in df:
    #         logger.debug('df.set_index(idx_cols) \t= \n%s', df.set_index(idx_cols).to_string(max_rows=14, float_format=lambda x: f"{x:.3f}")) # yapf: disable
    #         return (df.set_index(idx_cols)[request.col])
    #     if request.col in self.series.race_results.scratch.df_base.columns:
    #         logger.debug('self.series.race_results.scratch \t= \n%s', self.series.race_results.scratch.df_base.to_string(max_rows=14, float_format=lambda x: f"{x:.3f}")) # yapf: disable
    #         dfb = self.series.race_results.scratch.df_base.set_index(idx_cols)
    #         return dfb[request.col]
    #     if fleet is FleetType.HANDICAP:
    #         if request.col in self.series.race_results.handicap.df_for_analysis.columns:
    #             return (self.series.race_results.handicap.df_for_analysis #
    #                     .set_index(idx_cols)[request.col])
    #     else:
    #         if request.col in self.series.race_results.scratch.df_for_analysis.columns:
    #             return (self.series.race_results.scratch.df_for_analysis #
    #                     .set_index(idx_cols)[request.col])
    #     raise ValueError(f'Column "{request.col}" not found!')



    def competitors_metrics_event(self) -> SeriesStyler:
        """
        Create a display frame from competitor event metrics with columns determined
        by table_spec.
        :param table_spec: determines columns/rows to keep.
        :returns: Rows = IDs, Columns = Metrics, Values. Ready for styling by column.
        """
        # --------------------------------------------------------------
        # Note: Metrics use Col.ID as the index:
        df_competitors = self.series.competitor_data.df.copy().set_index(Col.ID)
        df_competitor_metrics = self.series.division_series_results.analysis.df_event_metrics_by_competitor.copy()
        all_col_requests = ColumnRequest.requests(self.table_spec.all_mixed_cols)

        # logger.debug('df_competitor_metrics \t= \n%s', df_competitor_metrics.to_string(max_rows=14, float_format=lambda x: f"{x:.3f}")) # yapf: disable

        # --------------------------------------------------------------
        # Transform and rename
        out: dict[tuple[Grp, str], Any] = {}
        col_meta: dict[tuple[Grp, str], ColumnSpec | None] = {}
        for cr in all_col_requests.values():
            if cr.column_spec is None:
                continue
            if cr.col in df_competitor_metrics.columns:
                df_source = df_competitor_metrics
                group = Grp.METRIC
            elif cr.col in df_competitors.columns:
                df_source = df_competitors
                group = cr.column_spec.group # Grp.COMPETITOR
            else:
                logger.warning(f'Column {cr.col!r} not found.  Skipping...') # yapf: disable
                continue

            s_values = df_source[cr.col]
            if cr.fn_transform:
                s_values = cr.fn_transform(s_values)
            col_key = (group, cr.column_spec.display_name) # type: ignore want a unique key
            if col_key in out:
                raise ValueError(f"Duplicate column key: {col_key}.")
            #  Rename:
            out[col_key] = s_values

            # Data for the styler:
            col_meta[col_key] = cr.column_spec

        # --------------------------------------------------------------
        df_display = pd.DataFrame(out)
        df_display.columns = pd.MultiIndex.from_tuples(
            df_display.columns,
            names=[Lvl.GROUP, Lvl.FIELD]
        )
        # logger.debug('df_display \t= \n%s', df_display.to_string(max_rows=14, float_format=lambda x: f"{x:.3f}")) # yapf: disable
        # logger.debug(f'df_display.columns \t= \n{df_display.columns}')
        return SeriesStyler(df_display, self, label_meta=col_meta) # type: ignore


    def fleet_metrics_by_race(
            self,
            table_spec: HtmlTableSpec,
    ) -> SeriesStyler:
        """
        Create a display frame from fleet metrics and fleet stats with columns determined
        by table_spec.
        Table is transformed so data columns become display rows.
        :param table_spec: determines columns/rows to keep.
        :returns: Rows = metrics, Column = Metrics, R1, R2 etc ready for styling by row.

        """
        # Trigger scoring or read cache:
        # Shape is level index (Col.RACE_NO) x (Pandas Default)
        # logger.debug('self.series.division_results.analysis.df_fleet_metrics_by_race \t= \n%s', self.series.division_results.analysis.df_fleet_metrics_by_race.to_string(max_rows=14, float_format=lambda x: f"{x:.3f}")) # yapf: disable
        # logger.debug('self.series.division_results.df_fleet_stats_by_race \t= \n%s', self.series.division_results.df_fleet_stats_by_race.to_string(max_rows=14, float_format=lambda x: f"{x:.3f}")) # yapf: disable
        df = self.series.division_series_results.analysis.df_fleet_metrics_by_race.join(
            self.series.division_series_results.df_fleet_stats_by_race)
        all_col_requests = ColumnRequest.requests(table_spec.all_mixed_cols)

        # --------------------------------------------------------------
        # Transform and rename
        df_source = df
        out: dict[str, Any] = {}
        col_meta: dict[str, ColumnSpec | None] = {}
        for cr in all_col_requests.values():
            if cr.column_spec is None:
                continue
            if cr.col not in df_source.columns:
                logger.warning(f'Column {cr.col!r} not found.  Skipping...') # yapf: disable
                continue
            s_values = df_source[cr.col]
            if cr.fn_transform:
                logger.debug(f'Transform applied!') # yapf: disable
                s_values = cr.fn_transform(s_values)
            col_key = cr.column_spec.display_name # want a unique key
            if col_key in out:
                raise ValueError(f"Duplicate column key: {col_key}.")
            #  Rename:
            out[col_key] = s_values
            # Data for the styler:
            col_meta[col_key] = cr.column_spec

        # --------------------------------------------------------------
        # Note: We end up with Metric names as an index but that is fine.
        df_display = pd.DataFrame(out)
        df_display = (
            df_display
            .T
            .rename(columns=lambda r: f"R{r}")
        )
        df_display.columns.name = None # remove column level name.

        # Keep index for logic, but add a visible column
        df_display["Metric"] = df_display.index
        # Ensure it's first
        cols = ["Metric"] + [c for c in df_display.columns if c != "Metric"]
        df_display = df_display[cols]

        # logger.debug('df_display \t= \n%s', df_display.to_string(max_rows=14, float_format=lambda x: f"{x:.3f}")) # yapf: disable

        return SeriesStyler(df_display, self, label_meta=col_meta) # type: ignore

    def fleet_metrics_event(
            self,
            table_spec: HtmlTableSpec,
    ) -> SeriesStyler:
        """
        Create a display frame from fleet metrics with columns determined
        by table_spec.
        Table is transformed so data columns become display rows.
        :param table_spec: determines columns/rows to keep.
        :returns: Rows = metrics, Columns = Metrics, Values. Ready for styling by row.

        """
        # Trigger scoring or read cache:
        # Shape is level index (Col.RACE_NO) x (Pandas Default)
        df = self.series.division_series_results.analysis.df_fleet_metrics_event #.join(self.series.results.df_fleet_stats_by_race)
        df = df.T
        all_col_requests = ColumnRequest.requests(table_spec.all_mixed_cols)

        # with pd.option_context("display.max_rows", 10, "display.max_columns", None, "display.width", 0, "display.max_colwidth", None, "display.precision", 4, "display.expand_frame_repr", False): # yapf: disable
        #     logger.debug(f'df \t= \n{df}') # yapf: disable
        # logger.debug(f'col_requests \t= \n{pformat(col_requests)}') # yapf: disable
        # --------------------------------------------------------------
        # Transform and rename
        df_source = df
        out: dict[str, Any] = {}
        col_meta: dict[str, ColumnSpec | None] = {}
        for cr in all_col_requests.values():
            if cr.column_spec is None:
                continue
            if cr.col not in df_source.columns:
                logger.warning(f'Column {cr.col!r} not found.  Skipping...') # yapf: disable
                continue
            s_values = df_source[cr.col]
            if cr.fn_transform:
                s_values = cr.fn_transform(s_values)
            col_key = cr.column_spec.display_name # want a unique key
            if col_key in out:
                raise ValueError(f"Duplicate column key: {col_key}.")
            #  Rename:
            out[col_key] = s_values
            # Data for the styler:
            col_meta[col_key] = cr.column_spec

        # --------------------------------------------------------------
        df_display = pd.DataFrame(out)

        # Transform and rename race columns:
        df_display = (
            df_display
            .T
        )
        df_display.columns.name = None # remove column level name.
        # Keep index for logic, but add a visible column
        df_display["Metric"] = df_display.index
        # Ensure it's first
        cols = ["Metric"] + [c for c in df_display.columns if c != "Metric"]
        df_display = df_display[cols]

        # with pd.option_context("display.max_rows", None, "display.max_columns", None, "display.width", 0, "display.max_colwidth", None, "display.precision", 4, "display.expand_frame_repr", False): # yapf: disable
        #     logger.debug(f'df_display \t= \n{df_display}')
        # logger.debug(f'df_display.columns \t= \n{df_display.columns}')
        return SeriesStyler(df_display, self, label_meta=col_meta) # type: ignore

    def sign_on_off_event(
            self,
            series: Series,
            table_spec: HtmlTableSpec,
    ) -> SeriesStyler:
        """
        Create a display frame for a sign on/off sheet
        :param table_spec: determines columns/rows to show.
        :returns: 

        """
        df_competitors = series.competitor_data.df.copy()
        df_registered = df_competitors.loc[df_competitors[Col.REGISTERED]].copy()
        all_col_requests: dict = ColumnRequest.requests(table_spec.all_mixed_cols, df_registered)
        all_col_requests[Col.SIGN_ON] = ColumnRequest(Col.SIGN_ON)
        all_col_requests[Col.SIGN_OFF] = ColumnRequest(Col.SIGN_OFF)
        # Create new columns:
        df_registered[Col.SIGN_ON] = ""
        df_registered[Col.SIGN_OFF] = ""
        # --------------------------------------------------------------
        # Rename
        df_source = df_registered
        out: dict[tuple[Grp, str], Any] = {}
        col_meta: dict[tuple[Grp, str], ColumnSpec | None] = {}
        for cr in all_col_requests.values():
            if cr.column_spec is None:
                continue
            if cr.col not in df_source.columns:
                logger.warning(f'Column {cr.col!r} not found.  Skipping...') # yapf: disable
                continue
            group = cr.column_spec.group
            col_key = (group, cr.column_spec.display_name)
            # Rename:
            out[col_key] = df_source[cr.col]
            # Data for the styler:
            col_meta[col_key] = cr.column_spec

        # --------------------------------------------------------------
        df_display = pd.DataFrame(out)
        df_display.columns = pd.MultiIndex.from_tuples(
            df_display.columns,
            names=[Lvl.GROUP, Lvl.FIELD]
        )

        # with pd.option_context("display.max_rows", None, "display.max_columns", None, "display.width", 0, "display.max_colwidth", None, "display.precision", 4, "display.expand_frame_repr", False): # yapf: disable
        #     logger.debug(f'df_display \t= \n{df_display}')
        # logger.debug(f'df_display.columns \t= \n{df_display.columns}')
        return SeriesStyler(df_display, self, label_meta=col_meta) # type: ignore


    def competitor_info_event(
            self,
            series: Series,
            table_spec: HtmlTableSpec,
    ) -> SeriesStyler:
        """
        Create a display frame for basic Pre-Series Competitor information
        including Pre-Series Handicaps.
        TODO Maybe add divisions and teams.
        :param table_spec: determines columns/rows to show.
        :returns: 

        """
        df_competitors = series.competitor_data.df.copy()

        # Mark Zero confidence handicaps with empty cells.
        # The formatter may convert these to "Unknown" for readability.
        mask_zero_confidence = (
            df_competitors[Col.HANDICAP_CONFIDENCE_PRE_SERIES] == Confidence.ZERO)
        df_competitors.loc[mask_zero_confidence, Col.HANDICAP_PRE_SERIES] = pd.NA
        df_registered = df_competitors.loc[df_competitors[Col.REGISTERED]].copy()

        all_col_requests: dict = ColumnRequest.requests(table_spec.all_mixed_cols, df_registered)

        # Maybe create a Notes column for handwritten notes?
        # all_col_requests[Col.SIGN_ON] = ColumnRequest(Col.SIGN_ON)
        # # Create new columns:
        # df_registered[Col.SIGN_ON] = ""
        # --------------------------------------------------------------
        # Rename
        df_source = df_registered
        out: dict[tuple[Grp, str], Any] = {}
        col_meta: dict[tuple[Grp, str], ColumnSpec | None] = {}
        for cr in all_col_requests.values():
            if cr.column_spec is None:
                continue
            if cr.col not in df_source.columns:
                logger.warning(f'Column {cr.col!r} not found.  Skipping...') # yapf: disable
                continue
            if cr.transform_key:
                df_source[cr.col] = TRANSFORMS[cr.transform_key](df_source[cr.col])

            # Add column specific notes:
            desc = cr.column_spec.description # may be None
            if cr.description is not None:
                desc = cr.description # override.
            if desc is not None:
                desc = f'"{cr.column_spec.display_name}": {desc}'
                table_spec.table_notes.add(desc, note_type=NoteType.INFO_LEVEL2)
                logger.debug(f'Added desc\t= \n{desc}') # yapf: disable

            #  Rename:
            group = cr.column_spec.group
            col_key = (group, cr.column_spec.display_name)
            # Rename:
            out[col_key] = df_source[cr.col]
            # Data for the styler:
            col_meta[col_key] = cr.column_spec

        # --------------------------------------------------------------
        df_display = pd.DataFrame(out)
        df_display.columns = pd.MultiIndex.from_tuples(
            df_display.columns,
            names=[Lvl.GROUP, Lvl.FIELD]
        )

        # with pd.option_context("display.max_rows", None, "display.max_columns", None, "display.width", 0, "display.max_colwidth", None, "display.precision", 4, "display.expand_frame_repr", False): # yapf: disable
        #     logger.debug(f'df_display \t= \n{df_display}')
        # logger.debug(f'df_display.columns \t= \n{df_display.columns}')
        return SeriesStyler(df_display, self, label_meta=col_meta) # type: ignore


    def sailwave_input(
            self,
            series: Series,
            table_spec: HtmlTableSpec,
    ) -> pd.DataFrame:
        """
        Create a display frame for a sign on/off sheet
        :param table_spec: determines columns/rows to show.
        :returns: 

        """
        df_competitors = series.competitor_data.df.copy()
        df_registered = df_competitors.loc[df_competitors[Col.REGISTERED]]

        race_col_requests: dict = ColumnRequest.requests(table_spec.race_cols) # type: ignore
        df_races: pd.DataFrame = self.series.race_results.scratch.df_for_analysis

        # Requested columns only plus any missing columns:
        df_races = self._find_missing_requested_columns(race_col_requests, df_races,
                                                     [self.series.race_results.handicap.df_for_analysis,
                                                      self.series.race_results.scratch.df_base])
        df = pd.merge(
            df_registered,
            df_races,
            on=[Col.ID],
            validate="one_to_many",
        )
        df = df.astype(object).fillna("")
        df = df.map(format_time)

        # Rename map
        map_columns = {
            Col.FLEET: "Fleet",
            Col.CLASS: "Class",
            Col.YARDSTICK: "RaceRating",
            Col.SAIL_NO: "SailNo",
            Col.BOAT_NAME: "Boat",
            Col.HELM: "HelmName",
            Col.CREW: "CrewName",
            Col.CLUB: "Club",
            Col.START_DATE: "RaceDate",
            Col.RACE_NO: "RaceNo",
            Col.TIME_START_HMS: "Start",
            Col.TIME_FINISH_HMS: "Finish",
            Col.SCORING_CODE: "ScoringCode",
            Col.SCORING_PENALTY_OR_REDRESS: Col.SCORING_PENALTY_OR_REDRESS.value,
        } # yapf: disable

        df = df.rename(columns=map_columns)
        df = pd.DataFrame(df[map_columns.values()])

        # logger.debug('df \t= \n%s', df.to_string(max_rows=14, float_format=lambda x: f"{x:.3f}")) # yapf: disable
        return df



@dataclass
class SeriesDivisionView(SeriesView):
    """
    Manipulate series results to form tables suitable for styling
    then presentation.
    Columns are selected from required DataFrames, and DataFrames transformed etc
    to make DataFrame representing a table for viewing.
    A map is created mapping new (often multi-index) names back to original canonical
    names and formatting and styling information.  This map simplifys the styling step
    that follows these.
    Note: Styling cannot rename or reshape DataFrames... so all that is done here."""
    division_info: DivisionInfo

    def _add_compact_points_column(self, df_races_annotated: pd.DataFrame,
                                  fleet: FleetType) -> pd.DataFrame:
        """Add COMPACT_RACE_POINTS HTML scoring column to ``df_races_annotated`` for display
        NOTE: This is a relatively complex process with careful building of the annotation.
        We write to extra columns in df_extra_text for debugging purposes.
        :param df_races_annotated: long format (one boat result per row)
        :param fleet: 
        :returns: df_races_annotated with extra Col.POINTS_RACE_COMPACT

        """
        # with pd.option_context("display.max_rows", None, "display.max_columns", None, "display.width", 0, "display.max_colwidth", None, "display.precision", 3, "display.expand_frame_repr", False): # yapf: disable
        #     logger.debug(f'BEFORE: df_races_annotated \t= \n{df_races_annotated}') # yapf: disable

        scoring_code_col = Col.SCORING_CODE
        scoring_pen_col = Col.SCORING_PENALTY_OR_REDRESS
        her_col = Col.NOMINAL_HER
        compact_points_col = canonical(SemanticCol.POINTS_RACE_COMPACT, fleet=fleet)
        points_adjusted_col = canonical(SemanticCol.POINTS_RACE_ADJUSTED, fleet=fleet)
        time_placing_col = canonical(SemanticCol.TIME_PLACING, fleet=fleet)

        # Pandas series:
        code = df_races_annotated[scoring_code_col].astype(str)
        pen = df_races_annotated[scoring_pen_col].astype(str)
        # Masks:
        mask_code = pd.notna(df_races_annotated[scoring_code_col])
        mask_spcs = df_races_annotated[scoring_code_col].isin(SCORING_PENALTY_CODES)
        mask_her = pd.Series(False, index=df_races_annotated.index)
        mask_not_registered = df_races_annotated[Col.REGISTERED] == False

        # Initialise:
        # df_extra_text has extra columns for diagnostics/debugging:
        cols = [Col.REGISTERED, time_placing_col, points_adjusted_col, scoring_code_col]
        if fleet is FleetType.HANDICAP:
            cols.append(her_col)
        df_extra_text = pd.DataFrame(df_races_annotated[cols].copy())
        df_extra_text["EXTRA_TEXT"] = ""
        df_extra_text["MASK"] = False

        # Create result column:
        df_races_annotated[compact_points_col] = df_races_annotated[
            points_adjusted_col].astype(str)

        if fleet is FleetType.HANDICAP:
            # Masks:
            # Note: HER already factors in that this is not a fatal code like DSQ.
            mask_her = df_races_annotated[her_col]   # .fillna(False) # & mask_spcs

        # --------------------------------------------------------------
        # Four mutally exclusive cases/states:
        # Note: Must be carefull these are mutally exclusive.
        mask_fatal = mask_code & ~mask_spcs # e.g. DSQ
        mask_nopen_her = mask_her # no penalties (includes redress)
        mask_redress_her = mask_spcs & mask_her    # Redress and HER
        mask_pen_noher = mask_spcs & ~mask_her     # Penalty not HER


        # ==============================================================
        # Build text for each case/state:
        # df_extra_text has extra columns for diagnostics/debugging:

        df_extra_text.loc[mask_fatal, "EXTRA_TEXT"] = code.loc[mask_fatal]
        df_extra_text.loc[mask_fatal, "MASK"] = mask_fatal

        df_extra_text["mask_fatal_text1"] = code.loc[mask_fatal]
        df_extra_text["mask_fatal"] = mask_fatal

        # --------------------------------------------------------------
        df_extra_text.loc[mask_nopen_her, "EXTRA_TEXT"] = Code.HANDICAP_ESTABLISHMENT_RACE
        df_extra_text.loc[mask_nopen_her, "MASK"] = mask_nopen_her
        df_extra_text["mask_nopen_her_text2"] = np.where(mask_nopen_her, Code.HANDICAP_ESTABLISHMENT_RACE, "")
        df_extra_text["mask_nopen_her"] = mask_nopen_her

        # --------------------------------------------------------------
        df_extra_text.loc[mask_redress_her, "EXTRA_TEXT"] = (
            Code.HANDICAP_ESTABLISHMENT_RACE + "<br>" +
            "[" + code.loc[mask_redress_her] + "<br>= " + pen.loc[mask_redress_her].astype(str) + "]")
        df_extra_text.loc[mask_redress_her, "MASK"] = mask_redress_her

        df_extra_text["mask_redress_her_text3"] = (
            Code.HANDICAP_ESTABLISHMENT_RACE + "<br>" +
            "[" + code.loc[mask_redress_her] + "<br>= " + pen.loc[mask_redress_her].astype(str) + "]"
        )
        df_extra_text["mask_redress_her"] = mask_redress_her

        # --------------------------------------------------------------
        df_extra_text.loc[mask_pen_noher, "EXTRA_TEXT"] = (
            "[" + code.loc[mask_pen_noher] + "<br>= " + pen.loc[mask_pen_noher].astype(str) + "]")
        df_extra_text.loc[mask_pen_noher, "MASK"] = mask_pen_noher

        df_extra_text["mask_pen_noher_text4"] = (
            "[" + code.loc[mask_pen_noher] + "<br>= " + pen.loc[mask_pen_noher].astype(str) + "]"
        )
        df_extra_text["mask_pen_noher"] = mask_pen_noher

        # --------------------------------------------------------------
        # Append Code.DID_NOT_REGISTER where applicable:
        # Note: Different/opposite args to np.where()!
        df_extra_text.loc[mask_not_registered, "EXTRA_TEXT"] = (
            df_extra_text.loc[mask_not_registered, "EXTRA_TEXT"].where(
                df_extra_text.loc[mask_not_registered, "EXTRA_TEXT"].eq(""),
                df_extra_text.loc[mask_not_registered, "EXTRA_TEXT"] + "<br>"
            )
            + Code.DID_NOT_REGISTER
        )

        # --------------------------------------------------------------
        df_extra_text["EXTRA_TEXT"] = np.where(
            df_extra_text["EXTRA_TEXT"].eq(""), "", "<br>" + df_extra_text["EXTRA_TEXT"])

        # Only append where extra_text is not NA:
        df_races_annotated[compact_points_col] = (
            df_races_annotated[compact_points_col].fillna("").astype(str)
            + df_extra_text["EXTRA_TEXT"].fillna("").astype(str)
        )

        # --------------------------------------------------------------
        # with pd.option_context("display.max_rows", 20, "display.max_columns", None, "display.width", 0, "display.max_colwidth", None, "display.precision", 3, "display.expand_frame_repr", False): # yapf: disable
        #     logger.debug(f'df_extra_text \t= \n{df_extra_text}') # yapf: disable
        # with pd.option_context("display.max_rows", None, "display.max_columns", None, "display.width", 0, "display.max_colwidth", None, "display.precision", 3, "display.expand_frame_repr", False): # yapf: disable
        #     logger.debug(f'AFTER: df_races_annotated \t= \n{df_races_annotated}') # yapf: disable

        return df_races_annotated



    def race_results(self) -> SeriesStyler:  # pd.DataFrame:
        """
        Combines race-by-race and competitor info for display.
        Adjust competitors to be multi-index and join with
        pivoted race data so races appear side-by-side
        Usage:
            for race_num in df_pivot.columns.levels[0]:
               col_tuples = [col for col in df_pivot.columns if col[0] == race_num]
        NOTE: PIVOT REQUIRES UNIQUE NAMES!!
        :returns: Multi-index results ID x (GROUP, FIELD) with competitors and races ready for styling.

        """
        table_spec = self.table_spec
        # --------------------------------------------------------------
        df_competitors = self.series.competitor_data.df.copy()
        df_registered_competitors = df_competitors.set_index(Col.ID)

        df_races = self.df_races_scored.copy()
        df_races = self._add_compact_points_column(df_races, fleet=self.table_spec.fleet)

        competitor_col_requests = ColumnRequest.requests(table_spec.competitor_cols or [], df=df_registered_competitors)
        race_col_requests = ColumnRequest.requests(table_spec.race_cols or [])
        series_col_requests = ColumnRequest.requests((table_spec.series_cols_lhs or []) + (table_spec.series_cols_rhs or []))
        all_col_requests = ColumnRequest.requests(table_spec.all_mixed_cols)

        df_races = self._find_missing_requested_columns(race_col_requests, df_races,
                                     [self.series.race_results.handicap.df_for_analysis])
        # logger.debug('df_races \t= \n%s', df_races.to_string(max_rows=14, float_format=lambda x: f"{x:.3f}")) # yapf: disable

        # --------------------------------------------------------------
        scoring_codes = set()   # ensures unique contents.
        if Col.SCORING_CODE in self.df_races_scored.columns:
            scoring_codes = set(self.df_races_scored[Col.SCORING_CODE].dropna().unique())
        if (table_spec.fleet is FleetType.HANDICAP
            and bool(self.df_races_scored[Col.NOMINAL_HER].any())):
            scoring_codes.add(Code.HANDICAP_ESTABLISHMENT_RACE)
        if  bool(self.df_races_scored[Col.REGISTERED].eq(False).any()):
            scoring_codes.add(Code.DID_NOT_REGISTER)
        if scoring_codes:
            table_spec.table_notes.add_score_code_help(sorted(scoring_codes), line_limit=0,)
        # --------------------------------------------------------------

        # logger.debug(f'table_spec.competitor_cols \t= \n{table_spec.competitor_cols}') # yapf: disable
        # logger.debug(f'competitor_col_requests \t= \n{competitor_col_requests}') # yapf: disable
        # --------------------------------------------------------------
        # Transform column data and add column notes but don't rename
        for cr in race_col_requests.values():
            if cr.column_spec is None:
                continue
            if cr.col not in df_races.columns:
                logger.warning(f'Column {cr.col!r} not found.  Skipping...') # yapf: disable
                continue
            if cr.fn_transform:
                # Transform:
                df_races[cr.col] = cr.fn_transform(df_races[cr.col])

            # Add column specific notes:
            desc = cr.column_spec.description # may be None
            if cr.description is not None:
                desc = cr.description # override.
            if desc is not None:
                desc = f'"{cr.column_spec.display_name}": {desc}'
                table_spec.table_notes.add(desc, note_type=NoteType.INFO_LEVEL2)
                logger.debug(f'Added desc\t= \n{desc}') # yapf: disable
                # if cr.description is not None:
                #     desc = cr.description
                # elif cr.column_spec is not None:
                #     desc = cr.column_spec.description # may be None
                # else:
                #     desc = None
                # if desc is not None:
                #     desc = f'"{cr.column_spec.display_name}": {desc}'
                #     table_spec.table_notes.add(desc, note_type=NoteType.INFO_LEVEL2)
                #     # logger.debug(f'Added desc\t= \n{desc}') # yapf: disable

        #logger.debug('df_races \t= \n%s', df_races.to_string(max_rows=60, float_format=lambda x: f"{x:.3f}")) # yapf: disable
        # --------------------------------------------------------------
        # Create a new Race NO combining number and RACE_NAME, e.g., R1<br>CC1
        # No dangling <br> if Col.RACE_NAME is empty.
        df_races[Col.RACE_DISPLAY_NAME] = (
            RACE_DISPLAY_HEADER_PREFIX +       # usually "R"
            df_races[Col.RACE_NO].astype("string")
            + df_races[Col.RACE_NAME].astype("string") #
            .where(df_races[Col.RACE_NAME].notna(), "")
            .radd(RACE_DISPLAY_HEADER_SEPARATOR) # usually "<br>"
        )
        map_race_no_to_text: dict[int, str] = dict(
            zip(df_races[Col.RACE_NO], df_races[Col.RACE_DISPLAY_NAME]))

        # --------------------------------------------------------------
        # Convert to wide format with only the columns we want to display:
        # Index (Field, RACE_NO):
        df_reset = df_races.reset_index()
        # Note: This sorts on Col.RACE_NO
        df_race_wide = df_reset.pivot_table(
            index=Col.ID,
            columns=Col.RACE_NO,
            values=race_col_requests.keys(),
            aggfunc="first",
            dropna=False,  # VITAL! preserve all columns
            # sort=False,    # default is sort on Col.RACE_NO
        )  # Now access by tuple (Field, RACE_NO)

        # Convert Col.RACE_NO to a text description, e.g. "R1<br>CC1"
        df_race_wide = df_race_wide.rename(
            columns=map_race_no_to_text,
             level=Col.RACE_NO,
        )

        #logger.debug('df_race_wide \t= \n%s', df_race_wide.to_string(max_rows=14, float_format=lambda x: f"{x:.3f}")) # yapf: disable
        # --------------------------------------------------------------
        # Create 3-level multi-index using canonical column names:
        df_race_3level = df_race_wide
        new_cols = []
        for col, race_no in df_race_3level.columns:
            new_col = (Grp.RACE, race_no, col)
            new_cols.append(new_col)
        df_race_3level.columns = pd.MultiIndex.from_tuples(
            new_cols,
            names=[Lvl.GROUP, Lvl.RACE, Lvl.FIELD],
        )


        # Tidy for viewing:
        # df_race_3level = df_race_3level.sort_index(axis=1, level=[Lvl.GROUP, Lvl.RACE])

        df_competitor_3level = self._convert_to_three_level_dataframe(
            df_registered_competitors, competitor_col_requests)

        # --------------------------------------------------------------
        # Scores
        df_scores = self.df_series_scores.copy()
        assert df_scores[Col.ID].is_unique, 'Values in "Col.ID" aren\'t unique!'
        df_scores = df_scores.set_index(Col.ID, drop=False).sort_index()
        df_series_3level = self._convert_to_three_level_dataframe(
            df_scores, series_col_requests)

        # logger.debug('df_race_3level \t= \n%s', df_race_3level.to_string(max_rows=20, float_format=lambda x: f"{x:.3f}")) # yapf: disable
        # logger.debug('df_competitor_3level \t= \n%s', df_competitor_3level.to_string(max_rows=14, float_format=lambda x: f"{x:.3f}")) # yapf: disable
        # logger.debug('df_series_3level \t= \n%s', df_series_3level.to_string(max_rows=14, float_format=lambda x: f"{x:.3f}")) # yapf: disable

        # --------------------------------------------------------------
        # Join (Use join because df_scores has more boats):
        df_display = df_race_3level.join(df_competitor_3level, how="left")
        df_display = df_display.join(df_series_3level, how="left")
        # Sort on rank:
        rank_scores_col = canonical(SemanticCol.RANK_SERIES, fleet=self.table_spec.fleet)
        rank_col = (COLUMN_SPECS[rank_scores_col].group, np.nan, rank_scores_col)
        if rank_col in df_display.columns:
            df_display = df_display.sort_values(rank_col)

        # --------------------------------------------------------------
        # Clean up:
        df_display, col_spec_map = self._reorder_and_rename_columns(df_display,
                                                                   race_col_requests, table_spec)
        # --------------------------------------------------------------
        # Safety not to get empty columns that confuses styler.
        df_display.columns = df_display.columns.remove_unused_levels() # pyright: ignore

        # logger.debug('df_display \t= \n%s', df_display.to_string(max_rows=14, float_format=lambda x: f"{x:.3f}")) # yapf: disable
        # logger.debug(f'df_display.types \t= \n{df_display.dtypes}')
        # logger.debug(f'df_display.columns \t= \n{df_display.columns}') # yapf: disable

        return SeriesStyler(df_display, self, label_meta=col_spec_map) # type: ignore



def build_division_series_views(series: Series, table_spec: HtmlTableSpec) -> list[SeriesDivisionView]:
    """Build views for each division.
    NOTE: There are no separate division calculations, only views of the complete results.
    :param series: 
    :param table_spec: 
    :returns: 
    """
    if table_spec.fleet is FleetType.HANDICAP:
        series_results = series.division_series_results.handicap
        df_races = series_results.final.df_races_scored
    else:
        series_results = series.division_series_results.scratch
        df_races = series_results.final.df_races_scored

        # logger.debug('df_races \t= \n%s', df_races.to_string(max_rows=40, float_format=lambda x: f"{x:.3f}")) # yapf: disable
        # logger.debug('series.race_results.handicap.df_for_analysis \t= \n%s', series.race_results.handicap.df_for_analysis.to_string(max_rows=40, float_format=lambda x: f"{x:.3f}")) # yapf: disable

        # --------------------------------------------------------------
        # Columns we may want in df_races:
        # logger.warning('FIXME: WIP')
        # analytics_cols = [Col.PERFORMANCE_RACE_SCRATCH, Col.HANDICAP_POST_SERIES, Col.TIME_ELAPSED_HMS, Col.TIME_ELAPSED_RAW,]
        # # Even though indexes match this is safer:
        # df_races = df_races.merge(
        #     series.race_results.handicap.df_for_analysis[[Col.RACE_NO, Col.ID, *analytics_cols]],
        #     on=[Col.RACE_NO, Col.ID],
        #     how="left",
        #     validate="many_to_one", # many repeats of Col.RACE_NO, Col.ID in df_races due to Divisions.
        # )

    df_scores = series_results.final.df_series_scores

    groups_races = df_races.groupby([Col.DIVISION_TYPE, Col.DIVISION])
    groups_scores = df_scores.groupby([Col.DIVISION_TYPE, Col.DIVISION])

    # grouped_str = "\n\n".join(
    #     f"{group_name}:\n{df_group.to_string(max_rows=14, float_format=lambda x: f'{x:.3f}')}"
    #     for group_name, df_group in groups_races)
    # logger.debug("groups_races =\n%s", grouped_str)
    # logger.debug("groups_races group names = %s", list(groups_races.groups))
    # --------------------------------------------------------------

    views = []
    # Note: key = (division_type, division)
    for key, df_r in groups_races:
        df_s = groups_scores.get_group(key) if key in groups_scores.groups else None

        views.append(
            SeriesDivisionView(
                series=series,
                df_races_scored=df_r,
                df_series_scores=df_s, #  type: ignore
                table_spec=table_spec,
                division_info=DivisionInfo(type_raw=str(key[0]), name_raw=str(key[1])), # type: ignore
            )
        )

    return views

@dataclass
class SeriesTeamView(SeriesView):
    """
    Manipulate series results to form tables suitable for styling
    then presentation.
    Columns are selected from required DataFrames, and DataFrames transformed etc
    to make DataFrame representing a table for viewing.
    A map is created mapping new (often multi-index) names back to original canonical
    names and formatting and styling information.  This map simplifys the styling step
    that follows these.
    Note: Styling cannot rename or reshape DataFrames... so all that is done here."""


    def _add_compact_points_column(self, df_races_annotated: pd.DataFrame,
                                  fleet: FleetType) -> pd.DataFrame:
        """Add COMPACT_RACE_POINTS HTML scoring column to ``df_races_annotated`` for display
        NOTE: This is a relatively complex process with careful building of the annotation.
        We write to extra columns in df_extra_text for debugging purposes.
        :param df_races_annotated: long format (one boat result per row)
        :param fleet: 
        :returns: df_races_annotated with extra Col.POINTS_RACE_COMPACT

        """
        # with pd.option_context("display.max_rows", None, "display.max_columns", None, "display.width", 0, "display.max_colwidth", None, "display.precision", 3, "display.expand_frame_repr", False): # yapf: disable
        #     logger.debug(f'BEFORE: df_races_annotated \t= \n{df_races_annotated}') # yapf: disable

        # scoring_code_col = Col.SCORING_CODE
        # scoring_pen_col = Col.SCORING_PENALTY_OR_REDRESS
        # her_col = Col.NOMINAL_HER
        compact_points_col = canonical(SemanticCol.POINTS_RACE_COMPACT, fleet=fleet)
        points_race_team_col = canonical(SemanticCol.POINTS_RACE_TEAM_TOTAL, fleet=fleet)
        # time_placing_col = canonical(SemanticCol.TIME_PLACING, fleet=fleet)

        # Pandas series:
        # code = df_races_annotated[scoring_code_col].astype(str)
        # pen = df_races_annotated[scoring_pen_col].astype(str)
        # Masks:
        # mask_code = pd.notna(df_races_annotated[scoring_code_col])
        # mask_spcs = df_races_annotated[scoring_code_col].isin(SCORING_PENALTY_CODES)
        # mask_her = pd.Series(False, index=df_races_annotated.index)
        # mask_not_registered = df_races_annotated[Col.REGISTERED] == False

        # Initialise:
        # df_extra_text has extra columns for diagnostics/debugging:
        cols = [points_race_team_col]
        # if fleet is FleetType.HANDICAP:
        #     cols.append(her_col)
        df_extra_text = pd.DataFrame(df_races_annotated[cols].copy())
        df_extra_text["EXTRA_TEXT"] = ""
        df_extra_text["MASK"] = False

        # Create result column:
        df_races_annotated[compact_points_col] = df_races_annotated[
            points_race_team_col].astype(str)


        # --------------------------------------------------------------
        df_extra_text["EXTRA_TEXT"] = np.where(
            df_extra_text["EXTRA_TEXT"].eq(""), "", "<br>" + df_extra_text["EXTRA_TEXT"])

        # Only append where extra_text is not NA:
        df_races_annotated[compact_points_col] = (
            df_races_annotated[compact_points_col].fillna("").astype(str)
            + df_extra_text["EXTRA_TEXT"].fillna("").astype(str)
        )

        # --------------------------------------------------------------
        # with pd.option_context("display.max_rows", 20, "display.max_columns", None, "display.width", 0, "display.max_colwidth", None, "display.precision", 3, "display.expand_frame_repr", False): # yapf: disable
        #     logger.debug(f'df_extra_text \t= \n{df_extra_text}') # yapf: disable
        # with pd.option_context("display.max_rows", None, "display.max_columns", None, "display.width", 0, "display.max_colwidth", None, "display.precision", 3, "display.expand_frame_repr", False): # yapf: disable
        #     logger.debug(f'AFTER: df_races_annotated \t= \n{df_races_annotated}') # yapf: disable


        return df_races_annotated

    # def _format_team_points(self, values: list[float]) -> str:
    #     if pd.isna(values):
    #         logger.error(f"Can't have an empty list here!") # yapf: disable
    #         return ""
    #     return "[" + ", ".join(f"{value:.1f}" for value in values) + "]"

    def race_results(self) -> SeriesStyler:  # pd.DataFrame:
        """
        Combines race-by-race and team info for display.
        Adjust competitors to be multi-index and join with
        pivoted race data so races appear side-by-side.
        Usage:
            for race_num in df_pivot.columns.levels[0]:
               col_tuples = [col for col in df_pivot.columns if col[0] == race_num]
        NOTE: PIVOT REQUIRES UNIQUE NAMES!!
        Note: in a team context all team competitors are registered, so no registered checks are required here!
        :returns: Multi-index results ID x (GROUP, FIELD) with competitors and races ready for styling.

        """
        table_spec = self.table_spec
        # --------------------------------------------------------------
        df_teams = self.series.competitor_data.df_teams.copy()
        df_races = self.df_races_scored.copy()
        df_scores = self.df_series_scores.copy()

        # --------------------------------------------------------------
        competitor_col_requests = ColumnRequest.requests(table_spec.competitor_cols or [], df=None)
        race_col_requests = ColumnRequest.requests(table_spec.race_cols or [])
        series_col_requests = ColumnRequest.requests((table_spec.series_cols_lhs or []) + (table_spec.series_cols_rhs or []))
        all_col_requests = ColumnRequest.requests(table_spec.all_mixed_cols)

        # logger.debug('df_races       \t= \n%s', df_races.map(repr).to_string(max_rows=100, float_format=lambda x: f"{x:.3f}")) # yapf: disable
        # logger.debug("df_races[Col.BOAT_NAMES_TEAM]:\n%s", df_races[Col.BOAT_NAMES_TEAM].map(repr).to_string())
        # logger.debug('self.df_scores \t= \n%s', self.df_scores.to_string(max_rows=20, float_format=lambda x: f"{x:.3f}")) # yapf: disable
        #logger.debug(f'table_spec.race_cols \t= \n{table_spec.race_cols}') # yapf: disable

        # --------------------------------------------------------------
        # Transform and add column notes but don't rename
        for cr in all_col_requests.values():
            if cr.column_spec is None:
                continue
            if cr.col not in df_races.columns:
                logger.warning(f'Column {cr.col!r} not found.  Skipping...') # yapf: disable
                continue
            # transform_specs = COLUMN_TRANSFORM_SPECS.get(req.col)
            if cr.transform_key:
                # Transform:
                df_races[cr.col] = TRANSFORMS[cr.transform_key](df_races[cr.col])

            # Add column specific notes:
            desc = cr.column_spec.description # may be None
            if cr.description is not None:
                desc = cr.description # override.
            if desc is not None:
                desc = f'"{cr.column_spec.display_name}": {desc}'
                table_spec.table_notes.add(desc, note_type=NoteType.INFO_LEVEL2)
                logger.debug(f'Added desc\t= \n{desc}') # yapf: disable
                # display_name, col_spec, _ = resolve_column_spec(col, all_col_requests)
                # if cr.description is not None:
                #     desc = cr.description
                # elif col_spec is not None:
                #     desc = col_spec.description # may be None
                # else:
                #     desc = None
                # if desc is not None:
                #     desc = f'"{display_name}": {desc}'
                #     table_spec.table_notes.add(desc, note_type=NoteType.INFO_LEVEL2)
                #     logger.debug(f'Added desc\t= \n{desc}') # yapf: disable
            # else:
            #     logger.warning(f'Column {cr.col!r} not found.  Skipping...') # yapf: disable
        # --------------------------------------------------------------
        # Create a new Race NO combining number and RACE_NAME, e.g., R1<br>CC1
        # No dangling <br> if Col.RACE_NAME is empty.
        df_races[Col.RACE_NO] = (
            RACE_DISPLAY_HEADER_PREFIX +       # usually "R"
            df_races[Col.RACE_NO].astype("string")
            + df_races[Col.RACE_NAME].astype("string") #
            .where(df_races[Col.RACE_NAME].notna(), "")
            .radd(RACE_DISPLAY_HEADER_SEPARATOR) # usually "<br>"
        )
        # logger.debug('df_races \t= \n%s', df_races.to_string(max_rows=14, float_format=lambda x: f"{x:.3f}")) # yapf: disable

        # --------------------------------------------------------------
        # Safety.  An empty value creates an empty column label after pivot.
        # races_cols = [c for c in races_cols if c and c.strip()]
        # --------------------------------------------------------------
        df_reset = df_races.reset_index()
        # Index (Field, RACE_NO):
        df_race_wide = df_reset.pivot_table(
            index=Col.TEAM_NAME,
            columns=Col.RACE_NO,
            values=race_col_requests.keys(),
            aggfunc="first",
            dropna=False  # VITAL! preserve all columns
        )  # Now access by tuple (Field, RACE_NO)

        # logger.debug('df_race_wide \t= \n%s', df_race_wide.to_string(max_rows=14, float_format=lambda x: f"{x:.3f}")) # yapf: disable
        # logger.debug(f'df_race_wide.types \t= \n{df_race_wide.dtypes}') # or df.dtypes["A"]

        # --------------------------------------------------------------
        # Create 3-level multi-index using canonical column names:
        df_race_3level = df_race_wide
        new_cols = []
        for col, race_no in df_race_3level.columns:
            new_col = (Grp.RACE, race_no, col)
            new_cols.append(new_col)
        df_race_3level.columns = pd.MultiIndex.from_tuples(
            new_cols,
            names=[Lvl.GROUP, Lvl.RACE, Lvl.FIELD],
        )
        # Tidy for viewing:
        df_race_3level = df_race_3level.sort_index(axis=1, level=[Lvl.GROUP, Lvl.RACE])

        df_teams[Col.TEAM_NAME] = df_teams.index # our index is also an important column
        df_competitor_3level = self._convert_to_three_level_dataframe(
            df_teams, competitor_col_requests)

        # ==============================================================
        # Scores
        assert df_scores[Col.TEAM_NAME].is_unique, 'Values in "Col.TEAM" aren\'t unique!'
        df_scores = df_scores.set_index(Col.TEAM_NAME, drop=False).sort_index()
        df_series_3level = self._convert_to_three_level_dataframe(
            df_scores, series_col_requests)

        # logger.debug('df_teams \t= \n%s', df_teams.to_string(max_rows=14, float_format=lambda x: f"{x:.3f}")) # yapf: disable
        # logger.debug('df_competitor_3level \t= \n%s', df_competitor_3level.to_string(max_rows=14, float_format=lambda x: f"{x:.3f}")) # yapf: disable
        # logger.debug('df_series_3level     \t= \n%s', df_series_3level.to_string(max_rows=14, float_format=lambda x: f"{x:.3f}")) # yapf: disable

        # --------------------------------------------------------------
        # Join (Use join because df_scores has more boats):
        df_display = df_race_3level.join(df_competitor_3level, how="left")
        df_display = df_display.join(df_series_3level, how="left")
        # Sort on rank:
        rank_scores_col = canonical(SemanticCol.RANK_SERIES_TEAM_PLACING, fleet=self.table_spec.fleet)
        rank_col = (COLUMN_SPECS[rank_scores_col].group, np.nan, rank_scores_col)
        if rank_col in df_display.columns:
            df_display = df_display.sort_values(rank_col)

        # --------------------------------------------------------------
        # Clean up:
        df_display, col_spec_map = self._reorder_and_rename_columns(df_display,
                                                                    race_col_requests, table_spec,
                                                                    is_team=True)
        # --------------------------------------------------------------
        # Safety not to get empty columns that confuses styler.
        df_display.columns = df_display.columns.remove_unused_levels() # pyright: ignore

        # logger.debug('df_display \t= \n%s', df_display.to_string(max_rows=14, float_format=lambda x: f"{x:.3f}")) # yapf: disable
        # logger.debug(f'df_display.types \t= \n{df_display.dtypes}')
        # logger.debug(f'df_display.columns \t= \n{df_display.columns}') # yapf: disable

        return SeriesStyler(df_display, self, label_meta=col_spec_map) # type: ignore

    def end_of_series_results_event(self) -> SeriesStyler:
        """
        Create a display frame from end of series team results with columns determined
        by table_spec.
        :param table_spec: determines columns/rows to show.
        :returns: Rows = IDs, Columns = Metrics, Values. Ready for styling by column.
        """
        # --------------------------------------------------------------
        # Note: Metrics use Col.ID as the index:
        # logger.debug('self.series.competitor_data.df \t= \n%s', self.series.competitor_data.df.to_string(max_rows=14, float_format=lambda x: f"{x:.3f}")) # yapf: disable
        # logger.debug('self.series.competitor_data.df_teams \t= \n%s', self.series.competitor_data.df_teams.to_string(max_rows=14, float_format=lambda x: f"{x:.3f}")) # yapf: disable

        df_teams = self.series.competitor_data.df_teams.copy().set_index(Col.TEAM_NAME, drop=False)
        df_series_scores = self.df_series_scores.copy().set_index(Col.TEAM_NAME)
        pts_team_list_col = canonical(
            SemanticCol.POINTS_SERIES_TEAM_EOS_NET_LIST, self.table_spec.fleet)

        all_col_requests = ColumnRequest.requests(self.table_spec.all_mixed_cols)

        # logger.debug('df_teams \t= \n%s', df_teams.to_string(max_rows=14, float_format=lambda x: f"{x:.3f}")) # yapf: disable
        # logger.debug('df_series_scores \t= \n%s', df_series_scores.to_string(max_rows=14, float_format=lambda x: f"{x:.3f}")) # yapf: disable

        # --------------------------------------------------------------
        # Reorder IDs and points list to match IDS_TEAM in df_teams for display:
        logger.warning('FIXME: 2026-10-18 16:25 ids = df_series_scores.at[team_name, Col.IDS_TEAM] can throw a Col.IDS_TEAM key error!')
        for _, row in df_teams.iterrows():
            team_name = row[Col.TEAM_NAME]
            team_ids = row[Col.IDS_TEAM]
            ids = df_series_scores.at[team_name, Col.IDS_TEAM]
            points = df_series_scores.at[team_name, pts_team_list_col]
            points_by_id = {
                boat_id: score
                for boat_id, score in zip(ids, points) if not pd.isna(boat_id)}
            ordered_points = [
                points_by_id[boat_id]
                for boat_id in team_ids if not pd.isna(boat_id)]
            # Retain existing missing-ID scores.
            ordered_points += [score for boat_id, score in zip(ids, points) if pd.isna(boat_id)]
            df_series_scores.at[team_name, Col.IDS_TEAM] = team_ids
            df_series_scores.at[team_name, pts_team_list_col] = ordered_points
        # --------------------------------------------------------------
        # Transform and rename
        out: dict[tuple[Grp, str], Any] = {}
        col_meta: dict[tuple[Grp, str], ColumnSpec | None] = {}
        for cr in all_col_requests.values():
            if cr.column_spec is None:
                continue
            if cr.col in df_series_scores.columns:
                df_source = df_series_scores
                group = cr.column_spec.group
            elif cr.col in df_teams.columns:
                df_source = df_teams
                group = cr.column_spec.group # Grp.COMPETITOR
            else:
                logger.warning(f'Column {cr.col!r} not found.  Skipping...') # yapf: disable
                continue

            s_values = df_source[cr.col]
            if cr.fn_transform:
                s_values = cr.fn_transform(s_values)
            col_key = (group, cr.column_spec.display_name) # want a unique key
            if col_key in out:
                raise ValueError(f"Duplicate column key: {col_key}.")

            #  Rename:
            out[col_key] = s_values
            # Data for the styler:
            col_meta[col_key] = cr.column_spec

        # --------------------------------------------------------------
        df_display = pd.DataFrame(out)
        df_display.columns = pd.MultiIndex.from_tuples(
            df_display.columns,
            names=[Lvl.GROUP, Lvl.FIELD]
        )
        # logger.debug('df_display \t= \n%s', df_display.to_string(max_rows=14, float_format=lambda x: f"{x:.3f}")) # yapf: disable
        # logger.debug(f'df_display.columns \t= \n{df_display.columns}')
        return SeriesStyler(df_display, self, label_meta=col_meta) # type: ignore
