# Usage: pytest -s # to show printouts
#
#mport pytest
from datetime import datetime, timedelta
from sail_racing.main import Boat, Race, RaceResult, Event  # Adjust based on your package structure

def ztest_race_result():
    """Test that elapsed and corrected times are calculated correctly."""
    boat = Boat("Sea Breeze", 0.95)
    event = Event("Summer Regatta")
    # start_time = datetime(2025, 2, 1, 10, 0, 0)
    start_time_str = "2025-02-01 10:00:00"
    finish_time_str = "2025-02-01 10:30:00"
    
    race = Race("Race 1", 1, event, "2025-02-01 00:00:00", start_time_str)
    race_result = RaceResult(boat, race, finish_time_str)

    assert race_result.elapsed_time == timedelta(minutes=30)
    assert race_result.corrected_time == timedelta(minutes=30) * boat.pre_event_handicap  # Corrected time

    
def test_event():
    # Create boats with different handicaps
    boat1 = Boat("Sea Breeze", 1.05)  # Faster boat
    boat2 = Boat("Wave Rider", 1.00)  # Standard boat
    boat3 = Boat("Storm Chaser", 0.95)  # Slower boat

    # Create event
    event = Event("Summer Regatta")

    # Define race start times
    race1_start = "10:00:00"
    race2_start = "14:00:00"

    # Create races
    race1 = Race("Race 1", 1, event, "2025-02-01", race1_start)
    race2 = Race("Race 2", 2, event, "2025-02-03", race2_start)

    # Record results (actual finish timestamps)
    race1.record_result(boat1, "10:30:00")  # 30 mins elapsed
    race1.record_result(boat2, "10:28:00")  # 28 mins elapsed
    race1.record_result(boat3, "10:32:00")  # 32 mins elapsed
    race1.calc_race_performances()
    race1.calc_post_race_handicaps()
    
    race2.record_result(boat1, "14:25:00")  # 25 mins elapsed
    race2.record_result(boat2, "14:27:00")  # 27 mins elapsed
    race2.record_result(boat3, "14:24:00")  # 24 mins elapsed
    race2.calc_race_performances()
    race2.calc_post_race_handicaps()

    # Add races to event
    event.add_race(race1)
    event.add_race(race2)

    # Handicapping:
    # for race in event.races:
    #     race.calc_race_performances()
    #     race.calc_post_race_handicaps()
        
    # Print race results
    print("Race 1 Results (Corrected Time):", race1.get_results())
    print("Race 2 Results (Corrected Time):", race2.get_results())

    # Print overall event results
    print("Overall Event Results:", event.get_overall_results())

    # Print a boat's race history
    print("Boat 1 Race History:", boat1.get_race_results())

    # Print boat performance over time
    print("Boat 1 Performance Over Time:", boat1.get_performance_over_time())

    print(event)
    assert True
 
if __name__ == "__main__":
    #etup_logging()
    #ogging.getLogger(__name__).info("Application started")
    test_event()
