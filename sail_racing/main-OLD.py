from __future__ import annotations  # Automatically handle forward references for Boat and Race in RaceResult
import sys
import logging
from typing import List, Optional, cast
from datetime import datetime, timedelta
import pandas as pd
# ==============================================================
logger = logging.getLogger(__name__)
handler = logging.StreamHandler(sys.stdout)
formatter = logging.Formatter('%(levelname)-8s:%(name)-22s:%(lineno)4d: %(message)s')
handler.setFormatter(formatter)
logger.addHandler(handler)
logger.setLevel(logging.DEBUG)  # DEBUG, INFO, WARNING, ERROR
# e.g. logger.debug("var = \"{}\"".format(var), stack_info=True)
# logger.info("Array = {}".format(pformat(array)))
# ##############################################################
race_date_format = "%Y-%m-%d"
race_datetime_format = "%Y-%m-%d %H:%M:%S"
datetime_format = "%H:%M:%S"


class RaceResult:
    """Represents a boat’s result in a specific race, tracking finish time, elapsed time, and corrected time."""
    def __init__(self, boat: Boat, race: Race, finish_time_str: str):
        """
        :param boat:
        :param race:
        :param finish_time:
        :returns:
        """
        # Define the datetime format (adjust it based on your string format)
        self.boat = boat
        self.race = race
        if self.is_valid_datetime(finish_time_str, datetime_format):
            self.is_valid: bool = True
            self.finish_time: Optional[datetime] = datetime.strptime(finish_time_str, datetime_format)
            self.elapsed_time: Optional[timedelta] = self.finish_time - self.race.start_time  # Raw elapsed time
            self.finish_code: Optional[str] = None
        else:
            self.is_valid = False
            self.finish_time = None
            self.elapsed_time = None
            self.finish_code = finish_time_str  # e.g. "DNS" or "DSQ"
            logger.info("finish_type \t= {}".format(self.finish_code)) 
            logger.warning("Invalid finish time format \t= {}".format(finish_time_str)) 
        #
        # Calculate these in a separate step that processes all races:
        self.pre_race_handicap: float = 0
        self.scratch_placing: Optional[int] = None
        self.corrected_time: Optional[timedelta] = None # = self.elapsed_time * self.pre_race_handicap  # Adjusted time for fairness
        self.is_ignore_handicap_placing: bool = False  # True if this result is used to establish a handicap
        self.handicap_placing: Optional[int] = None
        self.race_performance: float = 0
        self.blend_factor: float = 0
        self.handicap_increment: float = 0    # change of handicap = self.post_race_handicap - self.pre_race_handicap
        self.post_race_handicap: Optional[float] = None
       

    def __repr__(self):
        return f"RaceResult(\"{self.boat.name}\", \"{self.race.name}\", Valid: {self.is_valid}, \
pre_race_handicap: {self.pre_race_handicap:.3f}, Finish: {self.finish_time.time()}, Finish Type: {self.finish_code}, Elapsed: {self.elapsed_time}, \
Race Performance: {self.race_performance:.3f}, Blend Factor: {self.blend_factor}, Handicap Inc: {self.handicap_increment:.3f}, \
Post Race Handicap: {self.post_race_handicap:.3f})"

    def __str__(self):
        s = f"CLASS {self.__class__.__name__}:\n"
        s += "race              \t= \"{}\"\n".format(self.race.name)
        s += "race number       \t= {}\n".format(self.race.number)
        s += "boat              \t= \"{}\"\n".format(self.boat.name)
        s += "is_valid          \t=  {} [T/F]\n".format(self.is_valid)
        s += "pre_race_handicap \t= {:6.3f} [-]\n".format(self.pre_race_handicap)
        s += "finish_time       \t= {} [H:M:S]\n".format(self.finish_time.time())
        s += "finish code       \t= \"{}\" [-]\n".format(self.finish_code)
        s += "elapsed_time      \t=  {} [H:M:S]\n".format(self.elapsed_time)
        s += "scratch_placing   \t=  {} [-]\n".format(self.scratch_placing)
        s += "corrected_time    \t=  {} [H:M:S]\n".format(self.corrected_time)
        s += "handicap_placing  \t=  {} [-]\n".format(self.handicap_placing)
        s += "is_ignore_handicap_placing \t=  {} [T/F]\n".format(self.is_ignore_handicap_placing)
        s += "race_performance  \t= {:6.3f} [-]\n".format(self.race_performance)
        s += "blend_factor      \t= {:6.2f} [-]\n".format(self.blend_factor)
        s += "handicap_increment\t= {:6.3f} [-]\n".format(self.handicap_increment)
        s += "post_race_handicap\t= {:6.3f} [-]\n".format(self.post_race_handicap)
        # s += "\t= {} [-]\n".format(self.)
        # s += "\t= {} [-]\n".format(self.)
        return s

    def is_valid_datetime(self, date_string, format="%Y-%m-%d %H:%M:%S"):
        try:
            datetime.strptime(date_string, format)
            return True  # Parsing successful
        except ValueError:
            return False  # Parsing failed
    
