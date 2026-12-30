# Scorer's Guide

How to run a series with Fair Sail Racing: what to do, and when.

* For features see the [README](../README.md).
* The theory will be covered in Neil Temperley's handbook *"Sailing
  Performance and Handicapping"* (in preparation).

In this guide:

* **Bold** is a column name, e.g. **Finish Time**.
* `This style` is something you type, e.g. `Yes` in a cell.
* *Italic* is a sheet name, e.g. the *Competitors* sheet, or a new term.

## 1. Setting Up a Series

All data is read from one Excel workbook.

### Make a Workbook

Make a folder for the series.  In that folder, start with a template, which
contains an example series:

```
fair-sail-racing make-template --output My_Series.xlsx
```

Name the workbook after the series, because its name is used in the names of the
results.  If an event has several series, give each one its own folder:

```
My_Event/
  Spring_Series/
    Spring_Series.xlsx
    Results/
  Club_Championship/
    Club_Championship.xlsx
    Results/
```

The program makes the `Results` folder for you.

Much of the workbook is self-explanatory, and each column heading has help
text.  Point at a heading to see it.

### List Your Competitors

Add your competitors to the *Competitors* sheet.  Over time this sheet becomes
a simple but powerful database of past and present competitors that you can
carry from one event to the next.  It will help you choose each
**Pre-Series Handicap** for the next event you manage.

For each competitor:

1. Enter a unique **Competitor ID**.  One boat can have several entries, each
   with its own ID.  This is useful when a change, such as a different crew or
   sail size, warrants a different handicap.
2. Enter one or more **Alias Numbers**, separated by commas.  These are the
   numbers that may be recorded for the boat in a race.  Usually they are its
   sail number and any other sail numbers it may use.  Several entries can have
   the same alias, but only one of them can be registered.  Results recorded for
   that number go to the registered entry.
3. Enter a **Pre-Series Handicap** and a **Pre-Series Handicap Confidence**.  If
   you don't know the boat, set the confidence to `Zero`.
4. Use the **Comment** column to remind yourself of any tricky choices you made.
5. Enter `Yes` in the **Registered** column if the boat is competing in this
   event.  The number of registered competitors usually determines the points
   for codes such as DNC and DSQ.  Results of boats that aren't registered don't
   affect anyone's handicap.

### Try Changes Safely

To try some changes without losing your work, duplicate the sheet and put a `#`
in front of the old sheet's name, e.g. `# Competitors-Old`.  Sheets with names
that begin with `#` are ignored.

### Choosing Pre-Series Handicaps and Their Confidence

Fair Sail Racing adds a simple measure of **Pre-Series Handicap Confidence** to the
*Competitors* sheet.  A **Pre-Series Handicap** with a strong pedigree warrants a
`High` level of confidence in its accuracy, while a rough guesstimate deserves a
`Low` confidence.  Each level of confidence is treated slightly differently, to
arrive at a valid handicap as quickly as possible.

