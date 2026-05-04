import logging
import sys
from dataclasses import dataclass
from pprint import pformat

import numpy as np
import pandas as pd

from ..columns.canonical import Col, Grp, Lvl
from ..columns.column_spec import (COLUMN_SPECS, COLUMN_TRANSFORM_SPECS,
                                   TRANSFORMS,
                                   rename_canonical_to_two_level_display)
from ..columns.semantic import SemanticCol, canonical
from ..series import Series
from ..utils import FleetType
from .exporters.html_tables import HtmlTableSpec, apply_column_kinds
from .series_styler import SeriesStyler

# ##############################################################
logger = logging.getLogger(__name__)
handler = logging.StreamHandler(sys.stdout)
formatter_str: str = '%(levelname)-8s:%(filename)-15s:%(lineno)4d: %(funcName)-12s: %(message)s'
formatter = logging.Formatter(formatter_str)
handler.setFormatter(formatter)
logger.addHandler(handler)
logger.setLevel(logging.DEBUG)  # DEBUG, INFO, WARNING, ERROR

# ##############################################################


@dataclass(frozen=True)
class DivisionInfo:
    """
    These are ways to identify can describe divisions so we can create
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
    e.g. Merge race data then pivot to wide format."""
    series: Series
    df_races: pd.DataFrame
    df_scores: pd.DataFrame
    division_info: DivisionInfo
    table_spec: HtmlTableSpec

    def convert_to_three_level_dataframe(
        self,
        df: pd.DataFrame,
        cols: list[Col],
    ) -> pd.DataFrame:
        """Convert a MultiIndex DataFrame of two column levels to three levels.
        e.g. (FIELD) to (Lvl.GROUP, Lvl.RACE, Lvl.FIELD)

        :param df: single header level (FIELD)
        :param cols: List of columns
        :returns: df: 3 header level (Lvl.GROUP, Lvl.RACE, Lvl.FIELD)
        """
        df = df.copy()
        # keep only columns that actually exist, and preserve order
        cols_in_df = [c for c in cols if c in df.columns]
        df = df.loc[:, cols_in_df]
        df.columns = pd.MultiIndex.from_tuples(
            [(COLUMN_SPECS[col].group, np.nan, col) for col in cols_in_df],
            names=[Lvl.GROUP, Lvl.RACE, Lvl.FIELD],
        )
        return df

    def reorder_columns(
        self,
        df: pd.DataFrame,
        competitor_cols: list[str],
        races_cols: list[str],
        table_spec: HtmlTableSpec,
    ) -> pd.DataFrame:
        """Reorder display DataFrame columns according to table_spec.
        :param df: display multi-index 3-level dataframe 
        :param competitor_cols: in order
        :param races_cols: in order
        :param table_spec: other columns in order
        :returns: 
        """
        # Get the non_race_val to use:
        #race_level_vals = df.columns.get_level_values(Lvl.RACE)
        # First nan-like value if found, else np.nan. pd.isna matches none, np.nan etc:
        #non_race_val = next((v for v in race_level_vals if not pd.isna(v)), np.nan)
        non_race_val = np.nan
        #
        lhs_block_cols: list[tuple] = [
            (Grp.SERIES, non_race_val, col)
            for col in table_spec.series_cols_lhs or []
        ]
        rhs_block_cols: list[tuple] = [
            (Grp.SERIES, non_race_val, col)
            for col in table_spec.series_cols_rhs or []
        ]
        competitor_block_cols: list[tuple] = [
            (Grp.COMPETITOR, non_race_val, col) for col in competitor_cols
        ]
        # --------------------------------------------------------------
        # Create tuples for race blocks:
        cols = df.columns
        mask_races = (cols.get_level_values(Lvl.GROUP) == Grp.RACE)
        race_vals = cols[mask_races].get_level_values(Lvl.RACE).unique()
        ordered_races = sorted(r for r in race_vals if pd.notna(r))
        race_blocks_cols = [(Grp.RACE, r, col) for r in ordered_races
                            for col in races_cols]
        # --------------------------------------------------------------
        new_cols = lhs_block_cols + competitor_block_cols + race_blocks_cols + rhs_block_cols

        # --------------------------------------------------------------
        # Make sure everything matches for column renaming:
        # df.columns = pd.MultiIndex.from_tuples([
        #     (str(g), float(r), str(f)) for (g, r, f) in df.columns],
        #                                        names=[Lvl.GROUP, Lvl.RACE, Lvl.FIELD])

        # new_cols = pd.MultiIndex.from_tuples([
        #      # (g.value if isinstance(g, Grp) else g, r, f.value if isinstance(f, Col) else f)
        #      (str(g), float(r), str(f)) for (g, r, f) in new_cols
        #  ],
        #                                         names=[Lvl.GROUP, Lvl.RACE, Lvl.FIELD])
        df_set = {tuple(map(str, c)) for c in df.columns}
        new_set = {tuple(map(str, c)) for c in new_cols}
        missing = new_set - df_set
        if missing:
            logger.debug(f'missing \t= \n{pformat(missing)}') # yapf: disable
        assert not missing, f"Missing columns: {missing}!"
        df = df.reindex(columns=new_cols)
        # with pd.option_context("display.max_rows", 10, "display.max_columns", None, "display.width", 0, "display.max_colwidth", None, "display.precision", 3, "display.expand_frame_repr", False): # yapf: disable
        #     logger.debug(f'df \t= \n{df}') # yapf: disable
        return df

    def collapse_and_rename_race_columns(self, df)-> pd.DataFrame:
        """Collapse 3-level multi-index levels=(GROUP, RACE_NO, FIELD) columns
        to 2-level (RACE_NO, FIELD) where RACE_NO is now R1, R2 etc.
        All columns headers are renamed to their display names.
        Note: At Lvl.FIELD these may not be unique. But (Lvl.GROUP, Lvl.FIELD)
        should be unique.
        :param df: 3-level multi-index
        :returns: 2-level multi-index where RACE_NO is now R1, R2 etc.
        """
        new_cols = []
        # NOTE: field should be the unique canonical name.
        for group, race_no, field in df.columns:
            new_name: tuple[str,str] = rename_canonical_to_two_level_display(field)
            if group == Grp.RACE:
                new_cols.append((f"R{race_no:.0f}", new_name[1]))
            else:
                new_cols.append(new_name)
        df.columns = pd.MultiIndex.from_tuples(new_cols,
                                               names=[Lvl.GROUP, Lvl.FIELD])
        # with pd.option_context("display.max_rows", 10, "display.max_columns", None, "display.width", 0, "display.max_colwidth", None, "display.precision", 3, "display.expand_frame_repr", False): # yapf: disable
        #     logger.debug(f'df \t= \n{df}') # yapf: disable
        return df

    def add_compact_points_column(self, df_races_annotated: pd.DataFrame,
                                  fleet: FleetType) -> pd.DataFrame:
        """Add COMPACT_RACE_POINTS HTML scoring column to ``df_races_annotated`` for display
        :param df_races_annotated: 
        :param fleet: 
        :returns: 

        """
        scoring_code_col = Col.SCORING_CODE
        compact_points_col = canonical(SemanticCol.POINTS_RACE_COMPACT,
                                       fleet=fleet)
        points_adjusted_col = canonical(SemanticCol.POINTS_RACE_ADJUSTED,
                                        fleet=fleet)
        mask_code = pd.Series(pd.notna(df_races_annotated[scoring_code_col]))
        # Initialise:
        df_races_annotated[compact_points_col] = df_races_annotated[
            points_adjusted_col].astype(str)
        # Append scoring code:
        df_races_annotated.loc[
            mask_code, compact_points_col] += "<br>" + df_races_annotated.loc[
                mask_code, scoring_code_col]

        # logger.warning('FIXME: Fix this code elsewhere too! 2026-03-19 05:39')
        # logger.debug(
        #     f'df_races_annotated[Col.SCORING_CODE] \t= \n{df_races_annotated[Col.SCORING_CODE]}'
        # )
        # logger.debug(
        #     f'df_races_annotated.loc[mask_code, compact_points_col] \t= \n{df_races_annotated.loc[mask_code, compact_points_col]}'
        # )
        # logger.debug(f'mask \t= \n{mask}')
        return df_races_annotated

    def race_results(
        self,
    ) -> SeriesStyler: # pd.DataFrame:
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
        # with pd.option_context("display.max_rows", 10, "display.max_columns", None, "display.width", 0, "display.max_colwidth", None, "display.precision", 3, "display.expand_frame_repr", False): # yapf: disable
        #     logger.debug(f'df_races \t= \n{df_races}') # yapf: disable

        df_competitors = self.series.df_competitors.copy()
        # Only display registered competitors:
        df_registered_competitors = df_competitors.loc[df_competitors[Col.REGISTERED]]
        assert not df_registered_competitors.empty, "Empty competitors dataframe!"
        df_races = self.df_races.copy()
        df_races = self.add_compact_points_column(df_races, fleet=self.table_spec.fleet)

        # --------------------------------------------------------------
        race_colspecs = {
            c: COLUMN_SPECS[c]
            for c in (table_spec.race_cols or []) if c in df_races.columns
        }
        competitor_cols: list[str] = [
            c for c in (table_spec.competitor_cols or [])
            if c in df_registered_competitors.columns
        ]
        races_cols: list[str] = [
            c for c in (table_spec.race_cols or []) if c in df_races.columns
        ]
        # Safety.  An empty value creates an empty column label after pivot.
        races_cols = [c for c in races_cols if c and c.strip()]
        # --------------------------------------------------------------
        df_reset = df_races.reset_index()
        df_race_wide = df_reset.pivot_table(
            index=Col.ID,
            columns=Col.RACE_NO,
            values=races_cols,
            aggfunc="first",
            dropna=False  # VITAL! preserve all columns
        )  # Now access by tuple (RACE_NO, Field)

        # with pd.option_context("display.max_rows", 10, "display.max_columns", None, "display.width", 0, "display.max_colwidth", None, "display.precision", 3, "display.expand_frame_repr", False): # yapf: disable
        #     logger.debug(f'df_race_wide \t= \n{df_race_wide}') # yapf: disable


        # WARNING: Some items will be coerced to object by pivot!! This may depend on column content!
        # Fix the typing of all columns after pivot:
        apply_column_kinds(df_race_wide, race_colspecs)

        # --------------------------------------------------------------
        # Create 3-level multi-index:
        # Give matching multi-index column names to races and competitors:
        df_race_3level = df_race_wide
        df_race_3level.columns = pd.MultiIndex.from_tuples(
            [(Grp.RACE, race_no, field) for field, race_no in df_race_3level.columns],
            names=[Lvl.GROUP, Lvl.RACE, Lvl.FIELD]
        )
        # Tidy for viewing:
        df_race_3level = df_race_wide.sort_index(axis=1, level=[Lvl.GROUP, Lvl.RACE])
        # --------------------------------------------------------------
        df_competitor_data = df_registered_competitors.loc[:, list(competitor_cols)]
        df_competitor_3level = self.convert_to_three_level_dataframe(
            df_competitor_data, table_spec.competitor_cols or [])
        cols = table_spec.series_cols_lhs + table_spec.series_cols_rhs
        df_scores = self.df_scores.copy()
        assert df_scores[Col.ID].is_unique, f'Values in "Col.ID" aren\'t unique!'
        df_scores = df_scores.set_index(Col.ID, drop=False).sort_index()
        df_series_3level = self.convert_to_three_level_dataframe(
            df_scores, cols or [])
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
        # Normalise columns. Hidden types etc may get confused after adding columns.
        # df_display.columns = pd.MultiIndex.from_tuples([
        #     (str(g), float(r), str(f)) for (g, r, f) in df_display.columns],
        #                                                names=[Lvl.GROUP, Lvl.RACE, Lvl.FIELD])
        # Clean up:
        df_display = self.reorder_columns(df_display, competitor_cols, races_cols, table_spec)
        df_display = self.collapse_and_rename_race_columns(df_display)
        # --------------------------------------------------------------
        # Safety not to get empty columns that confuses styler.
        df_display.columns = df_display.columns.remove_unused_levels() # pyright: ignore

        # with pd.option_context("display.max_rows", None, "display.max_columns", None, "display.width", 0, "display.max_colwidth", None, "display.precision", 3, "display.expand_frame_repr", False): # yapf: disable
        #     logger.debug(f'df_display       \t= \n{df_display}')
        # logger.debug(f'df_display.types \t= \n{df_display.dtypes}')
        # logger.debug(f'df_display.columns \t= \n{df_display.columns}') # yapf: disable
        return SeriesStyler(df_display, self) # type: ignore


    def competitors_metrics_event(
            self,
            table_spec: HtmlTableSpec,
    ) -> SeriesStyler:
        """
        Create a display frame from competitor event metrics with columns determined
        by table_spec.
        :param table_spec: determines columns/rows to keep.
        :returns: Rows = IDs, Columns = Metrics, Values. Ready for styling by column.
        """
        # --------------------------------------------------------------
        df_competitors = self.series.df_competitors.copy()
        df_competitor_metrics = self.series.results.analysis.df_competitor_metrics_event.copy()
        col_requests = [cr for cr in table_spec.all_col_requests() if (
            cr.col in df_competitor_metrics.columns or cr.col in df_competitors)]

        # with pd.option_context("display.max_rows", 10, "display.max_columns", None, "display.width", 0, "display.max_colwidth", None, "display.precision", 3, "display.expand_frame_repr", False): # yapf: disable
        #     logger.debug(f'df_cmetrics \t= \n{df_competitor_metrics}') # yapf: disable


        # --------------------------------------------------------------
        # Transform and rename
        out = {}
        col_meta = {}
        for req in col_requests:
            if req.col in df_competitor_metrics.columns:
                source = df_competitor_metrics
                group = Grp.METRIC
            elif req.col in df_competitors.columns:
                source = df_competitors
                group = Grp.COMPETITOR
            else:
                continue
            series_vals = source[req.col]

            transform_specs = COLUMN_TRANSFORM_SPECS.get(req.col)
            if transform_specs and req.transform_key:
                spec = transform_specs[req.transform_key]
                # Transform:
                series_vals = TRANSFORMS[req.transform_key](series_vals)
            else:
                spec = COLUMN_SPECS.get(req.col)

            #
            col_label = spec.display_name if spec else req.col
            col_key = (group, col_label) # want a unique key
            if col_key in out:
                raise ValueError(f"Duplicate column key: {col_key}.")
            #  Rename:
            out[col_key] = series_vals

            # Data for the styler:
            col_meta[col_key] = spec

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
        df = self.series.results.analysis.df_fleet_metrics_by_race.join(self.series.results.df_fleet_stats_by_race)
        col_requests = [cr for cr in table_spec.all_col_requests() if cr.col in df]
        # --------------------------------------------------------------
        # Transform and rename
        out = {}
        col_meta = {}
        for req in col_requests:
            if req.col not in df.columns:
                continue
            series_vals = df[req.col]
            transform_specs = COLUMN_TRANSFORM_SPECS.get(req.col)
            if transform_specs and req.transform_key:
                spec = transform_specs[req.transform_key]
                # Transform:
                series_vals = TRANSFORMS[req.transform_key](series_vals)
            else:
                spec = COLUMN_SPECS.get(req.col)

            col_label = spec.display_name if spec else req.col
            # group = spec.group if spec else Grp.METRIC
            col_key = col_label # want a unique key
            if col_key in out:
                raise ValueError(f"Duplicate column key: {col_key}.")
            #  Rename:
            out[col_key] = series_vals
            # Data for the styler:
            col_meta[col_key] = spec
        # --------------------------------------------------------------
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
        # with pd.option_context("display.max_rows", None, "display.max_columns", None, "display.width", 0, "display.max_colwidth", None, "display.precision", 4, "display.expand_frame_repr", False): # yapf: disable
        #     logger.debug(f'df_display \t= \n{df_display}')
        # logger.debug(f'df_display.columns \t= \n{df_display.columns}')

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
        df = self.series.results.analysis.df_fleet_metrics_event #.join(self.series.results.df_fleet_stats_by_race)
        df = df.T
        col_requests = [cr for cr in table_spec.all_col_requests() if cr.col in df]

        # with pd.option_context("display.max_rows", 10, "display.max_columns", None, "display.width", 0, "display.max_colwidth", None, "display.precision", 4, "display.expand_frame_repr", False): # yapf: disable
        #     logger.debug(f'df \t= \n{df}') # yapf: disable
        # logger.debug(f'col_requests \t= \n{pformat(col_requests)}') # yapf: disable
        # --------------------------------------------------------------
        # Transform and rename
        out = {}
        col_meta = {}
        for req in col_requests:
            if req.col not in df.columns:
                continue
            series_vals = df[req.col]
            transform_specs = COLUMN_TRANSFORM_SPECS.get(req.col)
            if transform_specs and req.transform_key:
                spec = transform_specs[req.transform_key]
                # Transform:
                series_vals = TRANSFORMS[req.transform_key](series_vals)
            else:
                spec = COLUMN_SPECS.get(req.col)

            col_label = spec.display_name if spec else req.col
            group = spec.group if spec else Grp.METRIC
            # col_key = (group, col_label) # want a unique key
            col_key = col_label # want a unique key
            if col_key in out:
                raise ValueError(f"Duplicate column key: {col_key}.")
            #  Rename:
            out[col_key] = series_vals
            # Data for the styler:
            col_meta[col_key] = spec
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