class Boat:
    """Represents a boat that competes in races, tracking performance history and a handicap rating."""
    def __init__(self, name: str, sail_number: int, pre_event_handicap: float = 1.05):
        self.name = name
        self.sail_number = sail_number
        # If race_results == [] then we use this handicap, else the value in the last race_results[-1]
        self.race_results: list[RaceResult] = []             # result history of races in order by race for this boat
        self.valid_race_results: list[RaceResult] = []       # those without DNS etc
        #
        self.pre_event_handicap: float = pre_event_handicap  # A multiplier where >1 means faster boats, <1 means slower boats
        self.blend_factors_full_trust: list[float] = [0.3]  # full trust in self.pre_event_handicap
        self.ignore_pattern_full_trust: list[bool] = [False]  # score all races
        self.blend_factors1: list[float] = [0.5, 0.3]  # 50% trust in self.pre_event_handicap  current race in calculating post race handicap
        self.ignore_pattern1: list[bool] = [False, False]  # score all races
        self.blend_factors2: list[float] = [1.0, 0.5, 0.3]     # 0% trust in self.pre_event_handicap, no valid self.pre_event_handicap
        self.ignore_pattern2: list[bool] = [True, False, False]  # Ignore first two races
        self.blend_factors = self.blend_factors2
        self.is_ignore_placings = self.ignore_pattern2  # a result may be valid but ignored while establishing handicaps.
        self.race_results_indexes: list[int] = []  # indexes to self.race_results

    def add_result(self, race_result: RaceResult):
        """Stores a race result from the boat’s perspective."""
        assert len(self.blend_factors) == len(self.is_ignore_placings)  # must match.
        valid_count: int = len(self.valid_race_results)
        # logger.debug("race_result.is_valid \t= \"{}\"".format(race_result.is_valid))
        # logger.debug("valid_count \t= {} [index]".format(valid_count))
        # logger.debug("len(self.blend_factors) \t= {} [index]".format(len(self.blend_factors)))
        # logger.debug("self.blend_factors \t= \"{}\"".format(self.blend_factors)) 
        if race_result.is_valid:
            if  valid_count >= len(self.blend_factors):
                race_result.blend_factor = self.blend_factors[-1]
                race_result.is_ignore_handicap_placing = False
                # logger.debug("race_result.blend_factor \t= {:6.3f} [-]".format(race_result.blend_factor)) 
            else:
                race_result.blend_factor = self.blend_factors[valid_count]
                race_result.is_ignore_handicap_placing = self.is_ignore_placings[valid_count]
                # logger.debug("race_result.blend_factor \t= {:6.3f} [-]".format(race_result.blend_factor)) 
            self.valid_race_results.append(race_result)
        self.race_results.append(race_result)

    # def save_valid_race_results(self):
    #     """Search all race results and store self.valid_race_results along with appropriate blend factors.
    #     Do this prior to handicapping and scroing.
    #     :returns:
    #     """
    #     assert len(self.blend_factors) == len(self.is_ignore_placings)  # must match.
    #     for result in self.race_results:
    #         valid_count: int = len(self.valid_race_results)
    #         if result.is_valid:
    #             if  valid_count >= len(self.blend_factors):
    #                 result.blend_factor = self.blend_factors[-1]
    #                 result.is_ignore_placing = False
    #             else:
    #                 result.blend_factor = self.blend_factors[valid_count]
    #                 result.is_ignore_placing = self.is_ignore_placings[valid_count]
    #             self.valid_race_results.append(result)
    #     return
       
    def get_race_results(self):
        """Return all races sorted by date."""
        return sorted(self.race_results, key=lambda r: r.race.date)

    def get_performance_over_time(self):
        """Analyze how corrected times change over multiple races."""
        return [(r.race.date, r.corrected_time) for r in self.get_race_results()]

    def get_most_recent_post_race_handicap(self, current_race_no: int) -> Optional[float]:
        """Search backwards through results to find the most recent valid one before the current race.
        :returns: post race handicap of last valid race.
        TODO MAYBE FIX THIS FOR BRAND NEW BOAT WITH NO HISTORY.
        """
        for result in reversed(self.race_results):
            if result.race.number == current_race_no - 1 and result.is_valid:  # previous race
                return result.post_race_handicap
        return self.pre_event_handicap  # couldn't find one

    def __repr__(self):
        return f"Boat(\"{self.name}\", Sail: {self.sail_number}, Handicap: {self.pre_event_handicap:.3f})"

    def __str__(self):
        s = f"CLASS {self.__class__.__name__}:\n"
        s += "name              \t= \"{}\" [-]\n".format(self.name)
        s += "sail_number       \t= {}\n".format(self.sail_number)
        s += "pre_event_handicap\t= {:.3f} [-]\n".format(self.pre_event_handicap)
        for race_result in self.race_results:
            s += race_result.__str__()
        # s += "\t= {} [-]\n".format(self.)
        # s += "\t= {} [-]\n".format(self.)
        return s


