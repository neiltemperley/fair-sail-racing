"""The discard pattern in the template must agree with its own comments."""
import re

from fair_sail_racing.adapters.excel.specs.handicap_settings import \
    HANDICAP_SETTINGS
from fair_sail_racing.schema import Col


def test_discards_match_comments():
    columns = HANDICAP_SETTINGS.columns
    rows = zip(columns[Col.UP_TO_INCLUDING_RACE].examples,
               columns[Col.HANDICAP_ESTABLISHMENT_RACES].examples,
               columns[Col.ADDITIONAL_DISCARDS].examples,
               columns[Col.COMMENT_DISCARDS].examples)
    n_checked = 0
    for n_races, n_hers, n_additional, comment in rows:
        match = re.search(r"(\d+) of (\d+) races scored", comment)
        if not match:
            continue
        n_scored, n_races_comment = map(int, match.groups())
        assert n_races_comment == n_races
        assert n_races - n_hers - n_additional == n_scored, comment
        n_checked += 1
    assert n_checked == 11
