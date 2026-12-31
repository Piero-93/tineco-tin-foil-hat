"""Proxy mode: everything goes to the (fake) real cloud and back, and is still understood here."""
import asyncio
import json

from tinfoilhat import mqtt, proxy
from tinfoilhat.cloud import Cloud
from tinfoilhat.config import Config
from tinfoilhat.history import History
from tests import samples
from tests.test_cloud import FakeHA


def test_config_proxy_is_off_by_default():
    assert not Config.from_env({}).proxy and Config.from_env({}).capture_file is None
    cfg = Config.from_env({'TFH_PROXY': 'true', 'TFH_PROXY_CAPTURE': '1', 'TFH_DATA_DIR': '/x'})
    assert cfg.proxy and str(cfg.capture_file) == '/x/proxy.jsonl'


def test_raw_gives_the_packet_back_unchanged():
    for data in (mqtt.publish('a/b', 'x' * 300), mqtt.subscribe(7, 'iot/#'), mqtt.PINGRESP_PACKET):
        (p,), _ = mqtt.split_packets(data)
        assert proxy.raw(p) == data


def test_capture_has_no_credentials_and_no_tokens(tmp_path):
    cap = proxy.Capture(tmp_path / 'proxy.jsonl')
    pk = lambda raw: mqtt.split_packets(raw)[0][0]
    cap.packet('device->cloud', 'h', pk(mqtt.connect(samples.CLIENT_ID, 'user', 'SECRET-PASSWORD')))
    cap.packet('cloud->device', 'h', pk(mqtt.publish('iot/p2p/IDToken/x/j', '{"token":"SECRET-TOKEN"}')))
    cap.packet('device->cloud', 'h', pk(mqtt.publish(*samples.CFT_DOCKED)))
    text = (tmp_path / 'proxy.jsonl').read_text()
    lines = [json.loads(x) for x in text.splitlines()]
    assert 'SECRET' not in text and '"wm":2' in lines[2]['payload'] and lines[0]['client'] == samples.CLIENT_ID
    assert oct((tmp_path / 'proxy.jsonl').stat().st_mode & 0o777) == '0o600'
    assert len(text.splitlines()) == 3


def test_capture_is_off_without_a_file():
    proxy.Capture(None).write(x=1)


def test_capture_rotates(tmp_path):
    cap = proxy.Capture(tmp_path / 'p.jsonl', max_bytes=50)
    for n in range(5):
        cap.write(n=n, filler='x' * 40)
    assert (tmp_path / 'p.jsonl.1').exists()


def test_device_to_cloud_and_back(tmp_path):
    """The floor washer's bytes reach the cloud untouched, the cloud's reach the floor washer, the state is read
    on the way and a command from Home Assistant is written between whole packets."""
    async def run():
        cfg = Config(data_dir=tmp_path, proxy=True, proxy_capture=True)
        c = Cloud(cfg)
        c.history = History(None)
        c.ha = FakeHA()
        cloud_got = bytearray()
        cloud_said = mqtt.publish('iot/p2p/SetTime/x/j', '{"ts":1}')

        async def fake_cloud(reader, writer):
            cloud_got.extend(await reader.read(65536))
            writer.write(cloud_said[:5])            # a packet in two pieces: it must reach the device whole
            await writer.drain()
            await asyncio.sleep(0.05)
            writer.write(cloud_said[5:])
            await writer.drain()
            await asyncio.sleep(0.3)
            writer.close()
        cloud_server = await asyncio.start_server(fake_cloud, '127.0.0.1', 0)
        port = cloud_server.sockets[0].getsockname()[1]

        async def connect_upstream(host, _port):
            assert host == proxy.DEFAULT_HOSTS[8883]
            return await asyncio.open_connection('127.0.0.1', port)
        c.connect_upstream = connect_upstream

        device_server = await asyncio.start_server(c.device_session, '127.0.0.1', 0)
        reader, writer = await asyncio.open_connection('127.0.0.1', device_server.sockets[0].getsockname()[1])
        sent = mqtt.connect(samples.CLIENT_ID, 'u', 'p', keepalive=120) + mqtt.publish(*samples.CFT_DOCKED)
        writer.write(sent)
        await writer.drain()
        await asyncio.sleep(0.2)
        # we are not answering: no CONNACK from here, the cloud does it
        assert c.devices and c.state.fields and c.ha.connected[0] is True
        c.setting_from_ha('voice_volume', 'Low')
        received = b''
        while True:
            data = await asyncio.wait_for(reader.read(65536), 2)
            if not data:
                break
            received += data
        packets, rest = mqtt.split_packets(received)
        topics = [mqtt.parse_publish(p)[0] for p in packets]
        assert rest == b'' and cloud_said in received and any('cfp' in t for t in topics)
        assert bytes(cloud_got) == sent and mqtt.CONNACK_ACCEPTED not in received
        lines = [json.loads(x) for x in (tmp_path / 'proxy.jsonl').read_text().splitlines()]
        assert {x['dir'] for x in lines} == {'device->cloud', 'cloud->device'}
        writer.close()
        device_server.close()
        cloud_server.close()
    asyncio.run(run())
