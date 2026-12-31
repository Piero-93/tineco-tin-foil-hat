"""The fake cloud: what the floor washer connects to.

- MQTT over TLS on 8883: accepts the floor washer, keeps its state, sends it commands.
- HTTPS on 443: the firmware update check. Every request gets the cloud's "nothing to do" answer.
Nothing here ever connects to the internet.
"""
from __future__ import annotations

import asyncio
import json
import logging
import re
import ssl
import time
from dataclasses import dataclass

from . import mqtt, proxy, tineco
from .config import Config
from .history import History
from .homeassistant import HomeAssistant

log = logging.getLogger('tinfoilhat.cloud')
traffic = logging.getLogger('tinfoilhat.traffic')

# The cloud's answer when there is no firmware update ("操作成功" = "operation succeeded")
HTTPS_BODY = {'code': '0000', 'msg': '操作成功', 'data': None, 'success': True}
# Signatures, keys and the serial number: never in the log
SECRETS = re.compile(r'(authSign|authAppkey|token|snCode)=[^&\s]+', re.IGNORECASE)
SERIAL = re.compile(r'/[0-9a-z]{20}/')
CONNECT_TIMEOUT = 30        # seconds to wait for CONNECT on a new connection


def redact(request: str) -> str:
    """The request line without signatures and serial number (it is also a path segment)."""
    return SERIAL.sub('/…/', SECRETS.sub(r'\1=…', request))


def remember_server_name(ssl_obj, name, _ctx) -> None:
    """The host the floor washer asked for (SNI): in proxy mode, the server to connect to."""
    ssl_obj.tfh_server_name = name


def server_name(writer: asyncio.StreamWriter) -> str | None:
    ssl_obj = writer.get_extra_info('ssl_object')
    return getattr(ssl_obj, 'tfh_server_name', None)


@dataclass
class Session:
    """One connection from the floor washer."""
    did: str | None = None
    keepalive: int = 0
    host: str = ''                          # proxy mode: the cloud server this connection goes to
    upstream: asyncio.StreamWriter | None = None


