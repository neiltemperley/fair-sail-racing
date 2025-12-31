import logging
import os
import sys
from pathlib import Path
from typing import TYPE_CHECKING

import numpy as np
import pandas as pd

from .competitors import load_competitors
from .io_spreadsheet import (parse_race_dataframe, read_races_from_workbook,
                             write_input_template)
from .utils import (FleetType, create_unique_id_index, non_finish_codes,
                    write_spreadsheet)
from .seriesscorer import SeriesScorer
from .excel.workbook import ExcelWorkbook
#from .excel.specs.base import WorkbookSpec
from .excel.specs.event import EVENT
from .excel.specs.competitors import COMPETITORS
from .excel.specs.discards import DISCARDS
from .excel.specs.race import RACE
from .excel.models.event import EventSheet
from .excel.models.competitors import CompetitorsSheet
from .excel.models.discards import DiscardsSheet
from .excel.models.races import RaceSheets

# ##############################################################
logger = logging.getLogger(__name__)
handler = logging.StreamHandler(sys.stdout)
formatter_str: str = '%(levelname)-8s:%(filename)-15s:%(lineno)4d: %(funcName)-12s: %(message)s'
formatter = logging.Formatter(formatter_str)
handler.setFormatter(formatter)
logger.addHandler(handler)
logger.setLevel(logging.DEBUG)  # DEBUG, INFO, WARNING, ERROR

# ##############################################################


