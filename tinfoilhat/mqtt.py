"""Just enough MQTT 3.1.1 to talk to the floor washer (as a broker) and to Home Assistant's broker (as a client).

Only QoS 0 is sent; QoS 1 and 2 from the floor washer are acknowledged.
"""
from __future__ import annotations

from dataclasses import dataclass

CONNECT, CONNACK, PUBLISH, PUBACK, PUBREC, PUBREL, PUBCOMP = 1, 2, 3, 4, 5, 6, 7
SUBSCRIBE, SUBACK, PINGREQ, PINGRESP, DISCONNECT = 8, 9, 12, 13, 14

PINGREQ_PACKET = b'\xc0\x00'
PINGRESP_PACKET = b'\xd0\x00'
CONNACK_ACCEPTED = b'\x20\x02\x00\x00'


@dataclass
class Packet:
    type: int
    flags: int
    body: bytes


def encode_length(n: int) -> bytes:
    out = bytearray()
    while True:
        digit, n = n % 128, n // 128
        out.append(digit | (128 if n else 0))
        if not n:
            return bytes(out)


def decode_length(buf: bytes, i: int) -> tuple[int | None, int]:
    """Remaining length starting at buf[i]: (value, index after it), or (None, i) if incomplete."""
    multiplier, value = 1, 0
    while True:
        if i >= len(buf):
            return None, i
        digit = buf[i]
        i += 1
        value += (digit & 127) * multiplier
        if not digit & 128:
            return value, i
        multiplier *= 128


def string(s: str) -> bytes:
    b = s.encode()
    return len(b).to_bytes(2, 'big') + b


def read_string(body: bytes, i: int) -> tuple[str, int]:
    n = int.from_bytes(body[i:i + 2], 'big')
    return body[i + 2:i + 2 + n].decode('utf-8', 'replace'), i + 2 + n


def split_packets(buf: bytes) -> tuple[list[Packet], bytes]:
    """Complete packets at the start of buf, and what is left over."""
    packets = []
    while len(buf) >= 2:
        n, i = decode_length(buf, 1)
        if n is None or len(buf) < i + n:
            break
        packets.append(Packet(buf[0] >> 4, buf[0] & 15, bytes(buf[i:i + n])))
        buf = buf[i + n:]
    return packets, buf


def publish(topic: str, payload: str | bytes, retain: bool = False) -> bytes:
    data = payload.encode() if isinstance(payload, str) else payload
    body = string(topic) + data
    return bytes([0x31 if retain else 0x30]) + encode_length(len(body)) + body


def parse_publish(p: Packet) -> tuple[str, int, bytes | None, bytes]:
    """(topic, qos, packet id or None, payload)."""
    topic, i = read_string(p.body, 0)
    qos = (p.flags >> 1) & 3
    pid = None
    if qos:
        pid, i = p.body[i:i + 2], i + 2
    return topic, qos, pid, p.body[i:]


def puback(qos: int, pid: bytes) -> bytes:
    return (b'\x40\x02' if qos == 1 else b'\x50\x02') + pid


def pubcomp(body: bytes) -> bytes:
    return b'\x70\x02' + body[0:2]


def parse_connect(p: Packet) -> tuple[str, int]:
    """(client id, keepalive). Username and password are deliberately not read."""
    _, i = read_string(p.body, 0)          # protocol name
    keepalive = int.from_bytes(p.body[i + 2:i + 4], 'big')
    client_id, _ = read_string(p.body, i + 4)
    return client_id, keepalive


def parse_subscribe(p: Packet) -> tuple[bytes, list[tuple[str, int]]]:
    pid, i, topics = p.body[0:2], 2, []
    while i < len(p.body):
        topic, i = read_string(p.body, i)
        topics.append((topic, p.body[i]))
        i += 1
    return pid, topics


def suback(pid: bytes, qos_list: list[int]) -> bytes:
    granted = bytes(min(q, 1) for q in qos_list)
    return bytes([0x90]) + encode_length(2 + len(granted)) + pid + granted


def connect(client_id: str, username: str = '', password: str = '', will_topic: str = '',
            will_payload: str = '', keepalive: int = 60) -> bytes:
    flags = 0x02                                    # clean session
    payload = string(client_id)
    if will_topic:
        flags |= 0x04 | 0x20                        # will, retained
        payload += string(will_topic) + string(will_payload)
    if username:
        flags |= 0x80
        payload += string(username)
        if password:
            flags |= 0x40
            payload += string(password)
    variable = string('MQTT') + bytes([4, flags]) + keepalive.to_bytes(2, 'big')
    return bytes([0x10]) + encode_length(len(variable) + len(payload)) + variable + payload


def subscribe(pid: int, topic: str) -> bytes:
    body = pid.to_bytes(2, 'big') + string(topic) + b'\x00'
    return bytes([0x82]) + encode_length(len(body)) + body
