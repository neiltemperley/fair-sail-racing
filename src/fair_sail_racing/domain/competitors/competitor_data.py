from __future__ import annotations

import logging
import sys
from dataclasses import dataclass

import pandas as pd
from fair_sail_racing.schema import Col
from fair_sail_racing.utils import FleetType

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
class CompetitorData:
    """
    Usage Examples:
        competitor_data = CompetitorData.from_dataframe(df_competitors)

        # Access validated competitors
        df_validated = competitor_data.df

        # Access division counts (long format)
        df_group_counts = competitor_data.df_group_counts

        # Get division columns
        div_cols = competitor_data.division_columns

        # Optional fast lookup
        division_lookup = competitor_data.get_division_counts_lookup()
        fleet_size = division_lookup["Age"].get("Masters", 0)

    df_team_scores = (
        df_races_long.groupby([Col.RACE_NO, Col.TEAM])
        .agg(score="sum")
    )
    """
    df: pd.DataFrame
    df_group_counts: pd.DataFrame  # Division and Team member counts.

    @classmethod
    def from_dataframe(cls, df_competitors: pd.DataFrame) -> "CompetitorData":
        """
        Factory method to create a CompetitorData instance from a validated df_competitors.
        Handles any number of 'Division: XXX' columns and one Team column if present.
        """
        logger.warning(
            'FIXME: This code works independently of the GroupSpec mechanism.')

        # Ensure teams column exists
        if Col.TEAM not in df_competitors.columns:
            df_competitors[Col.TEAM] = pd.NA

        # Normalize division columns
        logger.warning('FIXME: Shouldn\'t be necessary')
        group_cols = cls._detect_division_columns(df_competitors)
        for col in group_cols:
            df_competitors[col] = df_competitors[col].astype(str).str.strip()

        group_cols.append(Col.DIVISION_TYPE_FLEET)
        df_competitors[Col.DIVISION_TYPE_FLEET] = Col.DIVISION_VALUE_ALL

        group_cols.append(
            Col.TEAM)  # Will add a team column to df_group_counts if not NAs.

        # Build long-format division and team counts
        df_group_counts = (
            df_competitors[group_cols]
            .melt(var_name=Col.DIVISION_TYPE, value_name=Col.DIVISION)
            .dropna(subset=[Col.DIVISION])
            .assign(**{
                Col.DIVISION: lambda d: d[Col.DIVISION].astype(str).str.strip(),
                Col.GROUP_META_TYPE: lambda d: d[Col.DIVISION_TYPE].map({
                    Col.TEAM: Col.TEAM,
                }).fillna(Col.DIVISION),
            })
            .groupby([Col.GROUP_META_TYPE, Col.DIVISION_TYPE, Col.DIVISION], as_index=False)
            .size()
            .rename(columns={"size": Col.GROUP_SIZE}) # pyright: ignore 
        ) # yapf: disable


        # with pd.option_context("display.max_rows", 10, "display.max_columns", None, "display.width", 0, "display.max_colwidth", None, "display.precision", 3, "display.expand_frame_repr", False): # yapf: disable
        #     logger.debug(f'df_group_counts \t= \n{df_group_counts}')
        #     logger.debug(f'df_competitors \t= \n{df_competitors}')

        return cls(df=df_competitors, df_group_counts=df_group_counts)

    @staticmethod
    def _detect_division_columns(df: pd.DataFrame) -> list[str]:
        """
        Returns a list of columns that start with 'Division:'.
        """
        return [c for c in df.columns if c.startswith("Division:")]

    @property
    def division_columns(self) -> list[str]:
        """
        Returns the list of division columns in the df.
        """
        return self._detect_division_columns(self.df)

    def get_division_counts_lookup_DEPRECATED(self) -> dict[str, pd.Series]:
        """
        Optional: returns a dict of Series for fast .map() lookups:
            {division_type: Series(division -> fleet_size)}
        FIXME: 2026-08-25 12:52 Not Used??
        """
        return {  # type: ignore 
            dtype: grp.set_index(Col.DIVISION)[Col.GROUP_SIZE]
            for dtype, grp in self.df_group_counts.groupby(Col.DIVISION_TYPE)
        }

    def races_placing_with_divisions(self, df_races: pd.DataFrame,
                                     fleet: FleetType) -> pd.DataFrame:
        """
        Returns df_races reduced to data required for placings
        with all divisions added and fleet sizes and teams attached.
        
        competitor_data = CompetitorData.from_dataframe(df_competitors)
        # df_races with multi-index [RACE_NO, ID]
        df_races_long = competitor_data.races_placing_with_divisions(df_races)

        # Columns now include:
        # ['RACE_NO', 'ID', 'Team', 'division_type', 'division', 'fleet_size', ...]
        :param df_races: multi-index, validated without division data.
        :returns: single index, all races with division data ready for placing calcs.
        """
        # Reset index to make RACE_NO and ID columns
        df_races_reset = df_races.reset_index()

        # Join team and division columns from competitors
        df_races_joined = df_races_reset.join(
            self.df[[Col.TEAM] + self.division_columns],
            on=Col.ID,
        )
        # with pd.option_context("display.max_rows", None, "display.max_columns", None, "display.width", 0, "display.max_colwidth", None, "display.precision", 3, "display.expand_frame_repr", False): # yapf: disable
        #     logger.debug(f'df_races_joined \t= \n{df_races_joined}') # yapf: disable
        # --------------------------------------------------------------
        if fleet is FleetType.HANDICAP:
            df_races_placing_cols = [
               Col.RACE_NO,
               Col.ID,
               Col.REGISTERED,
               Col.FLEET,
               Col.TIME_YARDSTICK_SCRATCH,
               Col.TIME_YARDSTICK_HANDICAP_REDRESS,
               Col.TIME_PLACING_HANDICAP,
               Col.NOMINAL_HER,
               Col.SCORING_CODE,
               Col.SCORING_PENALTY_OR_REDRESS,
               Col.TEAM,
            ]
        else:
            df_races_placing_cols = [
                Col.RACE_NO,
                Col.ID,
                Col.REGISTERED,
                Col.FLEET,
                Col.TIME_YARDSTICK_SCRATCH,
                Col.TIME_PLACING_SCRATCH,
                Col.SCORING_CODE,
                Col.SCORING_PENALTY_OR_REDRESS,
                Col.TEAM,
            ]
        # --------------------------------------------------------------
        # Melt self.division_columns into long format rows
        df_races_placing_core = (
            df_races_joined.melt(
                id_vars=df_races_placing_cols,
                value_vars=self.division_columns,
                var_name=Col.DIVISION_TYPE,
                value_name=Col.DIVISION,
            )  #
            .dropna(subset=[Col.DIVISION])  #
        )

        # with pd.option_context("display.max_rows", None, "display.max_columns", None, "display.width", 0, "display.max_colwidth", None, "display.precision", 3, "display.expand_frame_repr", False): # yapf: disable
        #     logger.debug(f'df_races_joined \t= \n{df_races_joined}') # yapf: disable
        #     logger.debug(f'df_races_placing_core \t= \n{df_races_placing_core}') # yapf: disable

        # Merge group fleet sizes:
        df_races_placing_core = (
            df_races_placing_core
            .merge(
                self.df_group_counts,
                on=[Col.DIVISION_TYPE, Col.DIVISION],
                how="left")
            # Tidy for viewing:
            .sort_values(
                by=[Col.DIVISION_TYPE, Col.DIVISION, Col.RACE_NO, Col.ID],
                ascending=[True, True, True, True])
            .reset_index(drop=True)  # for display
        ) # yapf: disable

        # with pd.option_context("display.max_rows", None, "display.max_columns", None, "display.width", 0, "display.max_colwidth", None, "display.precision", 3, "display.expand_frame_repr", False): # yapf: disable
        #     logger.debug(f'df_races_placing_core \t= \n{df_races_placing_core}') # yapf: disable

        return df_races_placing_core    # not multi-index!

    # def races_placing_with_teams(self, df_races: pd.DataFrame,
    #                                  fleet: FleetType) -> pd.DataFrame:
    #     """
    #     Returns df_races reduced to data required for team placings
    #     with all team info added.

    #     competitor_data = CompetitorData.from_dataframe(df_competitors)
    #     # df_races with multi-index [RACE_NO, ID]
    #     df_races_long = competitor_data.races_placing_with_teams(df_races)

    #     :param df_races: multi-index, validated without division data.
    #     :returns: single index, all races with team data ready for placing calcs.
    #     Returns an empty dataframe if there are no teams.
    #     """
    #     # Reset index to make RACE_NO and ID columns
    #     df_races_reset = df_races.reset_index()

    #     # Join team and division columns from competitors
    #     df_races_joined = df_races_reset.join(
    #         self.df[[Col.TEAM] + self.division_columns],
    #         on=Col.ID,
    #     )
    #     # with pd.option_context("display.max_rows", None, "display.max_columns", None, "display.width", 0, "display.max_colwidth", None, "display.precision", 3, "display.expand_frame_repr", False): # yapf: disable
    #     #     logger.debug(f'df_races_joined \t= \n{df_races_joined}') # yapf: disable
    #     # --------------------------------------------------------------
    #     if fleet is FleetType.HANDICAP:
    #         df_races_placing_cols = [
    #            Col.RACE_NO,
    #            Col.ID,
    #            Col.REGISTERED,
    #            Col.FLEET,
    #            Col.TIME_YARDSTICK_SCRATCH,
    #            Col.TIME_YARDSTICK_HANDICAP_REDRESS,
    #            Col.TIME_PLACING_HANDICAP,
    #            Col.NOMINAL_HER,
    #            Col.SCORING_CODE,
    #            Col.SCORING_PENALTY_OR_REDRESS,
    #         ]
    #     else:
    #         df_races_placing_cols = [
    #             Col.RACE_NO,
    #             Col.ID,
    #             Col.REGISTERED,
    #             Col.FLEET,
    #             Col.TIME_YARDSTICK_SCRATCH,
    #             Col.TIME_PLACING_SCRATCH,
    #             Col.SCORING_CODE,
    #             Col.SCORING_PENALTY_OR_REDRESS,
    #         ]
    #     # --------------------------------------------------------------
    #     # Melt Col.TEAM column into long format rows
    #     df_races_placing_core = (
    #         df_races_joined.melt(
    #             id_vars=df_races_placing_cols,
    #             value_vars=[Col.TEAM],
    #             var_name=Col.GROUP_TYPE,
    #             value_name=Col.GROUP,
    #         )  #
    #         .dropna(subset=[Col.GROUP])  #
    #     )

    #     # with pd.option_context("display.max_rows", None, "display.max_columns", None, "display.width", 0, "display.max_colwidth", None, "display.precision", 3, "display.expand_frame_repr", False): # yapf: disable
    #     #     logger.debug(f'df_races_joined \t= \n{df_races_joined}') # yapf: disable
    #     #     logger.debug(f'df_races_placing_core \t= \n{df_races_placing_core}') # yapf: disable

    #     # Merge group fleet sizes:
    #     df_races_placing_core = (
    #         df_races_placing_core
    #         .merge(
    #             self.df_group_counts,
    #             on=[Col.GROUP_TYPE, Col.GROUP],
    #             how="left")
    #         # Tidy for viewing:
    #         .sort_values(
    #             by=[Col.GROUP_TYPE, Col.GROUP, Col.RACE_NO, Col.ID],
    #             ascending=[True, True, True, True])
    #         .reset_index(drop=True)  # for display
    #     ) # yapf: disable

    #     with pd.option_context("display.max_rows", None, "display.max_columns", None, "display.width", 0, "display.max_colwidth", None, "display.precision", 3, "display.expand_frame_repr", False): # yapf: disable
    #         logger.debug(f'df_races_placing_core \t= \n{df_races_placing_core}') # yapf: disable

    #     return df_races_placing_core    # not multi-index!

    # # def get_teams(self) -> list[str]:
    # #     """Return sorted list of all unique team names (excluding NA)."""
    # #     return sorted(self.df[Col.TEAM].dropna().unique())

    # # def get_team_counts(self) -> pd.Series:
    # #     """Return a Series mapping Team -> number of competitors."""
    # #     return self.df[Col.TEAM].value_counts()
