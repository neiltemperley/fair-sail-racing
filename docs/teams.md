# Teams

Design notes on team scoring.

### Team Race Types
  * Team Totals = Race by Race team total scores with Team Level Discards.  Team Level discards treat each team like a boat.
	* Team placing by members' total score in a race (not times).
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
  * Note: A team can have fewer or more members than "Team Size".
	* Fewer: each missing member scores maximum points.
	* More: only the best "Team Size" scores count.  Race by Race scoring picks them for each race.  End-of-Series scoring picks them for the series.  Scores that don't count are shown in brackets.
	* More isn't recommended.  Extra boats can gang up on smaller teams, and they still affect the places of other boats.  The program gives a warning.

## Teams and Groups
NOTE: Each race should only feature members from the relevant teams, e.g. Red vs Blue.  Green team members should be marked DNC.
