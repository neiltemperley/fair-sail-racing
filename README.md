# Fair Sail Racing - Code to Calculate Handicaps and Performance for Racing Sailors #

## Usage:
* Takes Excel files as input and creates extensive HTML tables of
  results and performance metrics that can be published to the web or
  "printed" as PDF.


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
      * This is fast and flexible.  Enabling cut-and-paste and using Excel features to
    	ease data entry.
	  * This mirrors how Race Officers deal with results data.
      * Option to create template files to get started.
      * Easy to keep track of historical performance/handicap data for all
		boats, including those not competing in the current series.
	  * Lets the scorer focus on managing results and not on learning
        software.
	  * Flexible competitor data management.
* Open approach. Data and interimim calculations are provided for
  examination.
* Export-ready data; for export results to other systems for
  publishing, e.g. SailWave. 
  
## What's New Compared to Others

* Introduces a *Universal Sailor Rating* as a measure of competitor
  performance. [With some caveats this targets an international skill
  rating.]
* Introduces condifence levels for pre-series handicaps --- from *Zero
  Confidence* for an *Unknown Boat* to 100% Confidence for a *well
  known* boat.
* Uses *Handicap Establishment Races* (code HER) as a key concept
  vital to obtaining fair results over a series.  HERs are races that
  each boat discards when a valid handicap is not yet established.
* No inherent bias, minimal randomness.
* Accurate performance data and risk appetite data for each boat with
  universal applicability.
* Provides extensive performance metrics at competitor and fleet level.
* Very few software options and quirks to learn.
* Assistance to manage handicaps between series.
* Flexible data entry, e.g. create extra columns for notes and to
  capture copies of conflicting or suspect data.
* Progressive series scores show how the series lead changes during a
  series.
* Calculations are transparent and easy to cross-check.
	
## Technical Features: 
* Uses *Harmonic Means of Corrected Elapsed Time* as the *Reference
  Elapsed Time* for performance and
  handicap calculations.  This is robust and better than using a
  Median for example.  You can safely drop outliers when using this
  technique.
  - It is least affected by *Unbalanced Fleet Mix*, i.e. when all fast
    boats are away.
  - Mark an unrepresentative result, e.g. after gear failure, with
    *Handicap Exclude* in the race sheet.  The boat keeps its place and
    points, but the result doesn't affect any handicap.  It is shown
    with the code HCX.
	
* Eliminates common *Fast Boat Bias* at the beginning of a series due
  to starting all boats on the same handicap; or
  when the fleet mix is unbalanced.
  
* Based on Neil Temperley's handbook *"Sailing Peformance and
  Handicapping"*.
  
* Uses *Exponential Moving Averages* for handicapping similar to RYA.
  This avoids potential lingering bias of using *Moving Averages* and
  provides more flexibility during *Handicap Establishment*.

## Author
Neil Temperley (PhD)
Neil has a background in measurement science and a PhD in Fluid Dynamics.
