import pytest

from tinfoilhat import mqtt


@pytest.mark.parametrize('n', [0, 1, 127, 128, 16383, 16384, 2097151, 2097152])
def test_length_round_trip(n):
    encoded = mqtt.encode_length(n)
    assert mqtt.decode_length(b'\x30' + encoded, 1) == (n, 1 + len(encoded))


def test_split_keeps_incomplete_packets():
    data = mqtt.publish('a/b', 'x' * 200) + mqtt.PINGREQ_PACKET
    packets, rest = mqtt.split_packets(data[:-1])
    assert [p.type for p in packets] == [mqtt.PUBLISH] and rest == b'\xc0'
    packets, rest = mqtt.split_packets(rest + data[-1:])
    assert [p.type for p in packets] == [mqtt.PINGREQ] and rest == b''


def test_publish_round_trip():
    (p,), _ = mqtt.split_packets(mqtt.publish('tineco/state', '{"a":1}', retain=True))
    assert p.flags & 1
    assert mqtt.parse_publish(p) == ('tineco/state', 0, None, b'{"a":1}')


def test_qos1_publish_is_acknowledged():
    body = mqtt.string('iot/atr/cft/x/j') + b'\x12\x34' + b'{}'
    p = mqtt.Packet(mqtt.PUBLISH, 0x02, body)
    topic, qos, pid, payload = mqtt.parse_publish(p)
    assert (topic, qos, pid, payload) == ('iot/atr/cft/x/j', 1, b'\x12\x34', b'{}')
    assert mqtt.puback(qos, pid) == b'\x40\x02\x12\x34'


def test_connect_round_trip_does_not_need_credentials():
    (p,), _ = mqtt.split_packets(mqtt.connect('dev@cls/res', 'user', 'secret', 'w/t', 'offline', keepalive=120))
    assert mqtt.parse_connect(p) == ('dev@cls/res', 120)
    assert p.body[7] == 0x80 | 0x40 | 0x20 | 0x04 | 0x02


def test_subscribe_and_suback():
    (p,), _ = mqtt.split_packets(mqtt.subscribe(7, 'iot/p2p/+'))
    pid, topics = mqtt.parse_subscribe(p)
    assert pid == b'\x00\x07' and topics == [('iot/p2p/+', 0)]
    assert mqtt.suback(pid, [2]) == b'\x90\x03\x00\x07\x01'
