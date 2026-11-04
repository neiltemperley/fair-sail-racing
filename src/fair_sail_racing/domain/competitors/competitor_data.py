from __future__ import annotations

import logging
import sys
from dataclasses import dataclass, field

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

    """
    df: pd.DataFrame
    df_teams: pd.DataFrame  # None if no teams.  Index = Col.TEAM
    df_group_counts: pd.DataFrame  # Division and Team member counts.
    map_alias_to_id: dict

    @classmethod
    def from_dataframe(cls, df_competitors: pd.DataFrame) -> "CompetitorData":
        """
        Factory method to create a CompetitorData instance from a validated df_competitors.
        Handles any number of 'Division: XXX' columns and one Team column if present.
        """

        # ++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++
        def make_team_columns(df_competitors, column_map: dict[Col, Col]):
            """Helper that builds team columns which are lists of competitor data
            e.g. list Col.SAIL_NOS_TEAM from team member Col.SAIL_NO
            Modifies df_teams in place.
            
            :param column_map: dict e.g. {Col.SAIL_NO: Col.SAIL_NOS_TEAM,}
            :returns: N/A

            """
            # logger.debug('BEFORE: df_teams \t= \n%s', df_teams.to_string(max_rows=14, float_format=lambda x: f"{x:.3f}")) # yapf: disable
            # For mapping set an id index:
            df_competitors = df_competitors.set_index(Col.ID)
            for competitor_col, team_col in column_map.items():
                if competitor_col not in df_competitors.columns:
                    continue
                s_competitor_col_by_id = df_competitors[competitor_col]
                df_teams[team_col] = (
                    df_teams[Col.IDS_TEAM]  #
                    .map(lambda ids:
                         [s_competitor_col_by_id.loc[id_] for id_ in ids]))
            # logger.debug('df_teams \t= \n%s', df_teams.to_string(max_rows=14, float_format=lambda x: f"{x:.3f}")) # yapf: disable
            return

        # ++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++

        # Create df_teams:
        # Ensure teams column exists
        if Col.TEAM_NAME not in df_competitors.columns:
            df_teams: pd.DataFrame = pd.DataFrame()  # None  # type: ignore
            logger.warning('FIXME: FYI No Team!')
        else:
            # Index is default, Col.TEAM_NAME is a column;:
            df_teams = (
                df_competitors.dropna(subset=[Col.TEAM_NAME])  #
                .groupby(Col.TEAM_NAME)[Col.ID]  #
                .agg(list)  #
                .to_frame(Col.IDS_TEAM)
                .reset_index())
            make_team_columns(df_competitors, {
                Col.SAIL_NO: Col.SAIL_NOS_TEAM,
                Col.BOAT_NAME: Col.BOAT_NAMES_TEAM,
                Col.HELM: Col.HELMS_TEAM,
                Col.CREW: Col.CREWS_TEAM,
                Col.CLUB: Col.CLUBS_TEAM,
            }) # yapf: disable
        # logger.debug("df_teams[Col.BOAT_NAMES_TEAM]:\n%s", df_teams[Col.BOAT_NAMES_TEAM].map(repr).to_string())
        # logger.debug('Created: df_teams \t= \n%s', df_teams.to_string(max_rows=14, float_format=lambda x: f"{x:.3f}")) # yapf: disable


        # ==============================================================
        # Identify group (division and team) columns
        mask_registered = df_competitors[Col.REGISTERED]
        group_cols = cls._detect_division_columns(df_competitors)

        # Clean up contents:
        df_competitors.loc[mask_registered, group_cols] = (
            df_competitors.loc[mask_registered, group_cols]
            .astype("string")
            .apply(lambda col: col.str.strip())
        )

        group_cols.append(Col.DIVISION_TYPE_FLEET)
        df_competitors[Col.DIVISION_TYPE_FLEET] = Col.DIVISION_VALUE_ALL

        if Col.TEAM_NAME in df_competitors:
            # Will add a team column to df_group_counts if present:
            group_cols.append(Col.TEAM_NAME)

        # --------------------------------------------------------------
        # Build long-format division and team counts
        df_group_counts = (
            df_competitors.loc[mask_registered, group_cols]
            .melt(var_name=Col.DIVISION_TYPE, value_name=Col.DIVISION)
            .dropna(subset=[Col.DIVISION])
            .assign(**{
                Col.DIVISION: lambda d: d[Col.DIVISION].astype("string").str.strip(),
                Col.GROUP_META_TYPE: lambda d: d[Col.DIVISION_TYPE].map({
                    Col.TEAM_NAME: Col.TEAM_NAME,
                }).fillna(Col.DIVISION),
            })
            .groupby([Col.GROUP_META_TYPE, Col.DIVISION_TYPE, Col.DIVISION], as_index=False)
            .size()
            .rename(columns={"size": Col.GROUP_SIZE}) # pyright: ignore 
        ) # yapf: disable

        # logger.debug('df_competitors  \t= \n%s', df_competitors.to_string(max_rows=14, float_format=lambda x: f"{x:.3f}")) # yapf: disable
        # logger.debug('df_teams        \t= \n%s', df_teams.to_string(max_rows=14, float_format=lambda x: f"{x:.3f}")) # yapf: disable
        # logger.debug('df_group_counts \t= \n%s', df_group_counts.to_string(max_rows=14, float_format=lambda x: f"{x:.3f}")) # yapf: disable

        return cls(df=df_competitors,
                   df_teams=df_teams,
                   df_group_counts=df_group_counts,
                   map_alias_to_id = CompetitorData._build_map_alias_id(df_competitors))

    @staticmethod
    def _detect_division_columns(df: pd.DataFrame) -> list[str]:
        """Returns columns whose names start with 'Division' (case-insensitive)."""
        return [c for c in df.columns
                if str(c).strip().casefold().startswith("division")]

    @staticmethod
    def _build_map_alias_id(
        df_competitors: pd.DataFrame,
        ) -> dict[str, object]:
        """Validate competitor IDs and aliases and build a lookup map.
        Note: Registered Competitors should have aliases.
        """
        # df_competitors = self.df
        # Map identifiers to their owning competitors.
        # Value: competitor ID -> (is_registered, excel_row_no)
        identifier_owners: dict[str, dict[object, tuple[bool, int]]] = {}
        issue_records: list[dict] = []
        logger.debug('df_competitors \t= \n%s', df_competitors.to_string(max_rows=14, float_format=lambda x: f"{x:.3f}")) # yapf: disable
        for _, row in df_competitors.iterrows():
            competitor_id = row[Col.COMPETITOR_ID]
            is_registered = row[Col.REGISTERED]
            excel_row_no = row[Col.EXCEL_ROW_NO]
            aliases = row[Col.ALIASES]
            for identifier in (competitor_id, *aliases):
                identifier = str(identifier).strip()
                if identifier:
                    identifier_owners.setdefault(identifier, {})[competitor_id] = (
                        is_registered,
                        excel_row_no,
                    )

        # Build lookup map, excluding ambiguous identifiers.
        identifier_to_id = {
            identifier: next(iter(owners))
            for identifier, owners in identifier_owners.items()
            if len(owners) == 1
        }

        # from pprint import pformat
        # logger.debug(f'identifier_to_id \t= \n{pformat(identifier_to_id, width=140, sort_dicts=False)}') # yapf: disable
        return identifier_to_id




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

    def races_for_placing_with_divisions(self, df_races: pd.DataFrame,
                                         fleet: FleetType) -> pd.DataFrame:
        """
        Returns df_races reduced to data required for placings
        with all divisions added and fleet sizes and teams attached.

        # Columns now include:
        # ['RACE_NO', 'ID', 'Team', 'division_type', 'division', 'fleet_size', ...]
        :param df_races: 
        :returns: single index, all races with division data ready for placing calcs.
        """
        # Reset index to make RACE_NO and ID columns
        df_races_reset = df_races  # .reset_index()
        # logger.debug('df_races_reset \t= \n%s', df_races_reset.to_string(max_rows=14, float_format=lambda x: f"{x:.3f}")) # yapf: disable

        # Join team and division columns from competitors
        merge_columns = [column for column in [Col.TEAM_NAME, *self.division_columns] if column in self.df.columns]

        df_races_merged = (
            df_races_reset
            .merge(
                self.df[[Col.ID, *merge_columns]],
                on=Col.ID,
                how="left",
                validate="many_to_one",
            )
        )  # yapf: disable

        # --------------------------------------------------------------
        if fleet is FleetType.HANDICAP:
            df_races_for_placing_cols = [
               Col.RACE_NO,
               Col.ID,
               Col.RACE_NAME,
               Col.REGISTERED,
               Col.FLEET,
               Col.TIME_YARDSTICK_SCRATCH,
               Col.TIME_YARDSTICK_HANDICAP_POST_REDRESS,
               Col.TIME_PLACING_HANDICAP,
               Col.NOMINAL_HER,
               Col.SCORING_CODE,
               Col.SCORING_PENALTY_OR_REDRESS,
            ]
        else:
            df_races_for_placing_cols = [
                Col.RACE_NO,
                Col.ID,
                Col.RACE_NAME,
                Col.REGISTERED,
                Col.FLEET,
                Col.TIME_YARDSTICK_SCRATCH,
                Col.TIME_PLACING_SCRATCH,
                Col.SCORING_CODE,
                Col.SCORING_PENALTY_OR_REDRESS,
            ]
        if not self.df_teams.empty:
            df_races_for_placing_cols.append(Col.TEAM_NAME)
        # --------------------------------------------------------------
        # Melt self.division_columns into long format rows
        df_races_for_placing_core = (
            df_races_merged.melt(
                id_vars=df_races_for_placing_cols,
                value_vars=self.division_columns,
                var_name=Col.DIVISION_TYPE,
                value_name=Col.DIVISION,
            )  #
            .dropna(subset=[Col.DIVISION])  #
        )

        # logger.debug('df_races_merged \t= \n%s', df_races_merged.to_string(max_rows=14, float_format=lambda x: f"{x:.3f}")) # yapf: disable
        # logger.debug('BEFORE: df_races_placing_core \t= \n%s', df_races_for_placing_core.to_string(max_rows=14, float_format=lambda x: f"{x:.3f}")) # yapf: disable

        # Merge group fleet sizes:
        df_races_for_placing_core = (
            df_races_for_placing_core
            .merge(
                self.df_group_counts,
                on=[Col.DIVISION_TYPE, Col.DIVISION],
                how="left")
            # Tidy for viewing:
            .sort_values(
                by=[Col.DIVISION_TYPE, Col.DIVISION, Col.RACE_NO, Col.ID],
                ascending=[True, True, True, True])
            .reset_index(drop=True)  # recalc index for display
        ) # yapf: disable

        # logger.debug('AFTER: df_races_placing_core \t= \n%s', df_races_for_placing_core.to_string(max_rows=14, float_format=lambda x: f"{x:.3f}")) # yapf: disable

        return df_races_for_placing_core    # not multi-index!
