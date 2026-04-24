# Neils Code to Calculate Handicaps and Performance #

## Usage:
* Takes Excel files as input and creates Excel as output or SailWave.
* Can output HTML results.

## Benefits:
Produces clear and fairer performance handicapping as well as accurate
performance and risk appetite data for each boat in an open,
transparent way.

* Proper handling of handicaps for difficult scenarios such as short
  series and for Unknown boats.  In particular avoids the problems of most
  software in current use such as obvious *bias and (less obvious)
  random results*.
* Also calculates performance metrics, including comparitive consistency or
  risk appetite.
* Handles any number of Divisions or Teams.
* Uses Excel for input.
      * This is fast.  Enabling cut-and-paste and using Excel features to
    	ease data entry.
	  * This mirrors how Race Officers deal with results data.
      * Option to create template files to get started.
      * Easy to keep track of historical performance/handicap data for all
		boats, including those not competing in the current series.
* Open approach. Data and interimim calculations are provided for
  examination.
* Export-ready data; for export results to other systems for
  publishing, e.g. SailWave. 
  
## What's New
* Introduces condifence levels for pre-series handicaps --- from *Zero
  Confidence* for an *Unknown Boat* to 100% Confidence for a *well
  known* boat.
* Introduces *Handicap Establishment Races* (code HER) as a concept
  vital to obtaining fair results over a series.  HERs are races that
  a each boat discards since a valid handicap is not yet established.
* No inherent bias, minimal randomness.
* Accurate performance data and risk appetite data for each boat with
  universal applicability.
	
## Technical Features: 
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


### General ###
* Makes extensive use of pandas dataframes.
