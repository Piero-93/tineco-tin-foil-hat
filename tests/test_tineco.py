import json

import pytest

from tinfoilhat import tineco
from tests import samples


def loaded(*messages):
    s = tineco.State()
    for topic, payload in messages:
        s.handle(topic, payload)
    return s


def test_device_id_from_client_id():
    assert tineco.device_id(samples.CLIENT_ID) == samples.DID


def test_request_topic_shape():
    parts = tineco.request_topic('gci', samples.DID).split('/')
    assert parts[:3] == ['iot', 'p2p', 'gci'] and '/'.join(parts[3:6]) == tineco.SENDER
    assert '/'.join(parts[6:9]) == samples.DID and parts[9] == 'q' and parts[-1] == 'j'


def test_docked_and_fully_charged():
    s = loaded(samples.CFT_DOCKED)
    ha = s.for_home_assistant()
    assert ha['status'] == 'Docked' and ha['battery'] == 100 and ha['charging'] is False
    assert ha['mode'] == 'Auto' and ha['cleaning_method'] == 'Solution' and ha['voice_volume'] == 'Low'
    assert ha['dirty_water_full'] is False and ha['self_clean_progress'] == 0


def test_only_changes_count():
    s = tineco.State()
    assert s.handle(*samples.CFT_DOCKED) is True
    assert s.handle(*samples.CFT_DOCKED) is False


def test_requests_are_not_state():
    topic = 'iot/p2p/gci/tinfoil/ecosys/1234/' + samples.DID + '/q/abcd/j'
    assert tineco.State().handle(topic, '{"wm": 3}') is False


def test_alerts_and_self_cleaning():
    topic, payload = samples.CFT_DOCKED
    data = json.loads(payload) | {'wm': 8, 'selfclean_progress': 40, 'selfclean_process': 7, 'e2': 256 | 64, 'bp': 80}
    ha = loaded((topic, json.dumps(data))).for_home_assistant()
    assert ha['status'] == 'Self-cleaning' and ha['self_clean_progress'] == 40 and ha['self_clean_phase'] == 7
    assert ha['dirty_water_full'] and ha['clean_water_low'] and ha['charging'] and ha['battery'] == 80


def test_mute():
    topic, payload = samples.CFT_DOCKED
    assert loaded((topic, json.dumps(json.loads(payload) | {'msr': 1}))).settings()['voice_volume'] == 'Mute'


def test_saved_modes():
    st = loaded(samples.QUERYMODE_REPLY).settings()
    assert (st['max_power'], st['suction_power'], st['custom_power'], st['custom_water']) == \
        ('150 W', '150 W', '90 W', 'Rinse')


def test_battery_while_cleaning():
    topic, payload = samples.CFT_DOCKED
    s = loaded((topic, payload.replace('"bp":240', '"bp":93').replace('"wm":2', '"wm":3')))
    assert s.battery == 93 and s.for_home_assistant()['charging'] is False


def test_telemetry_is_not_state():
    s = loaded(samples.CFT_DOCKED)
    assert s.handle(*samples.UPLOAD_BATTERY) is False and s.battery == 100


def test_unknown_messages_are_ignored():
    s = tineco.State()
    assert s.handle(*samples.SELFCLEAN_REMIND) is False
    assert s.handle('iot/atr/cft/x/j', 'not json') is False
    assert s.for_home_assistant()['status'] == 'Unknown'


@pytest.mark.parametrize('setting, option, expected', [
    ('voice_volume', 'Mute', [('cfp', '{"ms":1}')]),
    ('voice_volume', 'High', [('cfp', '{"vl":3,"ms":0}')]),
    ('cleaning_method', 'Clean water', [('cfp', '{"cleanway":0}')]),
    ('max_power', '120 W', [('UpdateMode', '{"md":3,"vm":1}'), ('QueryMode', '{}')]),
    ('suction_power', '90 W', [('UpdateMode', '{"md":4,"vm":0}'), ('QueryMode', '{}')]),
])
def test_commands(setting, option, expected):
    assert tineco.State().commands_for(setting, option) == expected


def test_custom_mode_is_sent_whole():
    s = loaded(samples.QUERYMODE_REPLY)
    assert s.commands_for('custom_water', 'Spray')[0] == ('UpdateMode', '{"md":6,"vm":0,"wm":0}')
    assert s.commands_for('custom_power', '150 W')[0] == ('UpdateMode', '{"md":6,"vm":2,"wm":3}')


def test_custom_mode_created_if_missing():
    assert tineco.State().commands_for('custom_power', '120 W')[0] == ('UpdateMode', '{"md":6,"vm":1,"wm":3}')


def test_unknown_option_is_refused():
    with pytest.raises(ValueError):
        tineco.State().commands_for('voice_volume', 'Loud')
