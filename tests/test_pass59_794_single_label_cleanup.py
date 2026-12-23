"""PASS-59-794 - the label clean-up screen agrees with a scrape for single words."""

import pytest

from services import normalization
from tests._util import read_source
from tests._versions_util import vdb  # noqa: F401  (fixture)


@pytest.mark.parametrize('word', ['Zzzunknown794', 'Vertical', 'Vertical / Zzzunknown794'])
def test_a_word_a_scrape_would_not_keep_is_flagged(vdb, word):
    vdb.game('Dropped794', genre=word)
    normalization.invalidate_normalization_cache()
    assert normalization.split_labels('genre', word)[0] == ''
    row, = [r for r in normalization.get_unique_values('genre') if r['value'] == word]
    assert row['needs_change'] is True
    assert row['suggested'] == ''


def test_a_word_a_scrape_keeps_is_left_alone(vdb):
    vdb.game('Kept794', genre='Action')
    normalization.invalidate_normalization_cache()
    row, = [r for r in normalization.get_unique_values('genre') if r['value'] == 'Action']
    assert row['needs_change'] is False and row['suggested'] == 'Action'


def test_the_screen_says_why_a_flagged_word_has_no_suggestion():
    assert "t('A scrape would not keep this')" in read_source('static/js/settings-page.js')
