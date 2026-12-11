"""The Tineco protocol: what the floor washer reports and the commands it accepts.

Topics follow the Ecovacs scheme (the same cloud platform):
  device -> cloud, spontaneous:  iot/atr/<name>/<did>/<class>/<resource>/j
  cloud -> device, request:      iot/p2p/<cmd>/<sender>/<did>/<class>/<resource>/q/<id>/j
  device -> cloud, reply:        same topic with sender and receiver swapped and "p" instead of "q"
See PROTOCOL.md for the fields.
"""
from __future__ import annotations

import json
import random
import string
import time

# Who the requests come from. Any "<id>/<class>/<resource>" works: the floor washer just swaps it in its replies.
SENDER = 'tinfoil/ecosys/1234'

# wm: what the machine is doing
STATUS = {1: 'Off', 2: 'Docked', 3: 'Cleaning', 8: 'Self-cleaning', 10: 'Paused'}
# selectmode / md: the cleaning modes (button on the handle)
MODES = {0: 'Auto', 3: 'Max', 4: 'Suction', 6: 'Custom'}
VOLUMES = {1: 'Low', 2: 'Medium', 3: 'High'}
METHODS = {0: 'Clean water', 1: 'Solution'}
POWERS = {0: '90 W', 1: '120 W', 2: '150 W'}
WATER = {0: 'Spray', 1: 'Wet', 2: 'Medium', 3: 'Rinse'}
MUTE = 'Mute'
UNKNOWN = 'Unknown'

BATTERY_FULL = 240          # bp when charging is finished and the machine is resting on the base
DIRTY_TANK_FULL = 256       # e2 bit
CLEAN_WATER_LOW = 64        # e2 bit

# Settings exposed as selects: id -> (name, options, icon)
SETTINGS = {
    'voice_volume': ('Voice volume', [MUTE] + list(VOLUMES.values()), 'mdi:volume-high'),
    'cleaning_method': ('Cleaning method', list(METHODS.values()), 'mdi:water-plus'),
    'max_power': ('Max mode power', list(POWERS.values()), 'mdi:flash'),
    'suction_power': ('Suction mode power', list(POWERS.values()), 'mdi:vacuum'),
    'custom_power': ('Custom mode power', list(POWERS.values()), 'mdi:flash-outline'),
    'custom_water': ('Custom mode water', list(WATER.values()), 'mdi:water'),
}
# Mode settings: id -> (md, field, names)
MODE_SETTINGS = {
    'max_power': (3, 'vm', POWERS),
    'suction_power': (4, 'vm', POWERS),
    'custom_power': (6, 'vm', POWERS),
    'custom_water': (6, 'wm', WATER),
}
# The custom mode may not exist yet: it is created with these values, as the app does
CUSTOM_DEFAULT = {'vm': 0, 'wm': 3}


def _inverse(d: dict) -> dict:
    return {v: k for k, v in d.items()}


def compact(d: dict) -> str:
    return json.dumps(d, separators=(',', ':'))


def device_id(client_id: str) -> str:
    """'<did>@<class>/<resource>' (MQTT client id) -> '<did>/<class>/<resource>' (as used in topics)."""
    did, sep, rest = client_id.partition('@')
    return f'{did}/{rest}' if sep else client_id


def request_topic(cmd: str, did: str) -> str:
    request_id = ''.join(random.choice(string.ascii_letters + string.digits) for _ in range(4))
    return f'iot/p2p/{cmd}/{SENDER}/{did}/q/{request_id}/j'


def set_time_payload(now: float | None = None) -> str:
    ms = int((time.time() if now is None else now) * 1000)
    return compact({'ts': ms, 'tsInSec': ms // 1000})


class State:
    """Latest known state of the floor washer, built from what it reports."""

    def __init__(self):
        self.fields: dict = {}

    def update(self, fields: dict) -> bool:
        """Merge fields; True if anything changed."""
        changed = any(self.fields.get(k) != v for k, v in fields.items())
        self.fields.update(fields)
        return changed

    def handle(self, topic: str, payload: str) -> bool:
        """A message from the floor washer. True if the state changed."""
        parts = topic.split('/')
        if len(parts) < 3:
            return False
        try:
            data = json.loads(payload)
        except ValueError:
            return False
        if not isinstance(data, dict):
            return False
        kind, name, reply = parts[1], parts[2], '/p/' in topic
        if kind == 'atr' and name == 'cft':                         # full state, on every change
            return self.update(data)
        if kind == 'p2p' and reply and name in ('gci', 'cfp'):       # replies to state requests and settings
            return self.update(data)
        if kind == 'p2p' and reply and name == 'QueryMode':          # saved mode settings
            modes = {c.get('md'): {k: v for k, v in c.items() if k != 'md'} for c in data.get('cfg', [])}
            return self.update({'modes': modes})
        return False

    @property
    def battery(self) -> int | None:
        bp = self.fields.get('bp')
        if not isinstance(bp, int):
            return None
        return 100 if bp == BATTERY_FULL else bp

    def settings(self) -> dict:
        f = self.fields
        modes = f.get('modes') or {}
        out = {'voice_volume': MUTE if f.get('msr') == 1 else VOLUMES.get(f.get('vl')),
               'cleaning_method': METHODS.get(f.get('cleanway'))}
        for sid, (md, field, names) in MODE_SETTINGS.items():
            out[sid] = names.get((modes.get(md) or {}).get(field))
        return out

    def for_home_assistant(self) -> dict:
        f = self.fields
        wm, bp, e2 = f.get('wm'), f.get('bp'), f.get('e2') or 0
        return {
            'status': STATUS.get(wm, UNKNOWN),
            'wm': wm,
            'battery': self.battery,
            'charging': wm in (2, 8) and bp is not None and bp != BATTERY_FULL,
            'dirty_water_full': bool(e2 & DIRTY_TANK_FULL),
            'clean_water_low': bool(e2 & CLEAN_WATER_LOW),
            'e1': f.get('e1'), 'e2': e2, 'e3': f.get('e3'),
            'self_clean_progress': f.get('selfclean_progress') if wm == 8 else 0,
            'self_clean_phase': f.get('selfclean_process'),
            'mode': MODES.get(f.get('selectmode'), UNKNOWN),
            **self.settings(),
            'updated': time.strftime('%Y-%m-%dT%H:%M:%S%z'),
        }

    def commands_for(self, setting: str, option: str) -> list[tuple[str, str]]:
        """Commands that apply a setting chosen in Home Assistant, as the app sends them."""
        if setting not in SETTINGS or option not in SETTINGS[setting][1]:
            raise ValueError(f'unknown setting {setting!r} = {option!r}')
        if setting == 'voice_volume':
            if option == MUTE:
                return [('cfp', compact({'ms': 1}))]
            return [('cfp', compact({'vl': _inverse(VOLUMES)[option], 'ms': 0}))]
        if setting == 'cleaning_method':
            return [('cfp', compact({'cleanway': _inverse(METHODS)[option]}))]
        md, field, names = MODE_SETTINGS[setting]
        command = {'md': md, field: _inverse(names)[option]}
        if md == 6:
            # Always send power and water together: if the custom mode does not exist, this creates it
            current = (self.fields.get('modes') or {}).get(6) or CUSTOM_DEFAULT
            command = {'md': 6, 'vm': current.get('vm', 0), 'wm': current.get('wm', 3), **command}
        # UpdateMode does not trigger a state message: read the modes back afterwards
        return [('UpdateMode', compact(command)), ('QueryMode', '{}')]
