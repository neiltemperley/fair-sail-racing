# Architecture

## Design Notes
* I tested a lot of different designs and altered the code favouring
  robust designs.  So the current version should be pretty robust.
* I've favoured flexibility and extendability.
* I output a nice diagnostics Excel file.

## Code Structure
* Updated: 2026-12-20
``` bash
cd src
tree -d -L 5 -I '__pycache__|.git'
```
```text
.
└── fair_sail_racing
    ├── adapters             # Interface to human input/output.
    │   ├── excel
    │   │   ├── models       # Sheet-specific code.
    │   │   ├── specs        # Sheet and Column specifications.
    │   │   ├── validation   # Validation of Column data from input Excel file.
    │   │   └── writers      # Writing excel files for diagnostics and input to other programs.
    │   └── presentation     # User-friendly nice output.
    │       ├── exporters
    │       ├── html_templates # Templates used by export code.
    │       ├── specs          # Specifications of output tables.
    │       ├── styling        # Styling of data columns/cells.
    │       └── views          # Create pandas views that become display tables.
    ├── domain                 # Key areas requiring special attention.
    │   ├── competitors
    │   └── handicap
    ├── pipeline         # The pipeline of sequential processing.
    │   ├── analysis     # Competitor and Fleet analytics.
    │   ├── race         # Race placings, results and scoring codes.
    │   └── series       # Series scoring, tie breaks, divisions and teams.
    └── schema            # Column names used in Excel and pandas.
```


### General ###
* Makes extensive use of pandas dataframes.


## Programmer Notes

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
```
RACE_NO	ID	Age_Placing	Age_Points	Performance_Placing	Performance_Points
1	A01	1	1	2	2
1	B02	2	2	1	1
1	C03	3	3	1	1
2	A01	1	1	1	1
2	B02	2	2	2	2
2	C03	3	3	1	1

```
