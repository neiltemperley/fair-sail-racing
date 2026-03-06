# Neils Code to Calculate Handicaps and Performance #

## Usage:

* Takes Excel files as input and creates Excel as output or SailWave.

* Can output HTML results.


## Benefits:
* Uses Excel for input.  This is fast.  Enabling cut-and-paste and
  using Excel features to ease data entry.
  - Option to create template files to get started.
  
* Proper handling of handicaps for Unknown boats and short series.

* Deals with varying levels of condifence of handicaps for boats. From
  *Zero Confidence* for an *Unknown Boat* to 100% Confidence for a *well
  known* boat.
  
* Introduces *Handicap Establishment Races* (code HER) as a concept vital to
  obtaining fair results over a series.  HERs are races that should be discarded as
  part of establishing a valid handicap for one, several or all boats.
  - The number of HERs required depends on the level of confidence in
    a boat's *Pre-Series Handicap*.
	
* Calculates performance metrics, including comparitive consistency or
  risk taking.
  
* Uses *Harmonic Means of Correct Elapsed Time* as the *Reference
  Elapsed Time* for performance and
  handicap calculations.  This is the most robust and better than using a
  Median for example.  You can safely drop outliers when using this
  technique.
  - It is least affected by *Unbalanced Fleet Mix*, i.e. when all fast
    boats are away.
	
* Eliminates common *Fast Boat Bias* at the beginning of a series or
  when the fleet mix is unbalanced.
  
* Based on Neil Temperley's handbook *"Sailing Peformance and
  Handicapping"*.
  
* Uses *Exponential Moving Averages* for handicapping similar to RYA.
  This avoids potential lingering bias of *Moving Averages* is poorly
  suited to short series and provides more flexibility during
  *Handicap Establishment*.


# Developer Notes #

### Bash: ###

``` bash
\# cd FairSailRacing/
poetry env activate
python -m fair_sail_racing.cli --help

```

## File Structure

* File structure with code under src is recommended.

### General ###
* Makes extensive use of pandas dataframes.

* For consistency a copy of a mean value (for example) is stored
  against every entry [as opposed to a special row for mean values].