class Race:
    """Represents a single race within an event, involving multiple boats."""
    def __init__(self, name: str, race_id: int, event: "Event", date_str: str, start_time_str: str):
        self.name = name
        self.race_id = race_id  # used in Excel.
        self.event = event
        self.date: datetime = datetime.strptime(date_str, race_date_format)
        self.start_time: datetime = datetime.strptime(start_time_str, datetime_format)
        self.results: list[RaceResult] = []  # results for this race
        self.n_valid_finish_times: int = 0
        self.harmonic_mean_corrected_time: timedelta
        self.harmonic_mean_elapased_time: timedelta  # TODO
        self.number: int = 0                         # sequence number

    def __repr__(self):
        return f"Race({self.name}, Date: {self.date.date()}, Time: {self.start_time.time()})"

    def __str__(self):
        s = f"CLASS {self.__class__.__name__}:\n"
        s += "name                \t= \"{}\"\n".format(self.name)
        s += "date                \t= {} [-]\n".format(self.date)
        s += "start_time          \t= {} [-]\n".format(self.start_time.time())
        s += "n_valid_finish_times\t= {} [-]\n".format(self.n_valid_finish_times)
        s += "harmonic_mean_corrected_time\t= {} [-]\n".format(self.harmonic_mean_corrected_time)
        s += "harmonic_mean_elapased_time \t= {} [-]\n".format(self.harmonic_mean_elapased_time)
        for result in self.results:
            s += result.__str__()
        # s += "\t= {} [-]\n".format(self.)
        return s

    def results_to_excel_pandas(self):
        logger.debug("self.results \t= \"{}\"".format(self.results)) 
        data = []
        for result in self.results:
            data.append(
                [result.boat.name,
                 result.boat.sail_number,
                 self.race_id,
                 result.pre_race_handicap,
                 result.finish_time,
                 result.elapsed_time,
                 result.finish_code,
                 result.corrected_time,
                 result.is_ignore_handicap_placing,
                 result.race_performance,
                 result.blend_factor,
                 result.handicap_increment,
                 result.post_race_handicap,
                 ])
        df = pd.DataFrame(data, columns=["Boat Name",
                                         "Sail Number",
                                         "Race ID",
                                         "Pre-Race Handicap",
                                         "Finish Time",
                                         "Elapsed Time",
                                         "Finish Code",
                                         "Corrected Time",
                                         "Ignore Handicap Placing?",
                                         "Race Performance",
                                         "Blend Factor",
                                         "Handicap Increment",
                                         "Post-Race Handicap",
                                      ])
        logger.debug("df \t= \"{}\"".format(df))
        return df

    
    def calc_post_race_handicaps(self) -> None:
        """Apply ECHO formuala to update handicaps
        Exponential filter.
        This depends on your filter algorithm.
        :returns: None
        """
        # TODO Skip DNS etc.
        for result in self.results:
            if result.is_valid:
                result.handicap_increment = (result.race_performance - result.pre_race_handicap) * result.blend_factor
                result.post_race_handicap = result.pre_race_handicap + result.handicap_increment
            else:
                result.post_race_handicap = result.pre_race_handicap
        return

    def calc_race_performances(self):
        # Get pre-race handicaps:
        # logger.debug("self.results \t= \"{}\"".format(self.results)) 
        for i, result in enumerate(self.results):
            #logger.debug("result.boat.race_results \t= \"{}\"".format(result.boat.race_results))
            result.pre_race_handicap = result.boat.get_most_recent_post_race_handicap(self.number)
            # logger.debug("zpre_race_handicap \t= {:6.3f} [-]".format(zpre_race_handicap)) 
            # if self.number < 2:  # first race is number 1
            #     result.pre_race_handicap = result.boat.pre_event_handicap
            #     logger.debug("result.pre_race_handicap \t= \"{}\"".format(result.pre_race_handicap)) 
            # else:
            #     result.pre_race_handicap = result.boat.race_results[self.number-1].post_race_handicap  # no recent history
            #     logger.debug("result.pre_race_handicap \t= \"{}\"".format(result.pre_race_handicap)) 
        self.calc_corrected_times()
        self.n_valid_finish_times, self.harmonic_mean_corrected_time = self.calc_harmonic_mean_corrected_times()
        (_, self.harmonic_mean_elapased_time) = self.calc_harmonic_mean_elapsed_times()
        for result in self.results:
            result.race_performance = self.harmonic_mean_corrected_time / result.elapsed_time
        self.calc_post_race_handicaps()    
        # logger.debug("self.results \t= \"{}\"".format(self.results)) 
        return

    def calc_harmonic_mean_corrected_times(self) -> tuple[int, timedelta]:
        """Harmonic Average is the correct method to average speeds.
        :returns:  tuple (number of valid results, harmonic mean)

        """
        times: list[timedelta] = []
        # TODO add smarts for DNF, DSQ etc.
        for result in self.results:
            if result.is_valid and result.corrected_time is not None:
                times.append(result.corrected_time)
        return(len(times), self.harmonic_mean(times))

    def calc_harmonic_mean_elapsed_times(self) -> tuple[int, timedelta]:
        """Harmonic Average is the correct method to average speeds.
        :returns: tuple (number of valid results, harmonic mean)
        """
        times: list[Optional[timedelta]] = []
        # TODO add smarts for DNF, DSQ etc.
        for result in self.results:
            if result.is_valid and result.elapsed_time is not None:
                times.append(result.elapsed_time)
        return(len(times), self.harmonic_mean(cast(list[timedelta], times)))

    def calc_corrected_times(self):
        for result in self.results:
            if result.is_valid:
                result.corrected_time = result.elapsed_time * result.pre_race_handicap
            # logger.debug("result.elapsed_time \t= \"{}\"".format(result.elapsed_time))
            # logger.debug("result.pre_race_handicap \t= \"{}\"".format(result.pre_race_handicap)) 
        return

    def record_result(self, boat: Boat, finish_time_str: str):
        """Records a boat's finish time and calculates elapsed/corrected times."""
        result = RaceResult(boat, self, finish_time_str)
        self.results.append(result)  # we add it here
        boat.add_result(result)      # and we add it here (it should be the same object in memory!

    def get_results(self, use_corrected_time=True):
        """
        Returns race results sorted by either corrected time (default) or raw elapsed time.
        """
        key = lambda r: r.corrected_time if use_corrected_time else r.elapsed_time
        return sorted(self.results, key=key)

    # def harmonic_mean(self, values: timedelta):
    #     n = len(values)
    #     reciprocal_sum = sum(1/x for x in values)
    #     return n / reciprocal_sum

    def harmonic_mean(self, values: list[timedelta]) -> timedelta:
        n = len(values)
        total_reciprocal = sum(1 / td.total_seconds() for td in values if td.total_seconds() > 0)
        if total_reciprocal == 0:
            return timedelta(0)  # Avoid division by zero
        harmonic_mean_seconds = n / total_reciprocal
        logger.debug("timedelta(seconds=harmonic_mean_seconds) \t= \"{}\"".format(timedelta(seconds=harmonic_mean_seconds))) 
        return timedelta(seconds=harmonic_mean_seconds)


