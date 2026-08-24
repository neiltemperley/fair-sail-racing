# Project Notes to Self — FairSailRacing

## Testing
Need to create comprehensive testing template.  Produce this
automatically.
Demonstrate tie-breaking; effect of redress on handicap results.

## 🚀 Goals


## ✅ TODOs
* Table to show progressive results.
* Do teams.
* Since the terminal is a bit daunting for many; make a very simple GUI:
  * To help user select the input Excel sheet.
  * View error messages.
* Embed recommended handicap HER/Discard patterns in template file.
* Implement ded handicap HER/Discard patterns in template file.
* Implement PySide6
* Check windows version will work.
* Create dummy columns in not essential and not present.

## 🐞 Bugs/Issues
* Fix recommended handicap HER/Discard patterns in template file.
* Check definition of Discards for Handicap is now **extra discards**!!!!
* Check fleet size for penalties make sense.
* 2026-08-23 16:13: **Crash** when Race Name heading is deleted in a Race
  sheet.  Problem when is_column_required=False, 
  * Crash when Scoring Code OR Col.SCORING_PENALTY_OR_REDRESS Column missing.

* 2026-08-24 10:47: Differences in Handicap Sheet to Scratch Sheet. Sanity check internals missing Race Name etc in Scratch sheet.
  


## 🧠 Thoughts
* None!


# Design Notes
* I tested a lot of different designs and altered the code favouring
robust designs.  So the current version should be
pretty robust.
* I've favoured flexibility and extendability.
* I output a nice diagnostics Excel file.

## Programmer Notes
* Most columns must be present.  A column like Comments is an
  exception because it is never used or printed.
  * However, some columns can safely be empty of data.


### df_races 
Contains times.
Long format.

## placings_ready
* Append division counts for placings.

### df_placings
* Minimal race data (SCORING_CODES, REDRESS) with placing points
  appended.
* (Col.RACE_NO, Col.ID, Col.DIVISION)  

2️⃣ Long-format placings (df_placings_long)

Here we melt divisions into long form:

RACE_NO	ID	DivisionType	Division	Placing	Points  Hcp Placing  HcpPoints
1	    A01	Age	            Masters	    1	    1
1	    B02	Age	            Apprentice	2	    2
1

Can do this:
df_placings_long.groupby(['ID','Division']).Points.cumsum()

Pivot for reporting

RACE_NO	ID	Age_Placing	Age_Points	Performance_Placing	Performance_Points
1	A01	1	1	2	2
1	B02	2	2	1	1
1	C03	3	3	1	1
2	A01	1	1	1	1
2	B02	2	2	2	2
2	C03	3	3	1	1

```

```

## 📎 Links
