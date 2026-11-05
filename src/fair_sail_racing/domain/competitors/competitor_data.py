from __future__ import annotations

import logging
import sys
from dataclasses import dataclass

import pandas as pd
from fair_sail_racing.schema import (Col, Confidence, UNKNOWN_CLASS,
                                     YARDSTICK_REFERENCE)
from fair_sail_racing.utils import FleetType

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from fair_sail_racing.adapters.excel.models.yardsticks import YardsticksSheet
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
    
        id = map_alias_to_id[alias_in_race_sheet]

    """
    df: pd.DataFrame
    df_teams: pd.DataFrame  # None if no teams.  Index = Col.TEAM
    df_group_counts: pd.DataFrame  # Division and Team member counts.
    map_alias_to_id: dict  # map aliases to unique competitor IDs

    def __repr__(self):
        max_rows = 20
        s = f"\nClass: {self.__class__.__name__} >>>>\n"
        s += (">> df_competitors  \t=\n" + self.df.to_string(      max_rows=max_rows, float_format=lambda x: f"{x:.3f}") + "\n") # yapf: disable
        s += (">> df_teams        \t=\n" + self.df_teams.to_string(max_rows=max_rows, float_format=lambda x: f"{x:.3f}") + "\n") # yapf: disable
        s += (">> df_group_counts \t=\n" + self.df_group_counts.to_string( max_rows=max_rows, float_format=lambda x: f"{x:.3f}") + "\n") # yapf: disable
        from pprint import pformat
        s += (">> map_alias_to_id \t= \n" + pformat(self.map_alias_to_id, width=140, sort_dicts=False)) # yapf: disable
        return s

    @property
    def division_columns(self) -> list[str]:
        """
        Returns the list of division columns in the df.
        """
        return self._detect_division_columns(self.df)

    @classmethod
    def from_dataframe(
        cls,
        df_competitors: pd.DataFrame,
        yardsticks: YardsticksSheet | None,
    ) -> "CompetitorData":
        """
        Factory method to create a CompetitorData instance from a validated df_competitors.
        Handles any number of 'Division: XXX' columns and one Team column if present.
        """

        # ++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++
        def _make_team_columns(df_competitors, column_map: dict[Col, Col]):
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
            _make_team_columns(df_competitors, {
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

        df_competitors = cls._add_yardsticks(df_competitors, yardsticks)

        return cls(df=df_competitors,
                   df_teams=df_teams,
                   df_group_counts=df_group_counts,
                   map_alias_to_id = cls._build_map_alias_id(df_competitors))

    @classmethod
    def _detect_division_columns(cls, df: pd.DataFrame) -> list[str]:
        """Returns columns whose names start with 'Division' (case-insensitive)."""
        return [c for c in df.columns
                if str(c).strip().casefold().startswith("division")]

    @classmethod
    def _build_map_alias_id(
            cls,
            df_competitors: pd.DataFrame,
    ) -> dict[str, object]:
        """Builds a lookup map from alias to unique competitor ID.
        Note: Registered Competitors should have aliases.
        Assumes data is valid.
        """
        # df_competitors = self.df
        # Map identifiers to their owning competitors.
        # Value: competitor ID -> (is_registered, excel_row_no)
        identifier_owners: dict[str, dict[object, tuple[bool, int]]] = {}
        # logger.debug('df_competitors \t= \n%s', df_competitors.to_string(max_rows=14, float_format=lambda x: f"{x:.3f}")) # yapf: disable
        for _, row in df_competitors.iterrows():
            competitor_id = row[Col.COMPETITOR_ID]
            is_registered = row[Col.REGISTERED]
            excel_row_no = row[Col.EXCEL_ROW_NO]
            aliases = row[Col.ALIASES]
            for identifier in (competitor_id, *aliases):
                identifier = str(identifier).strip()
                if identifier:
                    identifier_owners.setdefault(identifier, {})[competitor_id] = ( # type: ignore 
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




    def _add_unknown_competitors(
        self,
        df_races: pd.DataFrame,
        df_competitors: pd.DataFrame,
        unknown_ids: list[str],
    ) -> pd.DataFrame:
        """Add new unknown competitors found in race(s) to the
        competitors list.

        Append newly discovered competitors to ``self.df_validated``.
        We do this if we find an unknown boat in a race.

        :param unknown_ids: IDs of unknown participants.
        :returns: N/A
        """
        # logger.debug(f'Participated but unknown, i.e.  without competitor entries: unknown_ids \t= \n{unknown_ids}') # yapf: disable

        # df_competitors = self.df
        ids = sorted(unknown_ids)
        df_sail_nos = (
            df_races.loc[
                df_races[Col.ID].isin(ids),
                [Col.ID, Col.SAIL_NO],
            ]
            .drop_duplicates()
        )
        # Ideally this should be one sail number per ID.
        if df_sail_nos[Col.ID].duplicated().any():
            raise ValueError("A newly discovered competitor has multiple sail numbers.")

        # logger.debug('df_sail_nos \t= \n%s', df_sail_nos.to_string(max_rows=14, float_format=lambda x: f"{x:.3f}")) # yapf: disable
        s_sail_nos = (df_sail_nos.set_index(Col.ID)[Col.SAIL_NO].reindex(ids))

        logger.warning('FIXME: Fix Aliases, ID, etc.')
        # next_excel_row = df_competitors[Col.EXCEL_ROW_NO].max() + 1
        df_new_competitors = pd.DataFrame(
            {
                Col.ID: ids,
                Col.COMPETITOR_ID: ids,
                # Empty tuple per competitor:
                Col.ALIASES: pd.Series([()] * len(ids), dtype=object),
                Col.CLASS: UNKNOWN_CLASS,
                Col.DISPLAY_NO: s_sail_nos.astype(str).values,
                Col.SAIL_NO: s_sail_nos.astype(str).values,
                Col.BOAT_NAME: "[Unknown CHECK YOUR DATA!]",
                Col.HELM: "[Unknown CHECK YOUR DATA!]",
                Col.CREW: "[Unknown CHECK YOUR DATA!]",
                Col.CLUB: "[Unknown CHECK YOUR DATA!]",
                # Col.YARDSTICK: np.nan,
                Col.HANDICAP_PRE_SERIES: pd.Series([1.000] * len(ids), dtype=float),
                Col.HANDICAP_CONFIDENCE_PRE_SERIES: Confidence.ZERO,
                Col.REGISTERED: False,
                Col.PARTICIPANT: True,
                Col.COMMENT: "New competitor added based on race participation!",
                Col.EXCEL_ROW_NO: pd.NA, # indice not sourced from spreadsheet.
                # Col.EXCEL_ROW_NO: range(
                #     next_excel_row,
                #     next_excel_row + len(ids),
                # ),
            },
        )  # yapf: disable

        df_competitors = (
            pd.concat(
                [df_competitors, df_new_competitors],
                ignore_index=True,)
            .drop_duplicates())
        # logger.debug("New competitors added! df_new_competitors =\n%s", df_new_competitors.to_string(max_rows=14, float_format=lambda x: f"{x:.3f}",),) # yapf: disable
        return df_competitors

    def _update_participants(
        self,
        df_competitors: pd.DataFrame,
        known_unregistered_ids: list[str],
    ) -> pd.DataFrame:
        """Update competitors to indicate unregistered boats that participated.
        :param known_unregistered_ids: IDs of known, unregistered participants.
        :returns: N/A
        """
        # df_competitors = self.df
        # logger.debug('df_competitors \t= \n%s', df_competitors.to_string(max_rows=14, float_format=lambda x: f"{x:.3f}")) # yapf: disable
        mask_ids = df_competitors[Col.ID].isin(known_unregistered_ids)
        df_competitors.loc[mask_ids, Col.PARTICIPANT] = True
        # logger.debug('New participants: self.df_validated.loc[mask_ids] \t= \n%s', self.df_validated.loc[mask_ids].to_string(max_rows=14, float_format=lambda x: f"{x:.3f}")) # yapf: disable
        return df_competitors

    def find_new_participants(
            self, df_races: pd.DataFrame,
    ) -> pd.DataFrame: # , pd.DataFrame]:
        """Analyse race participants to find all new competitors
        and add them to competitors.
        This ensures we can score each race.
        :param df_races: long form of all races.
        :param df_competitors: all competitors validated
        :returns: tuple of df_races with participants added, modified df_competitors

        """
        race_nos = df_races[Col.RACE_NO].unique()
        df_competitors = self.df
        # --------------------------------------------------------------
        race_participant_ids = set(df_races[Col.ID].dropna().unique())

        known_ids = set(df_competitors[Col.ID].dropna().unique())
        registered_ids = set(df_competitors.loc[df_competitors[Col.REGISTERED],
                                                Col.ID])
        unknown_ids = race_participant_ids - known_ids
        unregistered_known_ids = (race_participant_ids
                                  & known_ids) - registered_ids

        # ==============================================================
        # Unregistered unknown participants (new competitors found in races):
        #  Add them to competitor list as unregistered participants;
        #  Give them DNC entries in races they missed (below).
        if unknown_ids:
            df_competitors = self._add_unknown_competitors(
                df_races, df_competitors, list(unknown_ids))
        # ==============================================================
        # Unregistered known particpants (found on competitor list):
        #  Change status as participants on competitor list;
        #  Give them DNC entries in races they missed (below).

        # from pprint import pformat
        # logger.debug(f'known_unregistered_ids \t= \n{pformat(known_unregistered_ids, width=140, sort_dicts=False)}') # yapf: disable

        if unregistered_known_ids:
            df_competitors = self._update_participants(df_competitors,
                 list(unregistered_known_ids))

        # ==============================================================
        # For newly discovered participants, create DNC entries in races they missed.
        #
        # Competitors that have been discovered as participants but were not
        # registered or previously known.
        new_participant_ids = unknown_ids | unregistered_known_ids

        # from pprint import pformat
        # logger.debug(f'new_participant_ids \t= \n{pformat(new_participant_ids, width=140, sort_dicts=False)}') # yapf: disable

        if new_participant_ids:
            # All race/competitor combinations that would exist if these competitors
            # participated throughout the event.
            expected_combinations = pd.MultiIndex.from_product(
                [race_nos, new_participant_ids],
                names=[Col.RACE_NO, Col.ID],
            )

            # Actual race/competitor combinations found in the raw race data.
            new_participant_combinations = (df_races.set_index(
                [Col.RACE_NO, Col.ID]).index)

            # Competitor/race combinations that are missing from the raw data.
            # These become derived DNC entries.
            missing_combinations = expected_combinations.difference(
                new_participant_combinations)

            # Update competitors df:
            self.df = df_competitors
            # Add missing:
            df_races = self._add_missing_unexpected_participants_to_races(
                df_races, missing_combinations)

        return df_races

    def _add_missing_unexpected_participants_to_races(
            self, df_races: pd.DataFrame,
            # df_competitors: pd.DataFrame,
            missing_combinations,) -> pd.DataFrame:
        """Create race entries from competitor data for competitors missing from this race!
        The resulting long form races DataFrame features all participants in all races.
        Reports the problems.
        :param missing_combinations: Multiindex combinations of RACE_NO, IDs where ID is missing
        from RACE_NO
        :returns: df_races with missing entries added.

        """
        df_races = df_races.copy()
        df_competitors = self.df

        if missing_combinations.empty:
            return df_races

        # Get one metadata row per race.
        race_metadata = (df_races.drop_duplicates(Col.RACE_NO)[[
            Col.RACE_NO,
            Col.SHEET,
            Col.RACE_NAME,
            Col.START_DATE,
            Col.TIME_START_HMS,
        ]])

        # Convert missing (RACE_NO, ID) combinations to a DataFrame.
        df_missing = missing_combinations.to_frame(index=False)

        # Add race metadata.
        df_missing = df_missing.merge(
            race_metadata,
            on=Col.RACE_NO,
            how="left",
            validate="many_to_one",
        )
        # logger.debug('df_missing \t= \n%s', df_missing.to_string(max_rows=14, float_format=lambda x: f"{x:.3f}")) # yapf: disable

        # Add competitor information.
        df_missing = df_missing.merge(
            df_competitors[[Col.ID, Col.SAIL_NO]],
            on=Col.ID,
            how="left",
            validate="many_to_one",
        )

        # --------------------------------------------------------------
        # BEWARE: Don't accidentally add extra columns here!
        # Add the derived DNC fields.
        df_missing[Col.TIME_ELAPSED_HMS] = pd.Series(
            pd.NaT,
            index=df_missing.index,
            dtype="timedelta64[ns]",
        )
        df_missing[Col.SCORING_CODE] = Code.DID_NOT_COMPETE
        df_missing[Col.TIME_ELAPSED_RAW] = np.nan
        df_missing[Col.COMMENT] = (
            "Missing race entry for this unregistered participant added!")
        df_missing[Col.EXCEL_ROW_NO] = pd.NA
        # --------------------------------------------------------------

        # Append missing competitor entries:
        df_races = pd.concat(
            [df_races, df_missing],
            ignore_index=True,
        )
        logger.debug('df_missing \t= \n%s', df_missing.to_string(max_rows=14, float_format=lambda x: f"{x:.3f}")) # yapf: disable
        logger.debug('df_races   \t= \n%s', df_races.to_string(max_rows=14, float_format=lambda x: f"{x:.3f}")) # yapf: disable

        return df_races

    @classmethod
    def _add_yardsticks(
            cls,
            df: pd.DataFrame,
            yardsticks: YardsticksSheet | None,
    ) -> pd.DataFrame:
        """Create index ready for matching to Race Sheets
        This is called after complete normalisation and validation
        so we don't need to check the data.
            """
        # df = self.df.copy()
        # We'll use this to write back Post-Series Handicap to each competitor:
        # df[Col.EXCEL_ROW_NO] = range(2, 2 + len(df))
        # # Remove rows with missing Sail No
        # df = df.dropna(subset=[Col.SAIL_NO])
        # df = create_unique_id(df,
        #                       workbook_name=self.workbook_name,
        #                       sheet_name=self.sheet_name)
        # self.validate_ID(df)  # double check!
        # mask = (df_validated[Col.REGISTERED] == True)  # Note: NA == False
        # Map yardsticks to competitors:
        if yardsticks:
            yardstick_map = (yardsticks.df_validated.set_index(
                yardsticks.df_validated[Col.CLASS].str.upper())[
                    Col.YARDSTICK])
            df[Col.YARDSTICK] = (df[Col.CLASS].str.upper().map(yardstick_map))
        else:
            df[Col.YARDSTICK] = YARDSTICK_REFERENCE

        # Tidy:
        col = df.pop(Col.YARDSTICK)
        col_no = df.columns.get_loc(Col.CLASS)
        df.insert(col_no + 1, Col.YARDSTICK, col)  # type: ignore

        # logger.warning('FIXME: TODO: Put cols in preferred order.')
        # df_validated = order_columns(df_validated, )
        return df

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
