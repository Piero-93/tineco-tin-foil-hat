"""Self-signed certificate for the fake cloud. The floor washer does not check it, so it only has to exist."""
from __future__ import annotations

import logging
import subprocess

from .config import Config

log = logging.getLogger('tinfoilhat')
HOSTS = ['jmq2-ngiot-eu.dc.robotww.ecouser.net', 'qas-gl-de-api.tineco.com']


def ensure_certificate(cfg: Config) -> None:
    if cfg.cert_file.exists() and cfg.key_file.exists():
        return
    cfg.data_dir.mkdir(parents=True, exist_ok=True)
    san = ','.join(f'DNS:{h}' for h in HOSTS)
    try:
        subprocess.run(['openssl', 'req', '-x509', '-newkey', 'rsa:2048', '-nodes', '-days', '3650',
                        '-subj', '/CN=tin-foil-hat', '-addext', f'subjectAltName={san}',
                        '-keyout', str(cfg.key_file), '-out', str(cfg.cert_file)],
                       check=True, capture_output=True)
    except FileNotFoundError:
        raise SystemExit(f'openssl is needed to create the certificate: install it, or put cert.pem and key.pem '
                         f'in {cfg.data_dir}') from None
    cfg.key_file.chmod(0o600)
    log.info('Created a self-signed certificate valid for 10 years in %s', cfg.data_dir)
