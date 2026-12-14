"""Home Assistant side: MQTT discovery and a small MQTT client that reconnects by itself."""
from __future__ import annotations

import asyncio
import json
import logging
from typing import Callable

from . import __version__, mqtt
from .config import Config
from .history import CLEANING, SELF_CLEAN
from .i18n import Translator
from .tineco import MODES, SETTINGS, STATUS, UNKNOWN

log = logging.getLogger('tinfoilhat.ha')


class Topics:
    def __init__(self, cfg: Config):
        p = cfg.topic_prefix
        self.state = f'{p}/state'
        self.bridge = f'{p}/bridge'              # this service: online / offline (last will)
        self.connected = f'{p}/connected'        # the floor washer: online / offline
        self.command = f'{p}/command/'           # + setting id
        self.history = f'{p}/history'            # last sessions and totals (retained)
        self.session = f'{p}/session'            # one message at the end of every session (not retained)
        self.discovery = cfg.discovery_prefix
        self.prefix = p


def discovery(cfg: Config) -> list[tuple[str, dict]]:
    """(topic, config) for every entity."""
    t, tr = Topics(cfg), Translator(cfg.language)
    device = {'identifiers': [f'tin_foil_hat_{t.prefix}'], 'manufacturer': 'Tineco',
              'name': cfg.device_name or tr.name('Tineco floor washer'),
              'model': cfg.device_model}
    origin = {'name': 'Tin-foil Hat', 'sw_version': __version__,
              'support_url': 'https://github.com/Piero-93/tineco-tin-foil-hat'}
    base = {'state_topic': t.state, 'availability_topic': t.bridge, 'device': device, 'origin': origin}

    def entity(component: str, oid: str, name: str, **extra) -> tuple[str, dict]:
        conf = dict(base, name=tr.name(name), unique_id=f'{t.prefix}_{oid}',
                    default_entity_id=f'{component}.{t.prefix}_{oid}')
        conf.update(extra)
        return f'{t.discovery}/{component}/{t.prefix}/{oid}/config', conf

    def flag(key: str) -> str:
        return "{{ 'ON' if value_json.%s else 'OFF' }}" % key

    entities = [
        entity('sensor', 'status', 'Status', device_class='enum', icon='mdi:floor-plan',
               options=tr.labels_for('status', list(STATUS.values()) + [UNKNOWN]),
               value_template='{{ value_json.status }}',
               json_attributes_topic=t.state,
               json_attributes_template='{{ {"wm": value_json.wm, "e1": value_json.e1, "e2": value_json.e2, '
                                        '"e3": value_json.e3, "self_clean_phase": value_json.self_clean_phase}'
                                        ' | tojson }}'),
        entity('sensor', 'battery', 'Battery', device_class='battery', unit_of_measurement='%',
               state_class='measurement', value_template='{{ value_json.battery }}'),
        entity('binary_sensor', 'charging', 'Charging', device_class='battery_charging',
               value_template=flag('charging')),
        entity('binary_sensor', 'dirty_water_full', 'Dirty water tank full', device_class='problem',
               icon='mdi:water-alert', value_template=flag('dirty_water_full')),
        entity('binary_sensor', 'clean_water_low', 'Clean water low', device_class='problem',
               icon='mdi:water-minus', value_template=flag('clean_water_low')),
        entity('sensor', 'self_clean_progress', 'Self-clean progress', unit_of_measurement='%', icon='mdi:autorenew',
               value_template='{{ value_json.self_clean_progress }}'),
        entity('sensor', 'mode', 'Mode', device_class='enum', icon='mdi:tune-variant',
               options=tr.labels_for('mode', list(MODES.values()) + [UNKNOWN]),
               value_template='{{ value_json.mode }}'),
    ]
    for oid, (name, options, icon) in SETTINGS.items():
        entities.append(entity('select', oid, name, options=tr.labels_for(oid, options), icon=icon,
                               command_topic=t.command + oid,
                               value_template='{{ value_json.%s }}' % oid, entity_category='config'))

    # Cleaning history: all from the retained history topic, unknown until the first session
    def from_history(component: str, oid: str, name: str, **extra) -> tuple[str, dict]:
        return entity(component, oid, name, state_topic=t.history, **extra)

    entities += [
        from_history('sensor', 'last_cleaning', 'Last cleaning', device_class='timestamp', icon='mdi:broom',
                     value_template='{{ value_json.last_cleaning.end if value_json.last_cleaning else None }}',
                     json_attributes_topic=t.history,
                     json_attributes_template='{{ (value_json.last_cleaning or {}) | tojson }}'),
        from_history('sensor', 'last_cleaning_duration', 'Last cleaning duration', device_class='duration',
                     unit_of_measurement='min', icon='mdi:timer-outline',
                     value_template='{{ (value_json.last_cleaning.duration / 60) | round(1) '
                                    'if value_json.last_cleaning else None }}'),
        from_history('sensor', 'last_self_clean', 'Last self-clean', device_class='timestamp', icon='mdi:autorenew',
                     value_template='{{ value_json.last_self_clean.end if value_json.last_self_clean else None }}',
                     json_attributes_topic=t.history,
                     json_attributes_template='{{ (value_json.last_self_clean or {}) | tojson }}'),
        from_history('binary_sensor', 'self_clean_recommended', 'Self-clean recommended',
                     icon='mdi:alert-circle-outline', value_template=flag('self_clean_recommended')),
        from_history('sensor', 'cleanings', 'Cleanings', state_class='total_increasing', icon='mdi:counter',
                     value_template='{{ value_json.totals.cleanings if value_json.totals else None }}'),
        from_history('sensor', 'self_cleans', 'Self-cleans', state_class='total_increasing', icon='mdi:counter',
                     value_template='{{ value_json.totals.self_cleans if value_json.totals else None }}'),
        # In minutes, so that daily statistics are precise; Home Assistant can show it in hours
        from_history('sensor', 'cleaning_time', 'Cleaning time', device_class='duration', unit_of_measurement='min',
                     state_class='total_increasing', icon='mdi:timer-sand', suggested_display_precision=0,
                     value_template='{{ (value_json.totals.cleaning_time / 60) | round(1) '
                                    'if value_json.totals else None }}',
                     json_attributes_topic=t.history,
                     json_attributes_template='{{ (value_json.totals or {}) | tojson }}'),
        entity('event', 'session', 'Session', state_topic=t.session, event_types=[CLEANING, SELF_CLEAN],
               icon='mdi:history'),
    ]
    entities.append(entity('binary_sensor', 'connected', 'Connected', device_class='connectivity',
                           state_topic=t.connected, payload_on='online', payload_off='offline',
                           entity_category='diagnostic'))
    return entities