class Cloud:
    def __init__(self, cfg: Config):
        self.cfg = cfg
        self.state = tineco.State()
        self.history = History(cfg.history_file)
        self.devices: dict[str, asyncio.StreamWriter] = {}     # did -> connection
        self.capture = proxy.Capture(cfg.capture_file, cfg.proxy_capture_max_bytes)
        self.ha = HomeAssistant(cfg, on_command=self.setting_from_ha, on_connect=self.ha_connected)

    # ---- Home Assistant ---------------------------------------------------------------------------------------
    def ha_connected(self) -> None:
        self.ha.publish_connected(bool(self.devices))
        self.ha.publish_history(self.history.for_home_assistant())
        if self.state.fields:
            self.ha.publish_state(self.state.for_home_assistant())

    def setting_from_ha(self, setting: str, option: str) -> None:
        did = next(iter(self.devices), None)
        if did is None:
            log.warning('%s = %s not sent: the floor washer is not connected', setting, option)
            return
        log.info('From Home Assistant: %s = %s', setting, option)
        commands = self.state.commands_for(setting, option)
        self.send(did, *commands[0])
        loop = asyncio.get_running_loop()
        for n, (cmd, payload) in enumerate(commands[1:], 1):
            loop.call_later(1.5 * n, self._send_if_connected, did, cmd, payload)

    def _send_if_connected(self, did: str, cmd: str, payload: str) -> None:
        if did in self.devices:
            self.send(did, cmd, payload)

    def state_changed(self) -> None:
        self.ha.publish_state(self.state.for_home_assistant())

    # ---- floor washer -----------------------------------------------------------------------------------------
    def send(self, did: str, cmd: str, payload: str) -> None:
        writer = self.devices.get(did)
        if writer is None:
            log.warning('%s not sent: the floor washer is not connected', cmd)
            return
        topic = tineco.request_topic(cmd, did)
        writer.write(mqtt.publish(topic, payload))
        traffic.debug('-> %s %s', topic, payload)

    async def device_session(self, reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
        peer = writer.get_extra_info('peername')[0]
        log.info('Floor washer connected from %s', peer)
        session = Session()
        buf = b''
        pump: asyncio.Task | None = None
        try:
            if self.cfg.proxy:
                session.host = server_name(writer) or proxy.DEFAULT_HOSTS[self.cfg.device_port]
                reader_up, session.upstream = await self.connect_upstream(session.host, self.cfg.device_port)
                pump = asyncio.create_task(self._pump_from_cloud(reader_up, writer, session))
            while True:
                # MQTT keepalive: a client that is silent for 1.5 times its keepalive is gone (Wi-Fi lost, asleep)
                timeout = session.keepalive * 1.5 if session.keepalive else CONNECT_TIMEOUT
                data = await asyncio.wait_for(reader.read(65536), timeout)
                if not data:
                    break
                packets, buf = mqtt.split_packets(buf + data)
                for p in packets:
                    self._device_packet(p, writer, session)
                if session.upstream:
                    session.upstream.write(data)
                    await session.upstream.drain()
                await writer.drain()
        except asyncio.TimeoutError:
            log.info('Floor washer silent for too long: closing the connection')
        except (ConnectionError, ssl.SSLError, asyncio.IncompleteReadError) as e:
            log.info('Floor washer connection error: %s', e)
        except Exception:
            log.exception('Unexpected error with the floor washer')
        finally:
            if pump:
                pump.cancel()
            if session.upstream:
                session.upstream.close()
            if session.did and self.devices.get(session.did) is writer:
                del self.devices[session.did]
                self.ha.publish_connected(False)
            log.info('Floor washer disconnected (%s)', peer)
            writer.close()

    def _device_packet(self, p: mqtt.Packet, writer: asyncio.StreamWriter, session: Session) -> None:
        did = session.did
        if p.type == mqtt.CONNECT:
            client_id, keepalive = mqtt.parse_connect(p)
            did = session.did = tineco.device_id(client_id)
            session.keepalive = keepalive
            self.devices[did] = writer
            self._reply(session, writer, mqtt.CONNACK_ACCEPTED)
            self.capture.packet('device->cloud', session.host, p)
            traffic.debug('<- CONNECT %s keepalive %s', client_id, keepalive)
            self.ha.publish_connected(True)
        elif p.type == mqtt.PUBLISH:
            topic, qos, pid, raw = mqtt.parse_publish(p)
            if qos:
                self._reply(session, writer, mqtt.puback(qos, pid))
            self.capture.packet('device->cloud', session.host, p)
            try:
                payload = raw.decode()
            except UnicodeDecodeError:
                payload = 'hex:' + raw.hex()
            traffic.debug('<- %s %s', topic, payload)
            if self.state.handle(topic, payload):
                self.state_changed()
            changed, session = self.history.handle(topic, payload)
            if changed:
                self.ha.publish_history(self.history.for_home_assistant())
            if session:
                log.info('Session ended: %s, %d s', session['type'], session['duration'])
                self.ha.publish_session(session)
        elif p.type == mqtt.PUBREL:
            self._reply(session, writer, mqtt.pubcomp(p.body))
        elif p.type == mqtt.SUBSCRIBE:
            pid, topics = mqtt.parse_subscribe(p)
            self._reply(session, writer, mqtt.suback(pid, [q for _, q in topics]))
            self.capture.packet('device->cloud', session.host, p)
            traffic.debug('<- SUBSCRIBE %s', [t for t, _ in topics])
            if did and not session.upstream:
                # Like the cloud: the time first, then we ask for the full state and the saved modes
                self.send(did, 'SetTime', tineco.set_time_payload())
                self.send(did, 'gci', '{}')
                self.send(did, 'QueryMode', '{}')
        elif p.type == mqtt.PINGREQ:
            self._reply(session, writer, mqtt.PINGRESP_PACKET)
        elif p.type == mqtt.DISCONNECT:
            traffic.debug('<- DISCONNECT')
        else:
            traffic.debug('<- packet type %s: %s', p.type, p.body[:40].hex())

    # ---- proxy mode ---------------------------------------------------------------------------------------------
    @staticmethod
    def _reply(session: Session, writer: asyncio.StreamWriter, data: bytes) -> None:
        """Answer the floor washer ourselves, unless the real cloud is doing it (proxy mode)."""
        if session.upstream is None:
            writer.write(data)

    async def connect_upstream(self, host: str, port: int) -> tuple[asyncio.StreamReader, asyncio.StreamWriter]:
        log.info('Proxy: connecting to the cloud %s:%s', host, port)
        return await proxy.open_upstream(host, port)

    async def _pump_from_cloud(self, reader: asyncio.StreamReader, writer: asyncio.StreamWriter,
                               session: Session) -> None:
        """What the cloud says, to the floor washer: whole packets only, so that our own commands (written on the
        same connection) never land in the middle of one."""
        buf = b''
        try:
            while True:
                data = await reader.read(65536)
                if not data:
                    break
                packets, buf = mqtt.split_packets(buf + data)
                for p in packets:
                    self.capture.packet('cloud->device', session.host, p)
                    if p.type == mqtt.PUBLISH:
                        traffic.debug('<- cloud %s', mqtt.parse_publish(p)[0])
                    writer.write(proxy.raw(p))
                await writer.drain()
        except (ConnectionError, ssl.SSLError, asyncio.IncompleteReadError) as e:
            log.info('Proxy: cloud connection error: %s', e)
        finally:
            log.info('Proxy: the cloud closed the connection')
            writer.close()

    async def https_proxy(self, reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
        host = server_name(writer) or proxy.DEFAULT_HOSTS[self.cfg.https_port]
        upstream = None
        try:
            data = await asyncio.wait_for(reader.read(65536), 15)
            request = data.split(b'\r\n', 1)[0].decode('utf-8', 'replace')
            log.info('HTTPS request (to the cloud): %s', redact(request))
            self.capture.write(dir='device->cloud', host=host, https=redact(request))
            up_reader, upstream = await self.connect_upstream(host, self.cfg.https_port)
            upstream.write(data)
            await upstream.drain()
            answer = await asyncio.wait_for(up_reader.read(65536), 15)
            while answer:
                writer.write(answer)
                await writer.drain()
                try:
                    answer = await asyncio.wait_for(up_reader.read(65536), 2)
                except asyncio.TimeoutError:
                    break           # the cloud keeps the connection open: the answer is complete
        except Exception as e:
            log.info('HTTPS proxy: %r', e)
        finally:
            if upstream:
                upstream.close()
            writer.close()

    async def https_session(self, reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
        try:
            data = await asyncio.wait_for(reader.read(65536), 15)
            request = data.split(b'\r\n', 1)[0].decode('utf-8', 'replace')
            log.info('HTTPS request: %s', redact(request))
            body = json.dumps({**HTTPS_BODY, 'time': int(time.time() * 1000)}, ensure_ascii=False,
                              separators=(',', ':')).encode()
            writer.write(b'HTTP/1.1 200 \r\nServer: nginx\r\nContent-Type: application/json;charset=utf-8\r\n'
                         b'Content-Length: ' + str(len(body)).encode() + b'\r\nConnection: close\r\n\r\n' + body)
            await writer.drain()
        except Exception as e:
            log.info('HTTPS error: %r', e)
        finally:
            writer.close()

    # ---- raw commands by hand (debugging) -----------------------------------------------------------------------
    async def command_file(self) -> None:
        path = self.cfg.command_file
        log.info('Reading raw commands from %s', path)
        while True:
            await asyncio.sleep(1)
            try:
                if not path.exists() or path.stat().st_size == 0:
                    continue
                lines = path.read_text().splitlines()
                path.write_text('')
                for line in filter(None, map(str.strip, lines)):
                    cmd, _, payload = line.partition(' ')
                    payload = payload.strip() or (tineco.set_time_payload() if cmd == 'SetTime' else '{}')
                    for did in list(self.devices) or [None]:
                        self.send(did, cmd, payload)
            except Exception:
                log.exception('Error reading %s', path)

    async def run(self) -> None:
        tls = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        tls.load_cert_chain(self.cfg.cert_file, self.cfg.key_file)
        tls.sni_callback = remember_server_name
        await asyncio.start_server(self.device_session, '0.0.0.0', self.cfg.device_port, ssl=tls)
        await asyncio.start_server(self.https_proxy if self.cfg.proxy else self.https_session, '0.0.0.0',
                                   self.cfg.https_port, ssl=tls)
        if self.cfg.proxy:
            log.warning('Proxy mode: everything goes to the real cloud%s',
                        ', messages written to ' + str(self.cfg.capture_file) if self.cfg.proxy_capture else '')
        log.info('Waiting for the floor washer on ports %s and %s', self.cfg.device_port, self.cfg.https_port)
        tasks = [self.ha.run()]
        if self.cfg.command_file:
            tasks.append(self.command_file())
        await asyncio.gather(*tasks)
