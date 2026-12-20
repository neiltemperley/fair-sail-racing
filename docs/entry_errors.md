# Race Entry Errors

Types of user race-entry errors the software detects, how likely each is, and how the software and user should respond.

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
