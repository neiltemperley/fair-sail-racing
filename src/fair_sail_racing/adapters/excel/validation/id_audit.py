import logging
import sys
from dataclasses import dataclass, field
from fair_sail_racing.schema import (Col)

import pandas as pd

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
class IDAudit:
    """Used to track SAIL_NO IDs in races to classify
    possible errors, e.g. typos."""
    df_competitors: pd.DataFrame
    # Index = ID.
    df_ids: pd.DataFrame = field(init=False)

    def __post_init__(self) -> None:
        self.df_ids = pd.DataFrame(
            columns=[  # type: ignore 
                Col.REGISTERED,
                Col.KNOWN_NOT_REGISTERED,
                Col.RACES_FOUND_LIST,
            ],
            index=pd.Index([], name=Col.ID, dtype="object"),
        )

    def add(self, df_races: pd.DataFrame) -> None:
        """Add an ID to the list of boat IDs read so far from races.
        Used to track errors for reporting.
        e.g. A sail number typo probably appears in less than 50% of races
        and is probably not known (i.e. not in competitors sheet.)
        :param df_races:
        :returns: 
        """
        df_ids_found: pd.DataFrame = (  # type: ignore 
            df_races.groupby(Col.ID)  #
            .agg(
                **{
                    Col.RACES_FOUND_LIST: (
                        Col.RACE_NO,
                        lambda s: s.unique().tolist(),
                    )
                }))

        df_ids_found[Col.REGISTERED] = (df_ids_found.index.isin(
            self.df_competitors.loc[
                self.df_competitors[Col.REGISTERED],
                Col.ID,
            ]))

        df_ids_found[Col.KNOWN_NOT_REGISTERED] = (
            df_ids_found.index.isin(self.df_competitors[Col.ID])
            & ~df_ids_found[Col.REGISTERED])

        # logger.debug('df_ids_found \t= \n%s', df_ids_found.to_string(max_rows=14, float_format=lambda x: f"{x:.3f}")) # yapf: disable
        self.df_ids = df_ids_found

    # def add_race(self, participant_id: str, race_no: int) -> None:
    #     """Add an ID to the list of boat IDs read so far from races.
    #     Used to track errors for reporting.
    #     e.g. A sail number typo probably appears in less than 50% of races
    #     and is probably not known (i.e. not in competitors sheet.)
    #     :param ID: boat id
    #     :param race_no:
    #     :returns: None

    #     """
    #     if participant_id not in self.df_ids.index:
    #         # Add newly found participant:
    #         is_registered = ((self.df_competitors[Col.ID] == participant_id)
    #                          & self.df_competitors[Col.REGISTERED]).any()
    #         is_known = (self.df_competitors[Col.ID] == participant_id).any()

    #         self.df_ids.loc[participant_id, Col.REGISTERED] = is_registered
    #         self.df_ids.loc[participant_id,
    #                         Col.KNOWN_NOT_REGISTERED] = (is_known
    #                                                      and not is_registered)
    #         self.df_ids.at[participant_id, Col.RACES_FOUND_LIST] = []

    #     # Add to races list:
    #     races: list[int] = self.df_ids.at[participant_id, Col.RACES_FOUND_LIST]
    #     if race_no not in races:
    #         self.df_ids.at[participant_id,
    #                        Col.RACES_FOUND_LIST] = [*races, race_no]