class HomeAssistant:
    """Publishes the state and passes the settings chosen in Home Assistant to on_command(setting, option)."""

    def __init__(self, cfg: Config, on_command: Callable[[str, str], None], on_connect: Callable[[], None]):
        self.cfg, self.topics, self.tr = cfg, Topics(cfg), Translator(cfg.language)
        self.on_command, self.on_connect = on_command, on_connect
        self.writer: asyncio.StreamWriter | None = None

    def publish(self, topic: str, payload: str, retain: bool = True) -> None:
        if self.writer is None:
            return
        try:
            self.writer.write(mqtt.publish(topic, payload, retain))
        except Exception:                                   # the reconnect loop notices
            pass

    def publish_state(self, state: dict) -> None:
        self.publish(self.topics.state, json.dumps(self.tr.state(state), ensure_ascii=False, separators=(',', ':')))

    def publish_history(self, history: dict) -> None:
        self.publish(self.topics.history, json.dumps(history, ensure_ascii=False, separators=(',', ':')))

    def publish_session(self, session: dict) -> None:
        payload = dict(session)
        payload['event_type'] = payload.pop('type')         # the name Home Assistant's event entity expects
        self.publish(self.topics.session, json.dumps(payload, ensure_ascii=False, separators=(',', ':')), retain=False)

    def publish_connected(self, connected: bool) -> None:
        self.publish(self.topics.connected, 'online' if connected else 'offline')

    async def run(self) -> None:
        while True:
            try:
                await self._session()
            except Exception as e:
                log.warning('MQTT connection to Home Assistant lost (%s): retrying in 15 s', e or type(e).__name__)
            self.writer = None
            await asyncio.sleep(15)

    async def _session(self) -> None:
        cfg, t = self.cfg, self.topics
        reader, writer = await asyncio.open_connection(cfg.mqtt_host, cfg.mqtt_port)
        try:
            writer.write(mqtt.connect(f'tin-foil-hat-{t.prefix}', cfg.mqtt_username, cfg.mqtt_password,
                                      t.bridge, 'offline'))
            await writer.drain()
            ack = await asyncio.wait_for(reader.readexactly(4), 10)
            if ack[0] >> 4 != mqtt.CONNACK or ack[3] != 0:
                raise ConnectionError(f'broker refused the connection (code {ack[3]})')
            self.writer = writer
            log.info('Connected to MQTT broker %s:%s', cfg.mqtt_host, cfg.mqtt_port)
            for topic, conf in discovery(cfg):
                self.publish(topic, json.dumps(conf, ensure_ascii=False))
            self.publish(t.bridge, 'online')
            self.on_connect()
            writer.write(mqtt.subscribe(1, t.command + '+'))
            await writer.drain()
            pinger = asyncio.create_task(self._ping(writer))
            try:
                buf = b''
                while True:
                    # We ping every 30 s and the broker answers: silence means the connection is dead
                    data = await asyncio.wait_for(reader.read(65536), 90)
                    if not data:
                        raise ConnectionError('closed by the broker')
                    packets, buf = mqtt.split_packets(buf + data)
                    for p in packets:
                        if p.type == mqtt.PUBLISH:
                            topic, _, _, payload = mqtt.parse_publish(p)
                            self._command(topic, payload.decode('utf-8', 'replace').strip())
            finally:
                pinger.cancel()
        finally:
            writer.close()

    def _command(self, topic: str, option: str) -> None:
        setting = topic.rsplit('/', 1)[-1]
        option = self.tr.back(setting, option)
        if setting in SETTINGS and option in SETTINGS[setting][1]:
            try:
                self.on_command(setting, option)
            except Exception:
                log.exception('Could not apply %s = %s', setting, option)
        else:
            log.warning('Ignored command %s = %r', setting, option)

    @staticmethod
    async def _ping(writer: asyncio.StreamWriter) -> None:
        while True:
            await asyncio.sleep(30)
            writer.write(mqtt.PINGREQ_PACKET)
            await writer.drain()
