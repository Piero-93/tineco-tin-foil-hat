import json

from tinfoilhat.config import Config
from tinfoilhat.homeassistant import discovery
from tinfoilhat.tineco import SETTINGS


def test_every_entity_has_a_unique_id_and_topic():
    entities = discovery(Config())
    ids = [conf['unique_id'] for _, conf in entities]
    assert len(ids) == len(set(ids)) == 16 + len(SETTINGS)
    for topic, conf in entities:
        component = topic.split('/')[1]
        assert topic == f'homeassistant/{component}/tineco/{conf["unique_id"][7:]}/config'
        assert conf['default_entity_id'] == f'{component}.{conf["unique_id"]}'
        json.dumps(conf)


def test_selects_send_to_the_command_topic():
    selects = {conf['unique_id']: conf for topic, conf in discovery(Config()) if '/select/' in topic}
    assert selects['tineco_voice_volume']['command_topic'] == 'tineco/command/voice_volume'
    assert selects['tineco_voice_volume']['options'] == ['Mute', 'Low', 'Medium', 'High']


def test_history_entities():
    entities = {conf['unique_id']: conf for _, conf in discovery(Config(language='it'))}
    last = entities['tineco_last_cleaning']
    assert last['state_topic'] == 'tineco/history' and last['name'] == 'Ultima pulizia'
    assert last['device_class'] == 'timestamp'
    event = entities['tineco_session']
    assert event['state_topic'] == 'tineco/session' and event['event_types'] == ['cleaning', 'self_clean']
    assert entities['tineco_cleaning_time']['state_class'] == 'total_increasing'


def test_prefixes_are_configurable():
    cfg = Config(discovery_prefix='ha', topic_prefix='mop')
    topic, conf = discovery(cfg)[0]
    assert topic == 'ha/sensor/mop/status/config' and conf['state_topic'] == 'mop/state'
    assert conf['availability_topic'] == 'mop/bridge' and conf['default_entity_id'] == 'sensor.mop_status'
