# Issues

# No-Reply Email
354752421+neiltemperley@users.noreply.github.com

## Team Notes
### Team Race Types
  * Team Totals = Race by Race team total scores with Team Level Discards.  Team Level discards treat each team like a boat.
	* Team placing by members total score in a race (not times).
	* DSC, DSQ, RDG etc apply a single team member level before calculating Team Total.
	* Note: HERs affect individual competitors but affect all teams equally. 
	* Example Names: 
	```
		#POINTS_RACE_TEAM_TOTAL_HANDICAP   # Total member race score.
		# POINTS_RACE_TEAM_PLACING_HANDICAP # Race score based on RANK_RACE_TEAM_TOTAL_HANDICAP
		RANK_RACE_TEAM_TOTAL_HANDICAP     # Race rank from POINTS_RACE_TEAM_TOTAL_HANDICAP
		# POINTS_SERIES_TEAM_TOTAL_HANDICAP # Sum of each POINTS_RACE_TEAM_TOTAL_HANDICAP with Discards
		# POINTS_SERIES_TEAM_PLACING_HANDICAP # Sum of POINTS_RACE_TEAM_PLACING_HANDICAP with Discards
		
		POINTS_RACE_TEAM_PLACING_HANDICAP_LIST # Member points within race.
		#POINTS_SERIES_TEAM_PLACING_HANDICAP_NET_LIST # ...
		#POINTS_SERIES_TEAM_PLACING_HANDICAP_GROSS_LIST # ...
		
		POINTS_SERIES_TEAM_TOTAL_HANDICAP_NET_LIST   # List of team totals AFTER discards (used for series scoring).
		POINTS_SERIES_TEAM_TOTAL_HANDICAP_GROSS_LIST # List of team totals BEFORE discards (used for series scoring).
		POINTS_SERIES_TEAM_EOS_HANDICAP     # Sum of End-of-Series member scores.
		RANK_SERIES_TEAM_TOTAL_HANDICAP   # Series rank from POINTS_SERIES...
		# RANK_SERIES_TEAM_PLACING_HANDICAP 
		RANK_SERIES_TEAM_EOS_HANDICAP 
	```
  * Team End-of_Series = Combined result of best team members.
  * Note: A team can have LESS members but not more than the prescribed number.
	If we had more we'd have to decide who to drop per race which is complex.

