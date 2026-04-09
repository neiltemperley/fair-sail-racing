# Project Notes to Self — FairSailRacing

## Testing
Trial handicapping tool. To read and write Calc/Excel files.

## 🚀 Goals
* Add yardstick

## ✅ TODOs
<!-- - [ ] Wrap CLI with better error messages -->
<!-- - [ ] Plot lift coefficient vs. shape parameter -->
<!-- - [ ] Add tests for `WorkSegment` -->

## 🧠 Thoughts
<!-- - Consider splitting `core.py` into smaller modules -->
<!-- - `WorkSegment` needs a clearer data contract (e.g., expected dict keys) -->
<!-- - Pyright needs `node >= 14` — fix by using `nvm` -->

## 🐞 Bugs/Issues
<!-- - [ ] Relative import breaks when running `cli.py` directly -->
<!-- - [ ] Some `.dat` profiles crash on parse — investigate -->
<!-- `load_profiles` -->
[] Missing start time.



# Design
### df_races 
Contains times.
Wide format.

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
