from datetime import datetime

from tinfoilhat.history import History
from tests import samples

NOW = datetime(2026, 12, 6, 8, 43, 7).timestamp()


def test_a_cleaning():
    h = History()
    changed, session = h.handle(*samples.DCS2_CLEANING, now=NOW)
    assert changed and session['type'] == 'cleaning'
    assert session['duration'] == 175 and session['battery_start'] == 100 and session['battery_end'] == 95
    assert session['modes'] == {'auto': 175, 'max': 0, 'suction': 0, 'custom': 0}
    assert session['end'].startswith('2026-12-06T08:43:07') and session['start'].startswith('2026-12-06T08:40:12')
    assert session['other']['lft'] == 178 and session['other']['wl0dx'] == 165
    assert h.data['last_cleaning'] == session and h.data['last_self_clean'] is None


def test_a_self_clean_clears_the_reminder():
    h = History()
    h.handle(*samples.SELFCLEAN_REMIND)
    assert h.data['self_clean_recommended'] is True
    changed, session = h.handle(*samples.DCS2_SELF_CLEAN, now=NOW)
    assert session['type'] == 'self_clean' and session['duration'] == 522
    assert h.data['last_self_clean'] == session and h.data['last_cleaning'] is None
    assert h.data['self_clean_recommended'] is False


def test_the_reminder_follows_the_floor_washer():
    h = History()
    assert h.handle(*samples.SELFCLEAN_REMIND) == (True, None)
    assert h.data['self_clean_recommended'] is True
    h.handle(*samples.SELFCLEAN_STARTED)
    assert h.data['self_clean_recommended'] is False


def test_totals():
    h = History()
    assert h.handle(*samples.DCS1_AFTER_SELF_CLEAN) == (True, None)
    t = h.data['totals']
    assert t['cleanings'] == 242 and t['self_cleans'] == 68
    assert t['self_clean_time'] == 0x9246 and t['cleaning_time'] == 0x16595 - 0x9246
    assert t['other'] == {'sdstx': 0x28C5, 'hdstx': 0x3A6}


def test_other_messages_are_ignored():
    h = History()
    assert h.handle(*samples.CFT_DOCKED) == (False, None)
    assert h.handle('iot/atr/dcs2/x/j', 'not json') == (False, None)
    assert h.handle('iot/atr/SelfcleanRemind/x/j', '{"sr":5}') == (False, None)
    assert h.handle('iot/atr/dcs1/x/j', '{"sctx":"44"}') == (False, None)
    assert h.handle('iot/atr/dcs2/x/j', '{"ssx":"0"}') == (False, None)


def test_saved_and_read_back(tmp_path):
    path = tmp_path / 'history.json'
    h = History(path)
    h.handle(*samples.DCS2_CLEANING, now=NOW)
    h.handle(*samples.DCS1_AFTER_CLEANING)
    again = History(path)
    assert again.data == h.data and again.data['totals']['cleanings'] == 242


def test_a_broken_file_starts_empty(tmp_path):
    path = tmp_path / 'history.json'
    path.write_text('{broken')
    assert History(path).data['last_cleaning'] is None