## 🐞 Bugs / Checks
  * [ ] 2026-11-09 15:11: Not recognising competitors in DAC sheet.
  * [ ] 2026-11-09 20:24: Check validation rules on all columns of all sheets.
  * [ ] 2026-11-08 12:17: Check empty race sheet behaviour.
  * [ ] 2026-11-08 10:43: Crash. Races boat number and time missing but comment.
  * [ ] 2026-10-26 09:30 Crash if blank line in middle of race.
  * [ ] 2026-11-07 08:41 Bug Fix.  Missing IDs in races. Move validate_race_competitors() to competitor data. Requires proper Col.ID values.
  
  * [ ] 2026-10-23 10:55: Some issue with team scoring. CHECK when teams enabled.
  * [ ] 2026-10-23 09:33: is_column_required should be deprecated or fixed to work. See RACES.
  * [ ] 2026-10-22 12:55: Check Teams.  Getting warning messages.
  
  * [ ] 2026-10-20 18:01: In html_tables.py Need canonical(SemanticCol.RANK_RACE, fleet=FleetType.HANDICAP), for colouring.  Add colreq() is_visible option!
  * [ ] 2026-10-20 18:16: ⚠️ Extra column(s) found that are ignored are: "Division: Other", "2025-26 States Registered", "Division: Helm".
  See sheet 'Competitors' in workbook '20261003 TT1-JBSC-v02.xlsx'.
  ...INCORRECT REPORTING HERE... THESE ARE NOT EXTRA COLUMNS BUT VALID.
  
   ```
   df = self.validate_raw_data(df)
         ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
  File "/home/neil/Documents/Neils_Creations/Python/FairSailRacing/src/fair_sail_racing/adapters/excel/models/races.py", line 235, in validate_raw_data
    df_types = df_classify_cell_types(df, self.sheet_spec)
               ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
  File "/home/neil/Documents/Neils_Creations/Python/FairSailRacing/src/fair_sail_racing/adapters/excel/validation/type_classifier.py", line 156, in df_classify_cell_types
    raise ValueError(f"Columns not found in DataFrame: {missing_columns}")
ValueError: Columns not found in DataFrame: [<Col.COMMENT: 'Comment'>]
```
  
    * [ ] 2026-10-18 16:16: This
	```
	                                                ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
  File "/home/neil/Documents/Neils_Creations/Python/FairSailRacing/src/fair_sail_racing/pipeline/series/series_division_scorer.py", line 186, in compute_progressive_scores
    df_races_scored.groupby(division_group_cols)[Col.TEAM_NAME]  #
    ~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~^^^^^^^^^^^^^^^
  File "/home/neil/.cache/pypoetry/virtualenvs/fair-sail-racing-nBrqJp-v-py3.11/lib/python3.11/site-packages/pandas/core/groupby/generic.py", line 1951, in __getitem__
    return super().__getitem__(key)
           ^^^^^^^^^^^^^^^^^^^^^^^^
  File "/home/neil/.cache/pypoetry/virtualenvs/fair-sail-racing-nBrqJp-v-py3.11/lib/python3.11/site-packages/pandas/core/base.py", line 245, in __getitem__
    raise KeyError(f"Column not found: {key}")
KeyError: 'Column not found: Team Name'
```


  
 - [x] 2026-10-07 18:42: Divisions are broken.
 
 - [ ] 2026-09-09 12:10: Check Usage: POINTS_RACE vs POINTS_RACE_ADUSTED
 - [ ] 2026-10-07 07:41: Clean/check TODO and FIXME
 - [x] 2026-10-07 07:48: CHECK: TEAM size hardwired not read sheet.
 - [x] 2026-10-07 07:48: CHECK: Team discards read from settings sheet.
 - [x] 2026-10-07 08:32: Team blue has no dummy extra members in lists. Is this OK?
 - [x] 2026-10-07 07:48: CHECK: Handicap write-back.
 - [x] 2026-10-07 08:51: Team Hcp Points  is int64 should be float64. Team Member Hcp Pts: Race is list and is correctly object
 - [x] 2026-10-07 08:59: A competitor with missing CREW etc, can be labelled like Fill In team member because of pd.NAs.
 - [x] 2026-09-13 14:31: Internals.xlsx Scratch columns missing.
 - [x] 2026-09-22 18:57: pattern match on columns occurs twice on raw name and canonical name.  So pattern must match canonical name. Don't match
 - [x] 2026-09-25 08:11: Reading... comments create extra rows creates missing errors.
 - [x] 2026-09-29 08:13: Crashes during scoring if Competitors sheet TEAM column not present.
 - [x] 2026-09-29 08:14: Crash if Yardstick sheet not present.
 - [x] 2026-09-29 08:21: Error if Team Settings sheet not present.
 - [x] 2026-09-29 08:28: Note: Competitors requires a Class column.
 - [x] 2026-09-29 08:31: Crash if Competitors sheet TEAM column is empty (or has N/As)?
 - [x] 2026-09-30 08:20: Competitors Sheet doesn't ignore extra rows due to extra length of Col.COMMENTS.
 - [x] 2026-09-30 16:31: Races crash when too many elapsed times without sails nunmbers
 - [x] 2026-09-30 16:32: Races: Empty sail numbers are detected as duplicates.
 - [x] 2026-09-30 17:49: Races errors.  Not showing column data in errors.
 - [x] 2026-10-01 15:52: Scoring unregistered boats can crash.  Do we give them max scores or ignore.  Some can get NA which crashes code.
 - [x] 2026-10-01 18:23: Crash when unknown boat sails Race 2 but not when it sails race 1.
 - [x] 2026-10-01 18:47: Zero confidence requires a Pre-Series Handicap.
 - [x] 2026-10-05 08:37: Race data Error reported for missing times for boat with no sail number entry
 - [x] Check fleet size for penalties make sense.
	   
	   
## ✅ TODOs
 - [x] 2026-10-09 07:51: Check/fix team discards.
 - [x] 2026-10-09 07:51: Maybe reverse cross calculation check.
	   
## ✅ Features/TODOs

### Confidence Interval Student's t factor
* See Latex notes
```
from scipy.stats import t

confidence: float = 0.95
n_eff: float = 9

t_critical: float = t.ppf(
    (1 + confidence) / 2,
    df=n_eff - 1,
)
```
### General
- [ ] 2026-11-05 07:06: Ensure add competitor adds a unique ID, and maybe report.
- [ ] 2026-10-29 07:12: Add Aliases column to competitors, e.g. NTDL2872, 2872, AUS 2903
- [ ] 2026-10-29 07:12: Add AVE average points Score Code as alternative to DNC.
- [ ] Maybe use 'Hull/Sail No' instead of 'Sail No'.
- [ ] Since the terminal is a bit daunting for many; make a very simple GUI:
	- [ ] To help user select the input Excel sheet.
	- [ ] View error messages.
- [ ] Implement PySide6
- [ ] Check windows version will work.
- [ ] Gnuplot? graphs of performance, risk.  Maybe performance vs risk.
- [x] Reindex tidy.


### Teams
- [ ] 2026-10-17 07:30: TEAMS: Add notes.
- [ ] 2026-10-17 07:30: TEAMS: Turn on handicapping with Team Totals

 - [ ] 2026-10-07 09:07: TEAMS: Do we create dummy competitors to fill small teams! With names like fill in or Make Up.???
 - [ ] 2026-10-07 07:57: TODO: Clean up series team view.

- [ ] 2026-09-30 08:12: TEST: Team Settings sheet required IF valid Col.TEAM specified in competitors sheet.
- [ ] Table to show progressive results.


## TEAMS and Groups
NOTE: Each race should only feature members from the relevant teams, e.g. Red vs Blue.  Green team members should be marked DNC.

