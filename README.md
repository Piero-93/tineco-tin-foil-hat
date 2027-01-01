<p align="center"><img src="assets/icon.svg" width="128" alt=""></p>

# Tin-foil Hat

**A tin-foil hat for your Tineco floor washer: it keeps the cloud out and Home Assistant in.**

Tin-foil Hat is a small service that pretends to be the Tineco cloud. Your floor washer connects to it instead of the real one, and Tin-foil Hat publishes everything to Home Assistant over MQTT: status, battery, tanks, self-cleaning, the cleaning mode and the settings you would normally change in the app. Nothing leaves your home.

It was written for a **Floor One S7 Stretch**. Other Tineco smart floor washers probably speak the same language; see [Other models](#other-models).

> Not affiliated with, endorsed by or connected to Tineco. "Tineco" and "Floor One" are trademarks of their owner and are used here only to say which devices this works with.

<p align="center"><img src="assets/screenshot.png" alt="A Home Assistant dashboard with the floor washer's status, cleaning history and settings"></p>

## Contents

- [What you get](#what-you-get)
- [How it works](#how-it-works)
- [Before you start](#before-you-start)
- [Installation](#installation)
- [Entities in Home Assistant](#entities-in-home-assistant)
- [Configuration](#configuration)
- [Example: "empty the dirty water" reminder](#example-empty-the-dirty-water-reminder)
- [Logs and troubleshooting](#logs-and-troubleshooting)
- [Security](#security)
- [Going back to the cloud](#going-back-to-the-cloud)
- [Other models](#other-models)
- [Contributing](#contributing)
- [License](#license)

## What you get

- The floor washer's state in Home Assistant the moment it changes: off, docked, cleaning, paused, self-cleaning.
- Battery level and charging, dirty water tank full, clean water low, self-clean progress, the mode selected on the handle.
- A cleaning history: last cleaning and last self-clean (when, how long, battery used), totals since the machine was new, a "self-clean recommended" sensor and an event at the end of every session.
- The app's settings as selects in Home Assistant: voice volume (or mute), clean water or cleaning solution, and the power and water level of the Max, Suction and Custom modes.
- No account, no app, no cloud. The floor washer cannot reach the internet and does not need to.

What it cannot do, because the floor washer does not allow it: start or stop cleaning or self-cleaning remotely (the app cannot either: self-cleaning starts from the button on the base), and show the past history the app keeps in the cloud: Tin-foil Hat's history starts from the first session after installing it.

## How it works

```mermaid
flowchart LR
    W[Floor washer] -- "MQTT over TLS, port 8883" --> T["Tin-foil Hat<br>(fake cloud)"]
    W -- "HTTPS, port 443<br>(firmware check)" --> T
    T -- state --> B["MQTT broker<br>(e.g. Mosquitto)"]
    B -- settings --> T
    B <--> H[Home Assistant]
    D[("Your DNS")] -. "cloud host names point to Tin-foil Hat,<br>for this device only" .-> W
```

The floor washer talks to two cloud servers: an MQTT broker on port 8883 (status and commands) and an HTTPS server on port 443 (firmware update check). It does **not** verify the servers' certificates. So if your DNS answers with the address of Tin-foil Hat, the floor washer connects to it without noticing.

Tin-foil Hat then does what the cloud does: it accepts the connection, sets the clock, reads the state, sends the settings you choose, and answers "no update available" to the firmware check. On the other side it connects to your MQTT broker and creates the entities with MQTT discovery.

## Before you start

You need:

1. **A DNS server that can rewrite names**, used by the floor washer (normally it gets it from DHCP). AdGuard Home, Pi-hole, dnsmasq or OpenWrt all work. Ideally it can rewrite for one client only; see [step 3](#3-point-the-cloud-host-names-to-tin-foil-hat).
2. **Docker** (or Python 3.11+) on a machine that is always on.
3. **Ports 443 and 8883 free on the address Tin-foil Hat uses.** The floor washer always uses these ports; they cannot be changed. If your server already uses 443 (a reverse proxy, for example), give Tin-foil Hat an address of its own, as in the example compose file.
4. **Home Assistant 2025.10 or later** and an MQTT broker connected to it, such as the Mosquitto add-on, with the MQTT integration set up.
5. **A fixed IP address for the floor washer** (a DHCP reservation), so the DNS rewrite and the firewall rule always apply to it.
6. The floor washer must have been **set up with the Tineco app at least once**, so it knows your Wi-Fi. After that you no longer need the app.

## Installation

### 1. Create an MQTT user

Create a user for Tin-foil Hat on your MQTT broker. With the Mosquitto add-on: add it as a Home Assistant user or in the add-on's `logins` option. With your own Mosquitto: `mosquitto_passwd /path/to/passwd tineco`.

### 2. Start Tin-foil Hat

Copy [`compose.example.yaml`](compose.example.yaml) to `compose.yaml`, adjust it, then:

```sh
mkdir data
printf '%s' 'the-mqtt-password' > data/mqtt-password
chmod 600 data/mqtt-password
docker compose up -d
docker compose logs -f
```

You should see:

```
INFO Tin-foil Hat 0.2.0
INFO Created a self-signed certificate valid for 10 years in /data
INFO Waiting for the floor washer on ports 8883 and 443
INFO Connected to MQTT broker 192.168.1.10:1883
```

The device "Tineco floor washer" appears in Home Assistant (Settings → Devices & services → MQTT), unavailable until the floor washer connects.

**Network options.** The example gives the container its own LAN address with macvlan, which avoids any port conflict. With macvlan, the host and the container cannot reach each other directly: if your MQTT broker runs on the same host, connect the container to a second, normal network as well and reach the host through it, for example with `extra_hosts: ["host.docker.internal:host-gateway"]` and `TFH_MQTT_HOST: host.docker.internal`. If ports 443 and 8883 are free on your server, you can skip macvlan and publish the ports instead (`ports: ["443:443", "8883:8883"]`); the DNS rewrite then points to the server's address.

Without Docker: `pip install .` and run `tin-foil-hat` with the same environment variables (it needs `openssl` for the certificate and permission to listen on port 443).

**Image tags.** `latest` and the version numbers (`0.2.0`, `0.2`) are the releases: use one of these. `edge` follows the development branch and `pr-<number>` is a pull request under test: they are for trying new things and may break.

### 3. Point the cloud host names to Tin-foil Hat

The floor washer in Europe uses:

| Host | Port | What |
|---|---|---|
| `jmq2-ngiot-eu.dc.robotww.ecouser.net` | 8883 | MQTT |
| `qas-gl-de-api.tineco.com` | 443 | firmware check |

Other regions use other names: see [Finding the host names](#finding-the-host-names). In the examples, `192.168.1.240` is Tin-foil Hat and `192.168.1.50` is the floor washer.

**AdGuard Home** (Filters → Custom filtering rules), only for the floor washer:

```
||jmq2-ngiot-eu.dc.robotww.ecouser.net^$dnsrewrite=192.168.1.240,client=192.168.1.50
||qas-gl-de-api.tineco.com^$dnsrewrite=192.168.1.240,client=192.168.1.50
```

**Pi-hole** (Settings → Local DNS → DNS Records): add both names with Tin-foil Hat's address. This applies to every device in your home, which is fine unless you also own an Ecovacs robot (`ecouser.net` is the Ecovacs cloud): in that case use a DNS server that can rewrite per client.

**dnsmasq / OpenWrt**: `address=/jmq2-ngiot-eu.dc.robotww.ecouser.net/192.168.1.240` and the same for the other name (same caveat as Pi-hole).

If you have a second DNS server for redundancy, add the rules there too, or the floor washer will go back to the real cloud whenever the first one is down.

### 4. Block the floor washer from the internet (recommended)

Add a rule to your router or firewall that drops all traffic from the floor washer's address to the internet. Tin-foil Hat is on your LAN, so it keeps working. This makes sure the floor washer never reaches the real cloud (for example if it uses a hard-coded DNS server, or your DNS server is down) and never downloads a firmware update, which might one day start checking certificates.

### 5. Make the floor washer reconnect

The floor washer keeps its connection to the real cloud open and only looks up the address again when it reconnects. Switch it off and on, or put it on the base and wait for it to wake up. In the log:

```
INFO Floor washer connected from 192.168.1.50
INFO HTTPS request: GET /…/getWifiBin?… HTTP/1.1
```

In Home Assistant the entities fill in within a second or two. Try changing the voice volume: the floor washer confirms in under a second.

### Finding the host names

If your floor washer uses different servers, your DNS server's query log tells you which: filter it by the floor washer's address and look at what it asks for when it wakes up. The MQTT one contains `ngiot` and `ecouser.net`; the HTTPS one is a `tineco.com` name. Please [open an issue](../../issues/new/choose) with them so they can be added here.

## Entities in Home Assistant

All under the device "Tineco floor washer". The entity ids start with `tineco_` (change it with `TFH_TOPIC_PREFIX`).

| Entity | What |
|---|---|
| `sensor.tineco_status` | Off, Docked, Cleaning, Paused, Self-cleaning, Unknown. Attributes: raw state `wm`, alert codes `e1` `e2` `e3`, `self_clean_phase` |
| `sensor.tineco_battery` | Battery, % |
| `binary_sensor.tineco_charging` | On while charging on the base |
| `binary_sensor.tineco_dirty_water_full` | The dirty water tank is full (the machine stops) |
| `binary_sensor.tineco_clean_water_low` | Clean water low or empty (only a warning: the machine keeps going) |
| `sensor.tineco_self_clean_progress` | Self-clean progress, %, 0 when not self-cleaning |
| `sensor.tineco_mode` | Mode selected on the handle: Auto, Max, Suction, Custom |
| `binary_sensor.tineco_connected` | The floor washer is connected to Tin-foil Hat |

Cleaning history, from what the floor washer reports at the end of every session:

| Entity | What |
|---|---|
| `sensor.tineco_last_cleaning` | When the last cleaning ended. Attributes: `start`, `end`, `duration` (s), `battery_start`, `battery_end`, seconds in each mode (`modes`), fields not yet understood (`other`) |
| `sensor.tineco_last_cleaning_duration` | How long it lasted, minutes |
| `sensor.tineco_last_self_clean` | When the last self-clean ended, with the same attributes |
| `binary_sensor.tineco_self_clean_recommended` | On when the floor washer, back on the base after cleaning, recommends a self-clean; off when one starts |
| `sensor.tineco_cleanings` | Cleaning sessions since the machine was new |
| `sensor.tineco_self_cleans` | Self-cleans since the machine was new |
| `sensor.tineco_cleaning_time` | Total cleaning time, minutes (self-cleans excluded; Home Assistant can show it in hours from the entity settings). Attributes: the other totals |
| `event.tineco_session` | Fires at the end of every session: event type `cleaning` or `self_clean`, with the same data as the attributes above |

The history is kept in `history.json` in the data directory, so it survives restarts. The floor washer sends it only when a session ends: right after installing, these entities stay unknown until the first cleaning. Short sessions count too: switching the machine on in your hand for a few seconds is a cleaning of a few seconds.

Settings (selects, in the device's Configuration section):

| Entity | Options |
|---|---|
| `select.tineco_voice_volume` | Mute, Low, Medium, High |
| `select.tineco_cleaning_method` | Clean water, Solution |
| `select.tineco_max_power` | 90 W, 120 W, 150 W |
| `select.tineco_suction_power` | 90 W, 120 W, 150 W |
| `select.tineco_custom_power` | 90 W, 120 W, 150 W |
| `select.tineco_custom_water` | Spray, Wet, Medium, Rinse |

States and options are shown in English. With `TFH_LANGUAGE=it` names, states and options are in Italian ("In base", "Muto"…); the entity ids stay the same, but automations that compare states must use the words of the chosen language. Adding a language is one block of text in [`tinfoilhat/i18n.py`](tinfoilhat/i18n.py): pull requests welcome.

A few things worth knowing:

- "Off" also means the machine is lifted off the base while switched off. When it is switched on in your hand, it is "Cleaning"; standing upright or with a full dirty tank, it is "Paused".
- "Self-cleaning" includes the drying phase at the end.
- When the floor washer stops answering for a few minutes (it lost the Wi-Fi, or it is switched off), `connected` goes off. The last state stays.
- The entities are unavailable when Tin-foil Hat itself is not running.
- If the Custom mode does not exist (it is created in the app), changing one of its settings creates it, with 90 W and Rinse for the other value.

## Configuration

Everything is set with environment variables.

| Variable | Default | |
|---|---|---|
| `TFH_MQTT_HOST` | `localhost` | MQTT broker |
| `TFH_MQTT_PORT` | `1883` | |
| `TFH_MQTT_USERNAME` | | |
| `TFH_MQTT_PASSWORD` | | Or, better: |
| `TFH_MQTT_PASSWORD_FILE` | | File containing the password |
| `TFH_DISCOVERY_PREFIX` | `homeassistant` | Home Assistant's MQTT discovery prefix |
| `TFH_TOPIC_PREFIX` | `tineco` | Prefix of the MQTT topics, unique ids and entity ids |
| `TFH_LANGUAGE` | `en` | Language of entity names, states and options: `en` or `it` |
| `TFH_DEVICE_NAME` | `Tineco floor washer` | Device name in Home Assistant (default in the chosen language) |
| `TFH_DEVICE_MODEL` | `Floor One S7 Stretch` | Model shown in Home Assistant |
| `TFH_DATA_DIR` | `/data` | Certificate, cleaning history and log |
| `TFH_LOG_LEVEL` | `INFO` | `DEBUG` logs every message to and from the floor washer |
| `TFH_LOG_FILE` | `true` | Also write `tin-foil-hat.log` in the data directory |
| `TFH_LOG_MAX_MB` / `TFH_LOG_BACKUPS` | `5` / `3` | Log rotation |
| `TFH_COMMAND_FILE` | | For experiments: a file where each line `<command> <json>` is sent to the floor washer, e.g. `gci {}` |
| `TFH_PROXY` | `false` | [Proxy mode](#proxy-mode): pass everything on to the real cloud |
| `TFH_PROXY_CAPTURE` / `TFH_PROXY_CAPTURE_MAX_MB` | `false` / `20` | Proxy mode: write every message to `proxy.jsonl` (cloud tokens removed), and when to rotate it |
| `TFH_DEVICE_PORT` / `TFH_HTTPS_PORT` | `8883` / `443` | Only for testing: the floor washer always uses 8883 and 443 |

The certificate is created on first start (`cert.pem` and `key.pem` in the data directory, valid for 10 years). You can use your own: the floor washer does not check it.

MQTT topics, if you want to use them directly: `tineco/state` (JSON, retained), `tineco/connected` (`online`/`offline`), `tineco/bridge` (Tin-foil Hat's availability), `tineco/command/<setting>` (an option, e.g. `tineco/command/voice_volume` ← `Mute`).

## Example: "empty the dirty water" reminder

Leaving dirty water in the tank makes it smell. This reminds you (states in English, the default) when the machine goes back on the base and no self-clean starts within a minute, and when a self-clean ends:

```yaml
automation:
  - alias: Floor washer - empty the dirty water
    triggers:
      - trigger: state
        entity_id: sensor.tineco_status
        from: Self-cleaning
        to: Docked
        for: "00:00:30"
      - trigger: state
        entity_id: sensor.tineco_status
        from: [Cleaning, Paused, "Off"]
        to: Docked
        for: "00:01:00"
    actions:
      - action: notify.notify
        data:
          message: Empty the floor washer's dirty water tank.
```

## Logs and troubleshooting

`docker compose logs -f`, or `tin-foil-hat.log` in the data directory. At the default level you see connections, settings sent from Home Assistant and errors. With `TFH_LOG_LEVEL=DEBUG` you also see every message, which is how you learn what a new field means. The debug log contains your device id: replace it before sharing.

- **The floor washer never connects.** Check that it uses your DNS server and that the rewrite works: the DNS query log should show the host names answered with Tin-foil Hat's address. Then switch it off and on: it only looks up the address when it reconnects. Make sure ports 8883 and 443 are reachable on that address from your LAN.
- **The entities stay unavailable.** Tin-foil Hat is not connected to the MQTT broker: check the log for "Connected to MQTT broker", the address and the credentials.
- **The entities exist but are "Unknown".** The floor washer is not connected (see `binary_sensor.tineco_connected`), or it is asleep: wake it up.
- **A setting does not change.** The floor washer must be connected. In the debug log you should see the command go out and the new state come back within a second.

## Security

- The floor washer does not check the server's certificate. That is what makes this project possible, and it also means anyone who controls your DNS could do the same. Blocking it from the internet limits the damage to your LAN.
- Tin-foil Hat accepts any MQTT login from the floor washer and never stores the username or password the floor washer sends. Anyone on your LAN can connect to port 8883: keep it inside your network.
- Tin-foil Hat never connects to the internet, unless you turn on [proxy mode](#proxy-mode). Without firmware updates, the floor washer stays on its current firmware.

## Proxy mode

For comparing what Tin-foil Hat does with what the real cloud does (this is how the protocol was worked out). With `TFH_PROXY=true` the floor washer still connects to Tin-foil Hat, but everything is passed on, unchanged, to the real Tineco cloud and back: the app keeps working, and Home Assistant still gets the state, the cleaning history and the settings. Tin-foil Hat no longer answers the floor washer itself, no firmware check is faked, and the container needs internet access (the floor washer stays blocked from it).

With `TFH_PROXY_CAPTURE=true` every message is also written to `proxy.jsonl` in the data directory, one JSON line each, readable only by its owner. The MQTT user name and password and the cloud's `IDToken` are never written, but the file still holds your device id and what the floor washer does: do not share it as it is. Settings sent from Home Assistant reach the floor washer as well, and the cloud sees the answers.

It is off by default, and it is a debugging tool, not the way to run Tin-foil Hat: the point of the project is not to depend on the cloud.

## Going back to the cloud

Remove the DNS rewrites and the firewall rule, stop Tin-foil Hat and switch the floor washer off and on. It reconnects to the Tineco cloud and the app works again; your account and settings are still there.

## Other models

The protocol is documented in [PROTOCOL.md](PROTOCOL.md). Other Tineco floor washers with Wi-Fi most likely use the same scheme, maybe with different fields or a different device class (`jnc954/NYBX` on the S7 Stretch). If you try one, run with `TFH_LOG_LEVEL=DEBUG` through a cleaning and a self-clean and [open an issue](../../issues/new/choose) with the log (device id replaced). What works, what does not and what the unknown fields are is exactly what is needed to add it.

## Contributing

How to run the tests, build the image yourself and open a pull request: see [CONTRIBUTING.md](CONTRIBUTING.md).

## License

[GPL-3.0-or-later](LICENSE).
