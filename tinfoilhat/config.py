"""Settings, all read from environment variables (prefix TFH_)."""
from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

TRUE = {'1', 'true', 'yes', 'on'}


@dataclass(frozen=True)
class Config:
    data_dir: Path = Path('/data')
    # Home Assistant's MQTT broker
    mqtt_host: str = 'localhost'
    mqtt_port: int = 1883
    mqtt_username: str = ''
    mqtt_password: str = ''
    discovery_prefix: str = 'homeassistant'
    topic_prefix: str = 'tineco'
    # How the device appears in Home Assistant (empty name: "Tineco floor washer" in the chosen language)
    language: str = 'en'
    device_name: str = ''
    device_model: str = 'Floor One S7 Stretch'
    # Ports the floor washer connects to: fixed by its firmware
    device_port: int = 8883
    https_port: int = 443
    # Logging
    log_level: str = 'INFO'
    log_file: bool = True
    log_max_bytes: int = 5 * 1024 * 1024
    log_backups: int = 3
    # Proxy mode: pass everything on to the real cloud (off by default), and optionally write the messages down
    proxy: bool = False
    proxy_capture: bool = False
    proxy_capture_max_bytes: int = 20 * 1024 * 1024
    # Optional file for sending raw commands by hand (debugging): one "<cmd> <json>" per line
    command_file: Path | None = None

    @property
    def cert_file(self) -> Path:
        return self.data_dir / 'cert.pem'

    @property
    def key_file(self) -> Path:
        return self.data_dir / 'key.pem'

    @property
    def history_file(self) -> Path:
        return self.data_dir / 'history.json'

    @property
    def capture_file(self) -> Path | None:
        return self.data_dir / 'proxy.jsonl' if self.proxy_capture else None

    @classmethod
    def from_env(cls, env: dict | None = None) -> 'Config':
        env = os.environ if env is None else env

        def get(name: str, default):
            return env.get('TFH_' + name, default)

        password = get('MQTT_PASSWORD', '')
        password_file = get('MQTT_PASSWORD_FILE', '')
        if password_file:
            password = Path(password_file).read_text().strip()
        command_file = get('COMMAND_FILE', '')
        return cls(
            data_dir=Path(get('DATA_DIR', '/data')),
            mqtt_host=get('MQTT_HOST', 'localhost'),
            mqtt_port=int(get('MQTT_PORT', 1883)),
            mqtt_username=get('MQTT_USERNAME', ''),
            mqtt_password=password,
            discovery_prefix=get('DISCOVERY_PREFIX', 'homeassistant').strip('/'),
            topic_prefix=get('TOPIC_PREFIX', 'tineco').strip('/'),
            language=get('LANGUAGE', 'en').lower(),
            device_name=get('DEVICE_NAME', ''),
            device_model=get('DEVICE_MODEL', 'Floor One S7 Stretch'),
            device_port=int(get('DEVICE_PORT', 8883)),
            https_port=int(get('HTTPS_PORT', 443)),
            log_level=get('LOG_LEVEL', 'INFO').upper(),
            log_file=get('LOG_FILE', 'true').lower() in TRUE,
            log_max_bytes=int(float(get('LOG_MAX_MB', 5)) * 1024 * 1024),
            log_backups=int(get('LOG_BACKUPS', 3)),
            proxy=get('PROXY', 'false').lower() in TRUE,
            proxy_capture=get('PROXY_CAPTURE', 'false').lower() in TRUE,
            proxy_capture_max_bytes=int(float(get('PROXY_CAPTURE_MAX_MB', 20)) * 1024 * 1024),
            command_file=Path(command_file) if command_file else None,
        )