The confidence level determines when the program switches from averaging to an
*Exponential Moving Average* (EMA).  See [How Confidence
Builds](#3-how-confidence-builds).

The confidence levels mean:

* `High`: the **Pre-Series Handicap** is considered trustworthy and properly
  scaled.  It is used as if the new event were a continuation of an old one.  EMA
  is used for every race.
* `Medium`: the **Pre-Series Handicap** is considered good, but the quality of its
  source or its scaling doesn't warrant `High`.  It is averaged with the result of
  the first valid race, then EMA is used.
* `Low`: the **Pre-Series Handicap** is considered a guesstimate, perhaps based on
  comparing finish placings at a major event with known competitors who have a
  higher confidence.  Its scaling may also be suspect.  It is averaged with the
  results of the first two valid races, then EMA is used.
* `Zero`: the correct **Pre-Series Handicap** is unknown.  The value you enter is
  ignored.  The handicap is based on the average of the first three valid races,
  then EMA is used.

*Retrospective handicapping* (or back handicapping) means taking a
handicap from later in a series and using it to score earlier races in
the same series.  It isn't the same as carrying a handicap forward to
your next series.

Retrospective handicapping is strongly discouraged because it creates random
results and punishes the boats you want to reward (see [Classic
Traps](#classic-traps)).  If you feel that it is unavoidable, *always* set the
confidence to `Low`.  This will mitigate some of the bad effects.

## 2. Entering Results

Enter each race in its own sheet: *Race 1*, *Race 2* and so on.  Each column
heading has help text and the template has examples.

You can ignore a race sheet by putting a `#` in front of its name,
e.g. `# Race 1`.

### Times

* Enter the **Start Date** and **Start Time** once, in the first row below the
  headings.
* For each boat enter a **Finish Time** or an **Elapsed Time**, but not both.
* Use an Excel time format, e.g. `13:45:10`.
* Boats can be in any order.

The program warns you about incomplete results.  Until you complete them, they score
the same points as a DNC.

### Correcting Mistakes

Raw race data is often messy, even with dedicated finish recorders.  Mistakes
are inevitable: a sail number may be wrong or entered twice, or a time may be
obviously wrong.

We recommend that you keep a record of what was written down:

1. Enter every result exactly as it was recorded.
2. To correct a result, copy its row and make the correction in the copy.
3. Enter `Yes` in the **Ignore** column of the original row.
4. Give the reason in the **Comment** column.
5. Run the program again.

### Special Cases

* **Ignore**: enter `Yes` to ignore a suspect result, as if it weren't there.
* **Handicap Exclude**: enter `Yes` when a result is clearly not typical of the
  boat, e.g. because of gear failure, running aground or a capsize.  The result
  then has no effect on handicaps.  See [Checking an Unusual
  Result](#checking-an-unusual-result).
* **Scoring Code**: enter one of the usual codes from the Racing Rules of Sailing
  (RRS), e.g. `DNF`.
* **Scoring Adjustment**: some scoring codes need a number in this column:

  | Scoring Code        | Scoring Adjustment                                    |
  |---------------------|-------------------------------------------------------|
  | `RDG` (redress)     | Negative: points taken off the score, e.g. `-1.5`     |
  | `DPI`, `SCP`, `ZFP` | Positive: penalty points added to the score, e.g. `2` |
  | `PTS`               | The boat's score for the race, e.g. `5.2`             |

  `PTS` isn't an RRS code.  Use it to set a boat's points yourself, e.g. average
  points for a crew on rescue boat duty.

You can add as many columns of your own as you want.  It helps to begin the heading
with a `#`, e.g. `# Extra Comment`, so that the program ignores the column without
a warning.

## 3. How Confidence Builds

A boat starts the series with `Zero`, `Low`, `Medium` or `High`
confidence in its **Pre-Series Handicap**.  During the early races in
a series, each usable finishing result raises confidence by one level.

While confidence is building, results are averaged so the handicap settles
fairly and quickly.  At `High` confidence the program switches to an
*Exponential Moving Average* (EMA).  This follows gradual changes in performance
without overreacting to a single race.

The *blend factor* is how much of the new result goes into the handicap:

| Starting confidence | 1st result | 2nd result | 3rd result | 4th result onwards |
|---------------------|------------|------------|------------|--------------------|
| Zero                | 1.0        | 0.5        | 0.33       | 0.3 (EMA)          |
| Low                 | 0.5        | 0.33       | 0.3 (EMA)  | 0.3                |
| Medium              | 0.33       | 0.3 (EMA)  | 0.3        | 0.3                |
| High                | 0.3 (EMA)  | 0.3        | 0.3        | 0.3                |

Each row is the row above moved along by one result.  For example, a `Zero`
confidence boat with one usable result is treated like a `Low` confidence boat.

* With `Zero` confidence the **Pre-Series Handicap** value has no influence once
  there is a usable result.
* When **Handicap Blending Balance** is `Recommended`, the EMA blend factor is
  halved for a performance below the boat's handicap.  Once a boat has a valid
  handicap, this makes the program reluctant to award a more generous one.
* Only usable results build confidence.  A race without a valid time,
  e.g. `DSQ`, or a result with `Yes` in the **Handicap Exclude**
  column, leaves both the handicap and the confidence unchanged going
  into the next race.

Confidence building is separate from the *Handicap Establishment Races* (HERs).
Confidence decides how a handicap is calculated.  HERs decide when a boat starts
to be scored on its handicap placings.

## 4. Handicap Establishment Races and Discards

*Fair handicapping never counts a race for a boat while its handicap
is invalid!*  So unless every boat has `High` confidence in its
**Pre-Series Handicap**, the first few races must be *Handicap
Establishment Races* (HERs).  These early races are used to estimate a
valid handicap for each boat before handicap scoring begins.

Each boat's HERs are its first few races with a valid finishing time.
Every boat has the same number of HERs, whatever its confidence.

Discarding the races used to establish handicaps is not a new idea, but
handicapping software typically ignores this process!

HERs score maximum points, which are then disregarded by the use of discards.

The *Handicap Settings* sheet in the template shows a useful pattern of
**Handicap Establishment Races** (HER discards) and **Additional Discards**
(regular discards) for series of various lengths.  The total discards are
**Handicap Establishment Races** plus **Additional Discards**.

For example, in a series of 8 races you might want 4 discards in
total: 3 for the HERs and 1 regular "additional" discard.  In this
case only 4 races are scored.

### Gamesmanship

Some boats may try to game the system by deliberately sailing slowly
during the HERs.  To make this harder, you may wish to wait until
halfway through the series before you announce the exact number of
HERs.

### Classic Traps

Fair Sail Racing was designed to avoid these common traps, some of which are
embedded in sailing software.  They lead to unfair results:

* Scoring early races that should be disregarded.  For example, giving every
  boat the same starting handicap causes a *fast boat bias* in early races, where
  the fastest boats on scratch also win on handicap.
* Over-correcting.  Using aggressive correction factors to get from an invalid
  handicap to a valid one quickly adds variation.  The constant over-correction
  causes *random results*, where handicaps bounce between values that are too high
  and too low.
* Retrospective handicapping.  This means applying mid-series or end-of-series
  handicaps to earlier races in the same series.  Each boat's early races are then
  scored using a handicap that already includes those results.  This evens out real
  differences in performance, so luck decides more of the places and the results
  become more random.  It also penalises the improving boats you want to reward,
  and rewards boats whose performance declined during the series!
* Re-scaling or normalising handicaps between races.  This creates a *fast boat
  bias* after races where the fleet mix is unbalanced, e.g. if slower boats retire
  or are DNC in strong winds.  Fair Sail Racing never does this.
* Using an unstable reference.  Fair handicap results and accurate performance
  analytics rely on a stable reference from race to race, because all handicaps
  are calculated relative to it.

Fair Sail Racing uses the most stable reference available: the *Harmonic Mean of
the Corrected Elapsed Times*.  This is the fleet's collective estimate of the
elapsed time of the *fleet average boat*.  A *harmonic mean* converts elapsed
times to speeds, averages them and converts the result back to a time.  This
means our performance handicaps are actually speeds (not times) relative to the
*fleet average boat*.

* Common alternatives to the mean, such as the *median*, vary more
  because even a large fleet is too small to keep the variation down.
* The mean is affected by boats with outlier performances.  You can check a
  suspect result and exclude it, so that it doesn't alter handicaps.  See
  [Checking an Unusual Result](#checking-an-unusual-result).

## 5. When Something Goes Wrong

### Too Many Errors

If a sheet is so messed up that it generates lots of errors or warnings, try these
steps:

1. Save a backup copy of the workbook, e.g. `My_Series-backup.xlsx`.
2. Duplicate the problem sheet: right-click on the sheet name.
3. Put a `#` in front of the duplicate sheet's name so that it is ignored.
4. Make a new template and compare your sheet with the one in the template:

   ```
   fair-sail-racing make-template --output New_Template.xlsx
   ```

5. Edit and simplify the troublesome sheet.  Delete lines you don't need or use
   **Ignore** to ignore suspect lines.  Consider copying a sheet across from the
   template and starting again.
6. Carefully read the help in each heading and check the worked example in the
   template.

### Checking an Unusual Result

If a result looks wrong, enter `Check` in the **Handicap Exclude**
column and run the program.  A table lists each result you marked with
its sheet and row.  It tells you whether the result is unusual for
that boat and how much it changes the boat's handicap.  It only
advises: the result counts as normal until you replace `Check` with
`Yes`.

First check that the time is recorded correctly.

An unusual result isn't a reason to exclude it.  Sometimes a boat just
sails badly, or well.  Enter `Yes` only if there was a cause, such as
gear failure or capsize, and give the reason in the **Comment**
column.  Otherwise enter `No`.

How it decides:

* A boat that sails exactly to its handicap has a *handicap corrected performance*
  of 1.0.  The further from 1.0, the more unusual the result.
* Even when nothing goes wrong this varies from race to race.  The typical
  standard deviation is 0.035 (3.5%), or about 2 minutes in an hour's race.  This
  was measured for Tasars, so it is only a guide for other classes.
* A result more than 2 standard deviations from 1.0 is called unusual.  By chance
  alone that happens to about 1 normal result in 20.
* The advice is less certain before a boat's handicap is established.  The first
  result of a `Zero` confidence boat can't be checked because nothing is known
  about the boat yet.

### Handicap Exclude Early in a Series

A result with `Yes` in the **Handicap Exclude** column during a boat's Handicap
Establishment Races is shown as code `HCX` in printouts.  It:

* scores maximum points, like any other HER,
* still counts as one of the boat's HERs, so there is no extra penalty,
* doesn't build confidence in the boat's handicap.

So the boat may start being scored on its placings with less confidence in its
handicap.  For example, after three HERs:

| Starting confidence | No HCX | 1 HCX  | 2 HCX  | 3 HCX  |
|---------------------|--------|--------|--------|--------|
| Zero                | High   | Medium | Low    | Zero   |
| Low                 | High   | High   | Medium | Low    |
| Medium              | High   | High   | High   | Medium |
| High                | High   | High   | High   | High   |

The program warns you if a boat is left with `Low` or `Zero` confidence.  Usually
nothing needs to be done: confidence keeps building with each usable result.

### Redress (RDG)

Redress, where **Scoring Code** is `RDG`, applies to a boat that was
disadvantaged through no fault of its own, e.g. if a rescue boat accidentally
interfered.  A points correction is applied to restore its scratch placing.  The
correction is always negative, because redress improves the boat's position.
Enter it in the **Scoring Adjustment** column, e.g. `-1.5`.  The boat also needs
a finishing time.

The finish time of a boat with redress is invalid, so it can't be used to calculate
performance or handicap data.  Instead, the revised scratch placing is converted
to a revised elapsed time.  This is then used to estimate the boat's performance
and calculate its revised handicap placing.

## 6. Between Series

### Transferring Performance Handicaps

The program can add each boat's Post-Series Handicap to your *Competitors*
sheet.  Close the workbook, then run:

```
fair-sail-racing calc-series My_Series.xlsx --write-back
```

This changes the workbook itself, so keep a backup.  It adds columns to the right
of the sheet, each with the date of the last race in its heading.  They include:

* **# Post-Series Handicap**: use it as the **Pre-Series Handicap** for your next
  event.  Every boat has a value, so you can copy the whole column.  Boats that
  aren't registered keep the handicap they started with.
* **# Valid Race Count**: the number of races used to calculate the handicap.
  This is indicative of the quality of the handicap.  The higher it is, the
  higher the **Pre-Series Handicap Confidence** you can choose.

The headings begin with a `#`, so the program ignores these columns until you copy
the values across.

To begin a new series, either copy your *Competitors* sheet to a new template
workbook, or copy the whole workbook and edit all the sheets.

### Scaling Performance Handicaps

Fair Sail Racing uses the most stable reference available and lets you exclude
outliers that would adversely affect it.  Nevertheless, within a given fleet the
reference can wander slowly over time, and the fleet's performance handicaps can
become unrealistic.  This drift has no adverse effect on handicap series results,
but it matters for:

* Estimating an accurate *Universal Sailor Rating* for each boat.  To be accurate,
  performance handicaps must be traceable to international performances for your
  class.  That is, if we scale handicaps correctly, your humble club handicap
  becomes an international *Universal Sailor Rating*!
* Combining handicaps from different fleets, e.g. from several clubs for a
  national title.

The rules for scaling are:

* Scale handicaps between series, not during a series.  For a club, the end of the
  season is a good time.
* Scale *all* boats in the fleet equally, by multiplying their performance
  handicaps by the same scaling factor.

For example, in the one-design Tasar class the top international sailors have a
performance handicap of about 1.100 to 1.120.  Suppose your top sailor should be
about 1.100 but has a handicap of 1.200 at the end of a series.  You can safely
scale the fleet to more realistic values by multiplying them all by 1.100/1.200.

To do this in Excel:

1. Sort the *Competitors* sheet, e.g. by **Club**, so that the boats to be scaled
   are in consecutive rows.
2. Copy the **Pre-Series Handicap** column to a new column named
   **# Old Handicap \<date\>**.
3. Add a new column named **# Scaled Handicap**.  Enter a formula that multiplies
   the old handicap by the scaling factor, and drag it down the relevant rows only.
4. Copy the cells with the new scaled values.  To paste the values and not the
   formulas, right-click on the first of the matching cells in the **Pre-Series
   Handicap** column and choose *Paste Special*, then *Values*.