def build_series_views(series: Series, table_spec: HtmlTableSpec) -> list[SeriesView]:
    series_results = (
        series.results.handicap
        if table_spec.fleet is FleetType.HANDICAP
        else series.results.scratch
    )

    df_races = series_results.final.df_races_scored
    df_scores = series_results.final.df_scores

    groups_races = df_races.groupby([Col.DIVISION_TYPE, Col.DIVISION])
    groups_scores = df_scores.groupby([Col.DIVISION_TYPE, Col.DIVISION])

    # with pd.option_context("display.max_rows", 10, "display.max_columns", None, "display.width", 0, "display.max_colwidth", None, "display.precision", 3, "display.expand_frame_repr", False): # yapf: disable
    #     logger.debug(f'pd.DataFrame(groups_races) \t= \n{pd.DataFrame(groups_races)}') # yapf: disable
    #     logger.debug(f'pd.DataFrame(groups_scores) \t= \n{pd.DataFrame(groups_scores)}') # yapf: disable

    views = []

    # Note: key = (division_type, division)
    for key, df_r in groups_races:
        df_s = groups_scores.get_group(key) if key in groups_scores.groups else None

        views.append(
            SeriesView(
                series=series,
                df_races=df_r,
                df_scores=df_s, #  type: ignore
                division_info=DivisionInfo(type_raw=str(key[0]), name_raw=str(key[1])), # type: ignore
                table_spec=table_spec,
            )
        )

    return views
