from pathlib import Path

from tinfoilhat.config import Config


def test_defaults():
    cfg = Config.from_env({})
    assert cfg.mqtt_host == 'localhost' and cfg.topic_prefix == 'tineco' and cfg.command_file is None
    assert cfg.cert_file == Path('/data/cert.pem') and cfg.log_level == 'INFO'
    assert cfg.language == 'en' and cfg.device_name == ''


def test_password_from_file(tmp_path):
    secret = tmp_path / 'pw'
    secret.write_text('s3cret\n')
    cfg = Config.from_env({'TFH_MQTT_USERNAME': 'tineco', 'TFH_MQTT_PASSWORD_FILE': str(secret),
                           'TFH_LOG_LEVEL': 'debug', 'TFH_LANGUAGE': 'IT', 'TFH_LOG_FILE': 'no', 'TFH_LOG_MAX_MB': '0.5'})
    assert (cfg.mqtt_username, cfg.mqtt_password) == ('tineco', 's3cret')
    assert cfg.log_level == 'DEBUG' and cfg.language == 'it' and cfg.log_file is False and cfg.log_max_bytes == 512 * 1024