- [ ] Check column name validation
#### Settings
- [ ] Check settings validation on Teams.
- [ ] Scoring types, e.g. end of series.


# Project Notes to Self — FairSailRacing

## Notes on Race Entry Errors

```
Check if an ID UnregisteredUnKnownThisRace and is found in less than 50% or races.
If UnregisteredUnKnownSeries 
	report warning and continue.
Else 
	If UnregisteredKnown report warning and continue.
	If PossibleTypo combine with ExpectedMissing and report error and stop.
	Else If ExpectedMissing report and continue.
```


### PossibleTypo, Data Recording Error i.e. Unregistered probably Unknown
* Probability = HIGH
* Unknown boat, not Registered, probably appears in **one or few** races.  
* Probably not in Competitors sheet.
* Very likely if matched by ExpectedMissing below.
* Most likely if close spelling to ExpectedMissing below.
* Could be UnregisteredUnKnownSeries [or by fluke UnregisteredKnown.]
* Action, Software: 
  * PossibleTypo if it occurs in **less than 50% of races**, otherwise UnregisteredUnKnownSeries OR UnregisteredKnown.
  * Report alongside ExpectedMissing below.
  * Report by race.
* Action, User: Fix typo!
  
### ExpectedMissing.
* Probability = HIGH
* Registered boat not in race.
* Doesn't appear in a race.  May be a typo.  May be a DNC.
* Action, Software: 
  * Compare count to Typo.
  * Report carefully.  Can have a lot of these and swamp user.
  * Report by boat OR by race if Typo.
* Action, User: Best to explicitly add to each race.

### UnregisteredKnown
* Probability = MEDIUM
* Not registered, but discovered in Competitors sheet.
* Possible Error Forgot to mark as Registered, or flukey Typo.
* Action, Software: 
  * Report by boat.
* Action: User: Mark as registered.

### UnregisteredUnKnownSeries`, i.e. Visitor
* Probability = LOW
* Unknown boat, not Registered, appears in **multiple** races.
* Not clearly distinguishable from Typo!
* Possible User Error: Forgot to add to registered list.
* Action: Software: 
  * UnregisteredUnKnownSeries if it occurs in **more than than 50% of races**,
  * Add as unregistered competitor, add as DNC to missing races.
  * BUT, this action creates UnregisteredKnown or ExpectedMissing reporting for lots of races! Bad!
* Action, User: Decide to created Competitor entry and Register.


## Run code:
See also pyproject.toml

``` bash

cd FairSailRacing

poetry env activate

python -m fair_sail_racing.cli calc-series Race_Series-Template.xlsx
	```
## Debugging with emacs
```text

M-x dape

then when prompted: adaptor? = fair-sail-racing
```

## Testing
Need to create comprehensive testing template.  Produce this
automatically.
Demonstrate tie-breaking; effect of redress on handicap results.


# Text
(setq markdown-command "markdown_py -x tables")

High
| Races | Algorithm | Pre Series Hcp | R1  | R2  | R3  |
| 1     | EMA       | 70%            | 30% | -   |     |
| 2     | EMA       | 49%            | 21% | 30% | -   |
| 3     | EMA       | 34%            | 15% | 21% | 30% |


## 🚀 Goals



## 🧠 Thoughts
* None!


## Design Notes
* I tested a lot of different designs and altered the code favouring
  robust designs.  So the current version should be pretty robust.
* I've favoured flexibility and extendability.
* I output a nice diagnostics Excel file.

## Programmer Notes


### df_races 
Contains times.
Long format.

## df_for_placings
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



# Developer Notes #

### Bash: ###

``` bash
\# cd FairSailRacing/
poetry env activate
python -m fair_sail_racing.cli --help

```

# Code Structure
* Updated: 2026-09-09 12:41
``` bash
tree -d -L 5 -I '__pycache__|.git'
```
```text
.
└── fair_sail_racing
    ├── adapters             # Interface to human input/output.
    │   ├── excel
    │   │   ├── models       # Sheet specific code.
    │   │   ├── specs        # Sheet and Column specifications.
    │   │   ├── validation   # Validation of Column data from input Excel file.
    │   │   └── writers      # Writing excel files for diagnostics and input to other programs.
    │   └── presentation     # User-friendly nice output.
    │       ├── exporters
    │       ├── html_templates # Templates used by export code.
    │       ├── specs          # Specitications of output tables.
    │       ├── styling        # Styling of data columns/cells.
    │       └── views          # Create pandas views that become display tables.
    ├── domain                 # Keys areas requiring special attention.
    │   ├── competitors
    │   ├── handicap
    │   └── races
    ├── pipeline         # The pipleline of sequential processing.
    │   ├── analysis     # Competitor and Fleet analytics.
    │   ├── placing      # Race placings.
    │   ├── scoring      # Series scoring and tie breaks.
    │   └── scratch
    └── schema            # Column names used in Excel and pandas.
```


### General ###
* Makes extensive use of pandas dataframes.



<!-- Local Variables: -->
<!-- fill-column: 160 -->
<!-- End: -->


