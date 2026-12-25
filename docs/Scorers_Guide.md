# Scorer's Guide

How to run a series with Fair Sail Racing: what to do, and when.

* For features see the [README](../README.md).
* For the theory see Neil Temperley's handbook *"Sailing Performance and
  Handicapping"*.

## 1. Setting Up a Series

*To be written: registering competitors, choosing Pre-Series Handicaps and
their confidence.*

## 2. Entering Results

*To be written: when to use Ignore, Handicap Exclude or a scoring code.*

## 3. How Confidence Builds

A boat starts the series with Zero, Low, Medium or High confidence in its
*Pre-Series Handicap*.  **Each usable result raises confidence by one level.**

While confidence is building, results are averaged so the handicap settles
quickly.  At High confidence the program switches to an *Exponential Moving
Average* (EMA).  This follows gradual changes in performance without
overreacting to a single race.

The *blend factor* is how much of the new result goes into the handicap:

| Starting confidence | 1st result | 2nd result | 3rd result | 4th result onwards |
|---------------------|------------|------------|------------|--------------------|
| Zero                | 1.0        | 0.5        | 0.33       | 0.3 (EMA)          |
| Low                 | 0.5        | 0.33       | 0.3 (EMA)  | 0.3                |
| Medium              | 0.33       | 0.3 (EMA)  | 0.3        | 0.3                |
| High                | 0.3 (EMA)  | 0.3        | 0.3        | 0.3                |

Each row is the row above moved along by one result.  For example, a Zero
confidence boat with one usable result is treated like a Low confidence boat.

* With Zero confidence the Pre-Series Handicap has no influence once there is
  a usable result.
* With the *Recommended* Handicap Blending Balance, the EMA blend factor is
  halved when a performance is below the boat's handicap.
* Only usable results build confidence.  A race without a valid time, or a
  result marked *Handicap Exclude* (HCX), leaves both the handicap and the
  confidence unchanged.

Confidence is separate from the *Handicap Establishment Races* (HERs).
Confidence decides how a handicap is calculated.  HERs decide when a boat
starts to be scored on its handicap placings.

## 4. Handicap Establishment Races and Discards

*To be written.*

## 5. When Something Goes Wrong

*To be written: Handicap Exclude early in a series, redress, and why not to
back handicap.*

## 6. Between Series

*To be written: carrying handicaps forward.*
