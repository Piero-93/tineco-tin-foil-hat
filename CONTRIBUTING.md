# Contributing

Bug fixes, other floor washer models and new translations are welcome. For anything bigger than a small fix, open an issue first so we can agree on the approach.

## Run the tests

Tin-foil Hat uses only the Python standard library (3.11 or later). The tests need pytest:

```sh
pip install pytest
python -m pytest -q
```

GitHub runs the same tests on Python 3.11, 3.12 and 3.13 for every pull request.

## Try your change

With Docker, build the image from your copy of the repository and use it in place of the published one:

```sh
docker build -t tin-foil-hat .
```

In `compose.yaml`, set `image: tin-foil-hat` and run `docker compose up -d`.

Without Docker you also need `openssl` (for the certificate):

```sh
pip install .
TFH_DATA_DIR=./data TFH_MQTT_HOST=192.168.1.50 tin-foil-hat
```

Port 443 needs root on most systems. For tests without the real device, `TFH_DEVICE_PORT` and `TFH_HTTPS_PORT` move both listeners to other ports.

From your fork: once you enable Actions there, every push to your `main` publishes `ghcr.io/<your-name>/tineco-tin-foil-hat:edge` to your own registry. GitHub creates the package as private: make it public or log in to pull it.

## Pull requests

- One change per pull request, with tests for new behaviour.
- Add a line to `CHANGELOG.md` under "Unreleased", and update the README if you change what users see or configure.
- Code, comments and documentation in English; user-facing labels go through `tinfoilhat/i18n.py`.

Pull requests from forks are built and tested, but their image is not published: the maintainer builds it from your branch to try it on a real floor washer.
