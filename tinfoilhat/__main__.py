from __future__ import annotations

import asyncio
import logging
import logging.handlers
import sys

from . import __version__
from .certs import ensure_certificate
from .cloud import Cloud
from .config import Config
from .i18n import Translator


def setup_logging(cfg: Config) -> None:
    fmt = logging.Formatter('%(asctime)s %(levelname)s %(message)s', '%Y-%m-%d %H:%M:%S')
    handlers: list[logging.Handler] = [logging.StreamHandler(sys.stdout)]
    if cfg.log_file:
        cfg.data_dir.mkdir(parents=True, exist_ok=True)
        handlers.append(logging.handlers.RotatingFileHandler(
            cfg.data_dir / 'tin-foil-hat.log', maxBytes=cfg.log_max_bytes, backupCount=cfg.log_backups,
            encoding='utf-8'))
    root = logging.getLogger('tinfoilhat')
    root.setLevel(cfg.log_level)
    for h in handlers:
        h.setFormatter(fmt)
        root.addHandler(h)


def main() -> None:
    cfg = Config.from_env()
    try:
        Translator(cfg.language)
    except ValueError as e:
        raise SystemExit(f'TFH_LANGUAGE: {e}') from None
    setup_logging(cfg)
    logging.getLogger('tinfoilhat').info('Tin-foil Hat %s', __version__)
    ensure_certificate(cfg)
    try:
        asyncio.run(Cloud(cfg).run())
    except KeyboardInterrupt:
        pass


if __name__ == '__main__':
    main()
