import json

import pytest

from tinfoilhat import tineco
from tinfoilhat.config import Config
from tinfoilhat.homeassistant import HomeAssistant, discovery
from tinfoilhat.i18n import LANGUAGES, Translator
from tests import samples


def test_english_is_unchanged():
    t = Translator('en')
    assert t.name('Status') == 'Status' and t.label('status', 'Docked') == 'Docked'
    assert t.back('voice_volume', 'Mute') == 'Mute'


def test_unknown_language():
    with pytest.raises(ValueError, match='available'):
        Translator('xx')


@pytest.mark.parametrize('language', sorted(LANGUAGES))
def test_every_option_translates_back(language):
    t = Translator(language)
    for setting, (_, options, _) in tineco.SETTINGS.items():
        local = t.labels_for(setting, options)
        assert len(set(local)) == len(local)
        assert [t.back(setting, o) for o in local] == options


def test_same_word_in_different_fields():
    t = Translator('it')
    assert t.label('voice_volume', 'Medium') == 'Medio' and t.label('custom_water', 'Medium') == 'Medio'
    assert t.back('voice_volume', 'Medio') == 'Medium' and t.back('custom_water', 'Medio') == 'Medium'


def test_italian_state():
    s = tineco.State()
    s.handle(*samples.CFT_DOCKED)
    s.handle(*samples.QUERYMODE_REPLY)
    st = Translator('it').state(s.for_home_assistant())
    assert (st['status'], st['mode'], st['voice_volume'], st['cleaning_method'], st['custom_water']) == \
        ('In base', 'Auto', 'Basso', 'Soluzione', 'Risciacquo')
    assert st['max_power'] == '150 W' and st['battery'] == 100 and st['wm'] == 2


def test_italian_discovery_keeps_entity_ids():
    en = {c['unique_id']: c for _, c in discovery(Config())}
    it = {c['unique_id']: c for _, c in discovery(Config(language='it'))}
    assert en.keys() == it.keys()
    assert [c['default_entity_id'] for c in en.values()] == [c['default_entity_id'] for c in it.values()]
    assert it['tineco_status']['name'] == 'Stato' and it['tineco_status']['device']['name'] == 'Lavapavimenti Tineco'
    assert 'In base' in it['tineco_status']['options'] and 'Sconosciuta' in it['tineco_mode']['options']
    assert it['tineco_voice_volume']['options'] == ['Muto', 'Basso', 'Medio', 'Alto']
    assert it['tineco_max_power']['options'] == ['90 W', '120 W', '150 W']
    json.dumps(list(it.values()), ensure_ascii=False)


def test_device_name_setting_wins():
    _, conf = discovery(Config(language='it', device_name='Mop'))[0]
    assert conf['device']['name'] == 'Mop'


def test_italian_command_reaches_the_floor_washer_in_english():
    got = []
    ha = HomeAssistant(Config(language='it'), on_command=lambda s, o: got.append((s, o)), on_connect=lambda: None)
    ha._command('tineco/command/voice_volume', 'Muto')
    ha._command('tineco/command/custom_water', 'Spruzzo')
    ha._command('tineco/command/voice_volume', 'Mute')        # English still accepted
    ha._command('tineco/command/voice_volume', 'Fortissimo')  # ignored
    assert got == [('voice_volume', 'Mute'), ('custom_water', 'Spray'), ('voice_volume', 'Mute')]
