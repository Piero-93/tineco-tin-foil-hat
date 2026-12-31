"""Proxy mode: the floor washer talks to the real cloud through Tin-foil Hat.

Off by default. Everything is passed on unchanged in both directions, while Tin-foil Hat keeps reading what the
floor washer says (state, history, Home Assistant) and can still send it commands. It is meant for comparing with
the real cloud, so that is what it can write down: with TFH_PROXY_CAPTURE every message goes to `proxy.jsonl` in
the data directory, with the cloud's tokens and signatures removed.
"""
from __future__ import annotations

import asyncio
import json
import logging
import ssl
import time
from pathlib import Path

from . import mqtt

log = logging.getLogger('tinfoilhat.proxy')

# What the floor washer asks for when it does not say (no SNI)
DEFAULT_HOSTS = {8883: 'jmq2-ngiot-eu.dc.robotww.ecouser.net', 443: 'qas-gl-de-api.tineco.com'}
# Topics whose payload is a credential
SECRET_TOPICS = ('/IDToken/',)
HTTPS_LIMIT = 4000          # bytes of an HTTPS exchange written to the capture


def upstream_context() -> ssl.SSLContext:
    """The cloud uses a private certificate authority that nobody has installed, and the floor washer does not check
    it either: no verification, as the machine itself does."""
    ctx = ssl.create_default_context()
    ctx.check_hostname = False
    ctx.verify_mode = ssl.CERT_NONE
    return ctx


async def open_upstream(host: str, port: int) -> tuple[asyncio.StreamReader, asyncio.StreamWriter]:
    return await asyncio.open_connection(host, port, ssl=upstream_context(), server_hostname=host)


def raw(p: mqtt.Packet) -> bytes:
    """The packet exactly as it came: so that it can be passed on whole."""
    return bytes([p.type << 4 | p.flags]) + mqtt.encode_length(len(p.body)) + p.body


class Capture:
    """One JSON line per message, in a file only the owner can read; when it is full the old one is kept as `.1`."""

    def __init__(self, path: Path | None, max_bytes: int = 20 * 1024 * 1024):
        self.path = path
        self.max_bytes = max_bytes

    def write(self, **fields) -> None:
        if self.path is None:
            return
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            if self.path.exists() and self.path.stat().st_size > self.max_bytes:
                self.path.replace(self.path.with_name(self.path.name + '.1'))
            line = json.dumps({'t': time.strftime('%Y-%m-%d %H:%M:%S', time.gmtime()), **fields},
                              ensure_ascii=False)
            fd = self.path.open('a', encoding='utf-8')
            self.path.chmod(0o600)
            with fd:
                fd.write(line + '\n')
        except OSError as e:
            log.warning('Capture not written: %s', e)

    def packet(self, direction: str, host: str, p: mqtt.Packet) -> None:
        """What a packet says, in a line. The user name and password of the CONNECT are never read."""
        if p.type == mqtt.PUBLISH:
            topic, _, _, data = mqtt.parse_publish(p)
            try:
                payload = data.decode()
            except UnicodeDecodeError:
                payload = 'hex:' + data.hex()
            if any(s in topic for s in SECRET_TOPICS):
                payload = '…'
            self.write(dir=direction, host=host, mqtt='PUBLISH', topic=topic, payload=payload)
        elif p.type == mqtt.CONNECT:
            client_id, keepalive = mqtt.parse_connect(p)
            self.write(dir=direction, host=host, mqtt='CONNECT', client=client_id, keepalive=keepalive)
        elif p.type == mqtt.SUBSCRIBE:
            self.write(dir=direction, host=host, mqtt='SUBSCRIBE', topics=[t for t, _ in mqtt.parse_subscribe(p)[1]])
        elif p.type not in (mqtt.PINGREQ, mqtt.PINGRESP, mqtt.PUBACK):
            self.write(dir=direction, host=host, mqtt=str(p.type))
