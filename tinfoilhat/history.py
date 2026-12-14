"""Cleaning history: the last cleaning, the last self-clean, running totals and the self-clean reminder.

The floor washer reports each session when it ends (atr/dcs2, with atr/dcs1 for the totals) and says when a
self-clean is recommended (atr/SelfcleanRemind). This is kept in a file in the data directory, so it survives
restarts of Tin-foil Hat even though the machine reports it only once.
"""
from __future__ import annotations

import json
import logging
import os
import time
from datetime import datetime, timezone
from pathlib import Path

log = logging.getLogger('tinfoilhat.history')

# dcs2: time in each mode, in seconds
MODE_TIMES = {'m0dx': 'auto', 'm3dx': 'max', 'm4dx': 'suction', 'm6dx': 'custom'}
# dcs2 fields with a known meaning; the rest is kept as it is, under "other"
KNOWN = {'dsx', 'ssx', 'bpst', 'bp', *MODE_TIMES}

CLEANING, SELF_CLEAN = 'cleaning', 'self_clean'


def _number(value):
    """dcs1/dcs2 send counters as hexadecimal strings ("AF") and a few fields as plain numbers."""
    if isinstance(value, str):
        try:
            return int(value, 16)
        except ValueError:
            return value
    return value


def _timestamp(t: float) -> str:
    return datetime.fromtimestamp(t, timezone.utc).astimezone().isoformat(timespec='seconds')


class History:
    def __init__(self, path: Path | None = None):
        self.path = path
        self.data: dict = {'last_cleaning': None, 'last_self_clean': None, 'totals': None,
                           'self_clean_recommended': False}
        if path and path.exists():
            try:
                self.data.update(json.loads(path.read_text()))
            except (OSError, ValueError) as e:
                log.warning('Could not read %s (%s): starting with an empty history', path, e)

    def handle(self, topic: str, payload: str, now: float | None = None) -> tuple[bool, dict | None]:
        """A message from the floor washer. Returns (history changed, session event or None)."""
        parts = topic.split('/')
        if len(parts) < 3 or parts[1] != 'atr':
            return False, None
        try:
            data = json.loads(payload)
        except ValueError:
            return False, None
        if not isinstance(data, dict):
            return False, None

        name, event = parts[2], None
        if name == 'SelfcleanRemind' and data.get('sr') in (0, 1):
            self.data['self_clean_recommended'] = data['sr'] == 1
        elif name == 'dcs1' and (totals := self.totals(data)):
            self.data['totals'] = totals
        elif name == 'dcs2' and (event := self.session(data, time.time() if now is None else now)):
            if event['type'] == SELF_CLEAN:
                self.data['last_self_clean'] = event
                self.data['self_clean_recommended'] = False
            else:
                self.data['last_cleaning'] = event
        else:
            return False, None
        self.save()
        return True, event

    @staticmethod
    def session(data: dict, now: float) -> dict | None:
        """dcs2, the summary of a session that just ended; None if it has no length."""
        values = {k: _number(v) for k, v in data.items()}
        duration, self_clean = values.get('dsx'), values.get('ssx', 0)
        if not isinstance(duration, int):
            return None
        return {
            'type': SELF_CLEAN if self_clean else CLEANING,
            'start': _timestamp(now - duration),
            'end': _timestamp(now),
            'duration': duration,
            'battery_start': values.get('bpst'),
            'battery_end': values.get('bp'),
            'modes': {mode: values.get(field, 0) for field, mode in MODE_TIMES.items()},
            'other': {k: v for k, v in values.items() if k not in KNOWN},
        }

    @staticmethod
    def totals(data: dict) -> dict | None:
        """dcs1, the running totals; None if a counter is missing."""
        values = {k: _number(v) for k, v in data.items()}
        counters = ('dctx', 'sctx', 'dstx', 'sstx')
        if not all(isinstance(values.get(k), int) for k in counters):
            return None
        return {
            'cleanings': values['dctx'],
            'self_cleans': values['sctx'],
            # dstx counts every session, self-cleans included: what is left is the time spent cleaning
            'cleaning_time': values['dstx'] - values['sstx'],
            'self_clean_time': values['sstx'],
            'other': {k: v for k, v in values.items() if k not in counters},
        }

    def for_home_assistant(self) -> dict:
        return self.data

    def save(self) -> None:
        if not self.path:
            return
        tmp = self.path.with_suffix('.tmp')
        try:
            tmp.write_text(json.dumps(self.data, indent=1))
            os.replace(tmp, self.path)
        except OSError as e:
            log.warning('Could not save the history in %s: %s', self.path, e)
