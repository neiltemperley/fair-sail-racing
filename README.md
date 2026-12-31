# Fair Sail Racing

Handicaps, results and performance metrics for sailing races.

* Takes an Excel workbook of race results as input and creates web pages
  of results and performance metrics that you can publish or "print" as
  PDF.
* Calculates scratch and handicap results for a whole fleet, for divisions
  and for teams.
* Aims to be fairer than existing handicapping, particularly for short
  series and unknown boats.

**Status:** in development.  Check results before you publish them.

## Quick Start

You need a spreadsheet program that can save `.xlsx` files, such as Excel or
LibreOffice.  Type the commands below in a terminal.

### 1. Install

**New to Python or GitHub?**  Follow the [Installation
Guide](docs/Installation_Guide.md), which explains each step.

Otherwise, install [uv](https://docs.astral.sh/uv/getting-started/installation/),
then:

```
uv tool install --python 3.14 https://github.com/neiltemperley/fair-sail-racing/archive/refs/heads/main.zip
```

uv gets the right version of Python for you.

### 2. Make a Workbook

Make a folder for your series and go to it, then:

```
fair-sail-racing make-template --output My_Series.xlsx
```

Give each series its own folder, and name the workbook after the series.  Its
name is used in the names of the results:

```
My_Event/
  My_Series/
    My_Series.xlsx
    Results/
```

If the file already exists it is left alone and you are asked to choose
another name.

The new workbook contains an example series with invented boats.  Point at
a column heading to see help for that column.

### 3. Calculate the Results

```
fair-sail-racing calc-series My_Series.xlsx
```

The results are written to a folder named `Results` next to your workbook.
Open any of the `.html` files in your web browser.

* The results for the whole fleet are at the top, so they are easy to find.
* `Divisions`: the same tables for each division.
* `Teams`: team results.
* `Performance`: performance of the fleet, each boat and each race.
* `Race_Admin`: sign on/off sheet and competitor list.
* `Data`: the SailWave file, and a workbook for checking the calculations.

Folders are only created when there is something to put in them.

### 4. Enter Your Own Series

Replace the example data with your own:

1. *Event*, *Scratch Settings* and *Handicap Settings* sheets: describe
   the event and how it is scored.
2. *Competitors* sheet: list the boats and mark those competing as
   *Registered*.
3. *Race 1*, *Race 2* ... sheets: enter each race.  Delete the ones you
   don't need.

To print the sign on/off sheet and competitor list before the first race,
leave the boats and results in *Race 1* empty and calculate as usual.  Later
race sheets can be left empty too, until they are sailed.  With no race sheets
at all you get the same two files, and a warning.

Then calculate the results again.  If there is a mistake in the workbook the
program shows a table with the sheet and row to fix.

See the [Scorer's Guide](docs/Scorers_Guide.md) for how handicaps work and
what to do about unusual results.  For all options:

```
fair-sail-racing --help
fair-sail-racing calc-series --help
```

## Benefits

Produces clear and fairer performance handicapping as well as accurate
performance and risk appetite data for each boat in an open, transparent
way.

* Proper handling of handicaps for difficult scenarios such as short series
  and unknown boats.  In particular it avoids the problems of most software
  in current use such as obvious *bias* and (less obvious) *random results*.
* Also calculates performance metrics, including comparative consistency or
  risk appetite.
* Handles any number of divisions or teams.
* Uses Excel for input.
  * This is fast and flexible, with cut-and-paste and other Excel features to
    ease data entry.
  * This mirrors how Race Officers deal with results data.
  * It can create a template workbook to get you started.
  * Easy to keep track of historical performance and handicap data for all
    boats, including those not competing in the current series.
  * Lets the scorer focus on managing results and not on learning software.
  * Flexible competitor data management.
* Open approach.  Data and interim calculations are provided for examination.
* Exports results for publishing with other systems, e.g. SailWave.

## What's New Compared to Others

* Introduces a *Universal Sailor Rating* as a measure of competitor
  performance.  (With some caveats this targets an international skill
  rating.)
* Introduces confidence levels for pre-series handicaps, from *Zero*
  confidence for an unknown boat to *High* confidence for a well known boat.
* Uses *Handicap Establishment Races* (code HER) as a key concept vital to
  obtaining fair results over a series.  HERs are races that each boat
  discards when a valid handicap is not yet established.
* No inherent bias, minimal randomness.
* Accurate performance data and risk appetite data for each boat with
  universal applicability.
* Provides extensive performance metrics at competitor and fleet level.
* Very few software options and quirks to learn.
* Assistance to manage handicaps between series.
* Flexible data entry, e.g. create extra columns for notes and to capture
  copies of conflicting or suspect data.
* Progressive series scores show how the series lead changes during a series.
* Calculations are transparent and easy to cross-check.

## Technical Features

* Uses the *Harmonic Mean of Corrected Elapsed Times* as the *Reference
  Elapsed Time* for performance and handicap calculations.  This is robust
  and better than using a median, for example.  You can safely drop outliers
  when using this technique.
  * It is least affected by *Unbalanced Fleet Mix*, i.e. when all fast boats
    are away.
  * Unrepresentative results, e.g. after gear failure, can be left out of the
    handicap calculations with *Handicap Exclude* (code HCX).  The program can
    check whether a result is unusual for that boat.
* Eliminates common *Fast Boat Bias* at the beginning of a series due to
  starting all boats on the same handicap, or when the fleet mix is
  unbalanced.
* Uses *Exponential Moving Averages* for handicapping, similar to RYA.  This
  avoids the potential lingering bias of *Moving Averages* and provides more
  flexibility during *Handicap Establishment*.
* Based on methods developed by Neil Temperley, to be described in a handbook,
  *"Sailing Performance and Handicapping"* (in preparation).

## For Developers

The project uses [Poetry](https://python-poetry.org/):

```
git clone https://github.com/neiltemperley/fair-sail-racing.git
cd fair-sail-racing
poetry install
poetry run pytest
poetry run fair-sail-racing --help
```

These `calc-series` options write extra workbooks to a `Debug` folder with the
results.  You can delete that folder at any time.

* `--debug-tables`: an Excel copy of every HTML table.
* `--cross-check`: details of the handicap cross-check.

Design notes are in [docs](docs/).  Please report problems on the
[issues page](https://github.com/neiltemperley/fair-sail-racing/issues), but
never attach a workbook containing real names.

## Author

Neil Temperley (PhD) has a background in measurement science and a PhD in
Fluid Dynamics.

## Licence

[MIT](LICENSE)
