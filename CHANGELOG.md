# Changelog

## Unreleased

- Proxy mode (`TFH_PROXY`, off by default): passes everything on to the real cloud and back, while Home Assistant still gets the state and history; `TFH_PROXY_CAPTURE` writes the messages, without the cloud's tokens, to `proxy.jsonl`.

## 0.2.0

- Cleaning history: last cleaning and last self-clean with duration, battery and time per mode, running totals, "self-clean recommended", and an event at the end of every session. Kept in `history.json` in the data directory.

- Development images: `edge` for the main branch, `pr-<number>` for pull requests.
- `CONTRIBUTING.md`: tests, building the image yourself, pull requests.

## 0.1.0

First release.

- Fake Tineco cloud: MQTT over TLS on 8883 and the HTTPS firmware check on 443, no internet access.
- Home Assistant entities with MQTT discovery: status, battery, charging, tanks, self-clean progress, mode, connection.
- Settings from Home Assistant: voice volume, cleaning method, power and water of the Max, Suction and Custom modes.
- English and Italian labels (`TFH_LANGUAGE`).
- Self-signed certificate created on first start, rotating log without secrets or serial number, configuration from environment variables.
- Docker image for amd64, arm64 and armv7.
