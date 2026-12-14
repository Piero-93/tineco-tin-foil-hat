"""The fake cloud with a fake floor washer connection and a fake Home Assistant."""
import asyncio
import json

from tinfoilhat import mqtt
from tinfoilhat.cloud import Cloud, Session, redact
from tinfoilhat.config import Config
from tinfoilhat.history import History
from tests import samples


class Writer:
    def __init__(self):
        self.data = b''

    def write(self, b):
        self.data += b

    def packets(self):
        packets, _ = mqtt.split_packets(self.data)
        self.data = b''
        return packets


class FakeHA:
    def __init__(self):
        self.states, self.connected, self.histories, self.sessions = [], [], [], []

    def publish_history(self, h):
        self.histories.append(h)

    def publish_session(self, s):
        self.sessions.append(s)

    def publish_state(self, s):
        self.states.append(s)

    def publish_connected(self, c):
        self.connected.append(c)


def cloud(data_dir=None):
    c = Cloud(Config(data_dir=data_dir or Config().data_dir))
    c.history = History(c.cfg.history_file if data_dir else None)      # no file unless the test gives a folder
    c.ha = FakeHA()
    return c


def packet(raw):
    (p,), _ = mqtt.split_packets(raw)
    return p


def test_connect_subscribe_and_state():
    c, w, session = cloud(), Writer(), Session()
    c._device_packet(packet(mqtt.connect(samples.CLIENT_ID, 'u', 'p', keepalive=120)), w, session)
    did = session.did
    assert did == samples.DID and session.keepalive == 120 and c.devices[did] is w and c.ha.connected == [True]
    assert w.data == mqtt.CONNACK_ACCEPTED
    w.data = b''
    c._device_packet(packet(mqtt.subscribe(1, 'iot/p2p/+/+/+/+/' + samples.DID + '/+/+/+')), w, session)
    sent = [mqtt.parse_publish(p)[0].split('/')[2] for p in w.packets() if p.type == mqtt.PUBLISH]
    assert sent == ['SetTime', 'gci', 'QueryMode']
    c._device_packet(packet(mqtt.publish(*samples.CFT_DOCKED)), w, session)
    assert c.ha.states[-1]['status'] == 'Docked'


def test_end_of_session_goes_to_history_and_event(tmp_path):
    c, w, session = cloud(tmp_path), Writer(), Session()
    c._device_packet(packet(mqtt.connect(samples.CLIENT_ID, 'u', 'p', keepalive=120)), w, session)
    c._device_packet(packet(mqtt.publish(*samples.DCS1_AFTER_CLEANING)), w, session)
    c._device_packet(packet(mqtt.publish(*samples.DCS2_CLEANING)), w, session)
    assert c.ha.histories[-1]['last_cleaning']['duration'] == 175
    assert c.ha.histories[-1]['totals']['cleanings'] == 242
    assert [s['type'] for s in c.ha.sessions] == ['cleaning'] and c.ha.states == []
    assert (tmp_path / 'history.json').exists()


def test_setting_from_home_assistant():
    async def run():
        c, w = cloud(), Writer()
        c.devices[samples.DID] = w
        c.setting_from_ha('max_power', '90 W')
        (p,) = w.packets()
        topic, _, _, payload = mqtt.parse_publish(p)
        assert topic.split('/')[2] == 'UpdateMode' and json.loads(payload) == {'md': 3, 'vm': 0}
        await asyncio.sleep(1.6)
        (p,) = w.packets()
        assert mqtt.parse_publish(p)[0].split('/')[2] == 'QueryMode'
    asyncio.run(run())


def test_setting_without_floor_washer_is_dropped():
    async def run():
        cloud().setting_from_ha('voice_volume', 'Low')
    asyncio.run(run())


class Peer(Writer):
    def get_extra_info(self, name):
        return ('192.0.2.10', 50000)

    async def drain(self):
        pass

    def close(self):
        self.closed = True


def test_silent_floor_washer_is_dropped():
    async def run():
        c, w = cloud(), Peer()
        reader = asyncio.StreamReader()
        reader.feed_data(mqtt.connect(samples.CLIENT_ID, keepalive=1))
        await asyncio.wait_for(c.device_session(reader, w), 3)   # no PINGREQ: gone after 1.5 s
        assert c.devices == {} and c.ha.connected == [True, False] and w.closed
    asyncio.run(run())


def test_https_log_line_has_no_secrets():
    line = ('GET /v1/private/CN/ZH_CN/0000000abcdefghij123/global_a/1.1.29/appStore/2/file/getWifiBin?authAppkey=k'
            '&authSign=s&authTimeZone=Asia/Shanghai&authTimespan=1&snCode=0000000abcdefghij123&wifiVersion=ESPC2 HTTP/1.1')
    clean = redact(line)
    assert 'abcdefghij' not in clean and 'authSign=…' in clean and 'getWifiBin' in clean and 'wifiVersion=ESPC2' in clean