class Series:
    """
    Total number of boats determines penalty points for DSQ etc.
    Also manages Performance and Handicapping:
      Harmonic Mean of Corrected Elapsed times is the reference Elapsed Time
      used for handicapping.
    Also contains progressive series scores.
    Note: Series focusses on managing drops and proper scoring using RRS A8.
    """

    def __init__(self, name: str, race_series_workbook: str):
        """
        To get one race: race1 = self.df_races.loc[2] # Race 2
        # To look at all races:
        for race_no, df_race in df.groupby(level="Race No"):
          pass

        """
        self.name = name
        self.event = ""
        self.race_series_workbook = Path(race_series_workbook)
        # xls = pd.ExcelFile(race_series_workbook)
        # sheet_names = xls.sheet_names

        # self.df_competitors: pd.DataFrame = load_competitors(
        #     self.race_series_workbook)
        # logger.debug(f'self.competitors \t= \n{self.df_competitors}')
        self.df_races: pd.DataFrame  # multi-index ["Race No", "ID"] # Working data.
        self.df_scores: pd.DataFrame  # results go here (may not contain all races!)
        #
        wb = ExcelWorkbook(self.race_series_workbook)
        wb.resolve_sheets(specs=[EVENT, DISCARDS, COMPETITORS])
        wb.resolve_race_sheets(race_spec=RACE)
        # self.df_event = wb.get_sheet("Event")
        # self.df_discards = wb.get_sheet("Discards")
        # self.df_competitorsA = wb.get_sheet("Competitors")

        self.event = EventSheet.from_workbook(wb)
        self.competitors = CompetitorsSheet.from_workbook(wb)
        self.discards = DiscardsSheet.from_workbook(wb)
        self.races = RaceSheets.from_workbook(wb)
        with pd.option_context("display.max_rows", None, "display.max_columns",
                               None, "display.width", 0,
                               "display.max_colwidth", None,
                               "display.precision", 3,
                               "display.expand_frame_repr", False):
            logger.debug(f'self.df_event \t= \n{self.event.df}')
            # logger.debug(f'self.df_discards \t= \n{self.discards.df}')
            # logger.debug(f'self.df_competitorsA \t= \n{self.competitors.df}')
            #logger.debug(f'self.races \t= \n{self.races}')
        exit(1)

    # def merge_competitors_and_races():

    def scorer(self, fleet: FleetType):
        """Factory: always create the correct scorer."""
        return SeriesScorer(series=self, fleet=fleet)

    def read_races_from_workbook(
        self,
        is_members_only: bool = False,
    ):
        """Read all races from the work book.  Optionally ignore participation in races
        by non-members.

        :param is_members_only: 
        :returns: 
        """
        races = read_races_from_workbook(self.df_competitors,
                                         self.race_series_workbook)
        self.races_to_df(races)
        if is_members_only:
            # df_competitors has index = ID
            ids_to_remove = self.df_competitors.index[
                self.df_competitors["Include"] != "YES"].tolist()
            self.df_competitors = self.df_competitors.drop(index=ids_to_remove,
                                                           errors="ignore")
            self.df_races = self.df_races.drop(index=ids_to_remove,
                                               level="ID",
                                               errors="ignore")
        logger.warning('FIXME: Maybe this belongs later?')
        mask = self.df_races["Elapsed Time"].isna()
        self.df_races.loc[mask, "Status"] = "DNC"
        # cols_to_fill = ["Finish Time", "Elapsed Time"]
        # for col in cols_to_fill:
        #     self.df_races[col] = self.df_races[col].fillna("DNC")
        return

    def races_to_df(
        self,
        races: list,
        is_sort: bool = False,
    ):
        """Combines all races into a single multi-index DataFrame.
        Use groupby etc to get data for one boat or race.
        e.g.
          df.groupby("ID")["Elapsed"].sum()
          df.groupby("Race No")["Elapsed"].agg(lambda x: hmean(x))
          df[df["ID"] == "2872"]
        :param is_sort: if True sort on boat ID then race.
        """
        # This is a multi-index dataframe:
        df_all = pd.concat(races,
                           keys=range(1,
                                      len(races) + 1),
                           names=["Race"],
                           ignore_index=False)
        df_all = df_all.reset_index(
            level=1, drop=True)  # drops the default row indexes.
        df_all = df_all.set_index("ID", append=True)
        df_all.index.names = ["Race No", "ID"]  # final MultiIndex
        self.df_races = df_all

        # logger.debug(f'self.df_races \t= \n{self.df_races}')
        # Drop ID only if present
        # if "ID" in self.df_races.columns:
        #     self.df_races = self.df_races.drop(columns=["ID"])
        return self.df_races

    def assign_positions(self) -> None:
        self._assign_positions(is_handicap=False)
        self._assign_positions(is_handicap=True)
        return

    def _assign_positions(
        self,
        is_handicap: bool = False,
    ) -> None:
        """
        Assign positions and low-point scores for each race based on elapsed or corrected times.

        Operates in-place on ``self.df_races``, which must have a MultiIndex with levels ("Race No", "ID").

        Positions and points are stored in new columns named f"{result_prefix}Position" and f"{result_prefix}Points".
        If discard_count > 0, an additional column f"{result_prefix}Discard" is created.

        Ties are given equal positions and average points (e.g. two tied for 2nd each receive 2.5 points).
        Non-finishers (e.g. DNS, DNF, DSQ) receive points equal to number_of_finishers + 1.

        

        :param time_col: Name of the column containing race times (e.g. "Elapsed" or "Corrected Elapsed").
        :param result_prefix: Prefix for output column names (e.g. "Scratch" or "Handicap").
        :param non_finish_codes: Optional list of result codes indicating non-finishers.  Defaults to ["DNS", "DNF",
            "OCS", "RET", "DSQ"].
        :param discard_count: Number of worst results to discard per competitor.  Default is 0 (no discards).

        :return: None.  Updates self.df_races in place with calculated positions, points, and optional discard flags.
        """
        time_col = "Corrected Elapsed" if is_handicap else "Elapsed"
        result_prefix = "Handicap " if is_handicap else ""

        if non_finish_codes is None:
            raise ValueError(
                f'Bad or missing non_finish_codes = {non_finish_codes}')

        df = self.df_races.copy()
        if not isinstance(df.index,
                          pd.MultiIndex) or "Race No" not in df.index.names:
            raise ValueError(
                "df_races must have MultiIndex with 'Race No' as one level")

        placing_col = f"{result_prefix}Placing"
        pts_col = f"{result_prefix}Points"

        df[placing_col] = pd.NA
        df[pts_col] = np.nan

        def non_empty(df):
            """Only non-empty columns."""
            return df.loc[:, df.notna().any()]

        # --- Assign positions within each race ---
        for race_no, df_race in df.groupby(level="Race No", sort=False):
            df_race = df_race.copy()

            valid_mask = df_race["Valid"]
            df_valid = df_race.loc[valid_mask].sort_values(time_col)

            # Assign positions with ties handled (average position)
            logger.warning('FIXME: Check tie breaking.')
            if not df_valid.empty:
                # logger.debug(f'df_valid \t= \n{df_valid}')
                df_valid[placing_col] = (
                    df_valid[time_col].rank(
                        method="min"
                    )  # position numbers (ties share same rank)
                    .astype("Int64"))
                # Points with tie averaging (low-point)
                df_valid[pts_col] = (df_valid[time_col].rank(method="average"))

            df_non_finishers = df_race[~valid_mask]
            df.loc[df_non_finishers.index,
                   placing_col] = df.loc[df_non_finishers.index, "Status"]
            non_finisher_points = len(self.df_competitors) + 1
            df.loc[df_non_finishers.index, pts_col] = non_finisher_points

            # Combine back
            upd = pd.concat([non_empty(df_valid), non_empty(df_non_finishers)])
            df.update(upd)
            # with pd.option_context("display.max_rows", None, "display.max_columns", None, "display.width", 0, "display.max_colwidth", None, "display.precision", 3, "display.expand_frame_repr", False):
            #     logger.debug(f'df \t= \n{df}')
            #     logger.debug(f'non_empty(df_valid) \t= \n{non_empty(df_valid)}')
            #     logger.debug(f'non_empty(df_non_finishers) \t= \n{non_empty(df_non_finishers)}')
            # for col in upd.columns.intersection(df.columns):
            #     if upd[col].dtype != df[col].dtype:
            #         upd[col] = upd[col].astype(df[col].dtype)
        # Update in place:
        self.df_races[[placing_col, pts_col]] = df[[placing_col, pts_col]]
        return

    def slice_races(self, n_races: int) -> pd.DataFrame:
        """
        Use this for progressive scoring.
        :param n_races: count in slice.
        :returns: 1...n of df_races
        """
        n_available = len(self.df_races)
        if n_races > n_available:
            logger.warning(
                f"n_races {n_races} is larger than available races {n_available}"
            )
            n_races = n_available
        return self.df_races.head(n_races)

    @classmethod
    def write_input_template(cls,
                             filename="Sail_Racing-Template.xlsx",
                             num_races=3) -> bool:
        """
        Write an template with multiple sheets:
        - 'Competitors'
        - 'Race 1', 'Race 2', ..., 'Race N'
        """
        return write_input_template(filename=filename, num_races=num_races)

    def to_spreadsheet(
        self,
        filename: str,
        index=False,
    ):
        """Write complete results DataFrames to .xlsx or .ods automatically based on file extension.
        This is useful for debugging purposes.

        :param filename: output file path
        :param index:
        :returns:

        """
        scratch_scorer = self.scorer(fleet=FleetType.SCRATCH)
        handicap_scorer = self.scorer(fleet=FleetType.HANDICAP)
        df_scratch_scores = scratch_scorer.compute_series_scores()
        df_handicap_scores = handicap_scorer.compute_series_scores()
        df_scratch_races = scratch_scorer.races_with_drops_marked(
            df_scratch_scores)
        df_handicap_races = handicap_scorer.races_with_drops_marked(
            df_handicap_scores)

        ext = os.path.splitext(filename)[1].lower()
        if ext == ".xlsx":
            engine = "openpyxl"
        elif ext == ".ods":
            engine = "odf"
        else:
            raise ValueError(
                f"Unsupported spreadsheet extension: {ext}. Use .xlsx or .ods")

        # Write the DataFrame
        with pd.ExcelWriter(filename, engine=engine) as writer:
            df_scratch_races.reset_index().to_excel(writer,
                                                    sheet_name="Races",
                                                    index=index)
            df_scratch_scores.reset_index().to_excel(
                writer, sheet_name="Scratch Scores", index=index)
            df_handicap_scores.reset_index().to_excel(
                writer, sheet_name="Handicap Scores", index=index)
        print(f"✅ DataFrame written to {filename} using engine '{engine}'")