class Event:
    """Represents a sailing event that consists of multiple races."""
    def __init__(self, name: str):
        self.name = name
        self.races: List[Race] = []

    def add_race(self, race: Race):
        """Adds a race to the event."""
        race.number = len(self.races) + 1
        self.races.append(race)

    def get_overall_results(self, use_corrected_time=True):
        """Aggregates results across all races using corrected times or raw elapsed times."""
        boat_points = {}
        for race in self.races:
            for position, result in enumerate(race.get_results(use_corrected_time), start=1):
                boat_points[result.boat] = boat_points.get(result.boat, 0) + position  # Lower points are better
        return sorted(boat_points.items(), key=lambda x: x[1])

    def __repr__(self):
        return f"Event({self.name})"

    def __str__(self):
        s = f"CLASS {self.__class__.__name__}:\n"
        s += "name\t= {} [-]\n".format(self.name)
        for race in self.races:
            s += race.__str__()
        # s += "\t= {} [-]\n".format(self.)
        return s

    def races_to_excel_pandas(self):
        """Creates a neat Excel file of all the race results.
        This can be used to manually cross-check results.
        :returns: DataFrame suitable to write to Excel using
        with pd.ExcelWriter("zxl_test.xlsx", engine="openpyxl", mode="w") as writer:
        dfw.to_excel(writer, sheet_name="Processed Results", index=False)
        """
        # logger.debug("self.results \t= \"{}\"".format(self.results))
        n_first_columns = 2     # columns commmon to all races
        for (i, race) in enumerate(self.races):
            df_all = race.results_to_excel_pandas()
            df_race = df_all.iloc[:, n_first_columns:]  # remove leading columns
            # Insert new row of race ids:
            new_row = pd.DataFrame([[race.race_id for col in df_race.columns]], columns=df_race.columns)  # Ensuring column labels match
            df_race = pd.concat([df_race.iloc[:0], new_row, df_race.iloc[0:]]).reset_index(drop=True)
            if i == 0:
                df = df_race
                df_first_cols = df_all.loc[:, df_all.columns[:n_first_columns]]
                # Insert blank row matching new row above.
                new_row = pd.DataFrame([["" for col in df_first_cols.columns]], columns=df_first_cols.columns)  # Ensuring column labels match
                new_row.iloc[0, -1] = df_race.columns[0] + ":"  # add "Race ID:" label to last column
                df_first_cols = pd.concat([df_first_cols.iloc[:0], new_row, df_first_cols.iloc[0:]]).reset_index(drop=True)
                logger.debug("df_first_cols \t= \"\n{}\"".format(df_first_cols))
            else:
                df = pd.concat([df, df_race], axis=1)
        df = pd.concat([df_first_cols, df], axis=1)  # add leading columns
        return df
    
