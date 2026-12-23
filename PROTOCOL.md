# The Tineco floor washer protocol

What a Floor One S7 Stretch (model CL2376P, device class `jnc954/NYBX`) says to the cloud and what it accepts, as observed by relaying its traffic to the real cloud and later by replacing the cloud. Firmware `CL2376P_MainLed_HC32F448ROM104_4.0.0.3`, Wi-Fi module `COMM_WIFI_ESPC2_0.0.1.1`.

Field meanings marked *(?)* are guesses.

## Connections

- **MQTT 3.1.1 over TLS 1.2** to `jmq2-ngiot-eu.dc.robotww.ecouser.net:8883` (Europe). The certificate is not checked.
- **HTTPS** to `qas-gl-de-api.tineco.com:443`, for the firmware update check. The certificate is not checked.

This is the Ecovacs IoT platform (the same as Ecovacs robots), so the topic scheme is the one known from [Bumper](https://github.com/bmartin5692/bumper) and the Ecovacs integrations.

## MQTT session

1. `CONNECT` with client id `<did>@jnc954/NYBX` (`<did>` is a UUID), a username and a password, keepalive 120. The floor washer sends `PINGREQ` every 60 seconds.
2. `SUBSCRIBE` to `iot/p2p/+/+/+/+/<did>/jnc954/NYBX/+/+/+`.
3. It publishes `atr/WifiVer` (`{"ver":"COMM_WIFI_ESPC2_0.0.1.1"}`) and `atr/wps`, the list of components (`{"bwt":3,"imu":1,"bms_up":1,"vacuum_up":1,"brush_up":1,"pump_up":1,"sensor_up":1,"heatbase_up":1,"gyroscope_up":1}`).
4. The cloud sends `SetTime` and, 30 seconds later, `IDToken`. `IDToken` is not needed. After `SetTime` the floor washer checks for firmware updates over HTTPS (`getWifiBin`, `getDeviceFile`). Without `SetTime`, state and commands work anyway.

## Topics

| Direction | Topic |
|---|---|
| Device → cloud, spontaneous | `iot/atr/<name>/<did>/jnc954/NYBX/j` |
| Cloud → device, request | `iot/p2p/<cmd>/<sender>/<did>/jnc954/NYBX/q/<request id>/j` |
| Device → cloud, reply | `iot/p2p/<cmd>/<did>/jnc954/NYBX/<sender>/p/<request id>/j` |

`<sender>` is three segments, `<id>/<class>/<resource>` (the cloud uses an app's identity); the floor washer just swaps sender and receiver in the reply. `<request id>` is any short string. Payloads are JSON; requests without parameters send `{}`.

## State: `cft`, `gci`, `cfp`

`atr/cft` is published on every change and carries the same fields as the reply to `gci` (get the full state). The reply to `cfp` carries a shorter set.

```json
{"selfclean_mode":3,"selfclean_process":1,"selfclean_progress":100,"selfclean_duration":214,"dry_duration":300,
 "selectmode":0,"cleanway":1,"wp":238,"wm":2,"dv":0,"bp":240,"msr":0,"vl":1,"vs":4,"e1":0,"e2":0,"e3":0}
```

| Field | Meaning |
|---|---|
| `wm` | Work mode: 1 off (or lifted while off), 2 on the base, 3 cleaning, 8 self-cleaning (drying included), 10 paused (standing upright, or dirty tank full) |
| `bp` | Battery %. 240 = charging finished, resting on the base; it goes back to 100 when lifted |
| `selectmode` | Mode chosen with the button: 0 Auto, 3 Max, 4 Suction, 6 Custom |
| `cleanway` | 0 clean water, 1 cleaning solution |
| `vl` | Voice volume: 1 low, 2 medium (accepted, not in the app), 3 high. `msr` 1 = muted |
| `e1`, `e2`, `e3` | Alerts, bit fields. `e2`: 256 dirty water tank full (the machine stops), 64 clean water low (only a warning, intermittent when low, steady when empty; also briefly at the start of each cleaning), 2 seen on the base after a self-clean *(?)* |
| `selfclean_progress` | 0-100 over the whole self-clean |
| `selfclean_process` | Self-clean phase: 6 soaking the roller, 7 cleaning the roller, 8 cleaning the pipe, 10 deep cleaning, 16 drying, 1 finished |
| `selfclean_duration`, `dry_duration` | Seconds: about 214 of washing, 300 of drying |
| `selfclean_mode` | Always 3 so far *(?)* |
| `dv` | Dirt detected: 0-61 while cleaning, bursts of 80 during the self-clean |
| `wp` | 238, 239 when clean water is low *(?)* |
| `vs` | Always 4 *(?)* |

During drying the floor washer sends no `cft` at all: `wm` stays 8 until it switches to 2 about 300 seconds later.

## Commands

| Command | Payload | Effect |
|---|---|---|
| `cfp` | `{"cleanway":0}` / `{"cleanway":1}` | Clean water / cleaning solution |
| `cfp` | `{"vl":1,"ms":0}` (1-3) | Voice volume, also leaves mute |
| `cfp` | `{"ms":1}` | Mute |
| `QueryMode` | `{}` | Saved modes: `{"cfg":[{"md":0},{"md":3,"vm":2,"wm":3},{"md":4,"vm":2,"wm":0},{"md":6,"vm":0,"wm":3,"em":0}]}` |
| `UpdateMode` | `{"md":3,"vm":1}` | Change a mode. Reply `{"ret":"ok"}`, no `cft`: read it back with `QueryMode` |
| `DeleteMode` | `{"md":6}` | Delete the custom mode |
| `SetTime` | `{"ts":<ms>,"tsInSec":<s>}` | Set the clock |
| `gci` | `{}` | Full state |
| `gav` | `{}` | Firmware versions |
| `gcf` | `{}` | `{"VoiceList":[34,36,35,38,37,0,0,0]}` *(?)* |

Modes (`md`): 0 Auto (no parameters), 3 Max (`wm` fixed at 3), 4 Suction, 6 Custom. `vm` is the power: 0 = 90 W, 1 = 120 W, 2 = 150 W. `wm` here is the water level: 0 spray, 1 wet, 2 medium, 3 rinse. The custom mode is created by sending power and water together (`{"md":6,"vm":0,"wm":3}`); its `em` is unknown. The mode names shown in the app live only in the cloud.

There is no command to start or stop cleaning or self-cleaning: self-cleaning starts from the button on the base. Changing the mode with the button on the handle is local: no message arrives from the cloud.

## Events

| Topic | Payload | When |
|---|---|---|
| `atr/SelfcleanRemind` | `{"sr":1}` / `{"sr":0}` | On the base after cleaning, a self-clean is recommended / the self-clean started |
| `atr/MuteStateSet` | `{"mss":1}` | The machine muted itself (`msr` 1, `vl` 0) |
| `atr/LogAdd` | e.g. `{"e2":64}` | An alert |
| `atr/ChargeStop` | `bp`, `cd`, voltages… | Charging finished, or a self-clean started |
| `atr/dc1m` | `{"dctx":"F3","dmx":"0"}` | Every minute of cleaning: session number and minutes, in hexadecimal |
| `atr/IotInf`, `atr/dcs1`, `atr/dcs2` | see below | End of a cleaning session |

`dcs2` summarises the session, sent when it ends (after a cleaning and after a self-clean). Strings are hexadecimal, numbers are plain:

| Field | What |
|---|---|
| `dsx` | Session length, seconds |
| `ssx` | Self-clean seconds: equal to `dsx` for a self-clean, 0 for a cleaning |
| `m0dx` `m3dx` `m4dx` `m6dx` | Seconds in Auto, Max, Suction, Custom |
| `bpst`, `bp` | Battery at the start and at the end, % |
| `l0dx` `l1dx` `sdsx` `hdsx` `wl0dx` `wl1dx` `lft` `rlm` `rrm` `btst` | *(?)* |

`dcs1` has the running totals since the machine was new, sent just before `dcs2`:

| Field | What |
|---|---|
| `dctx` | Cleaning sessions (also in `dc1m`) |
| `sctx` | Self-cleans |
| `dstx` | Seconds of every session, self-cleans included |
| `sstx` | Seconds of self-cleaning |
| `sdstx` `hdstx` | *(?)* |

Example, a 3-minute cleaning: `dsx` `AF` (175 s), all in Auto (`m0dx` `AF`), battery 100 → 95; `dctx` from `F1` to `F2` and `dstx` up by 175. The self-clean after it: `ssx` = `dsx` = `20A` (522 s), `sctx` from `43` to `44`, `sstx` and `dstx` up by about 522.

## Telemetry: `atr/Upload`

About every 6 seconds while the machine is awake (it stops while resting after charging). `tp` says what it is, `prm` is a list of samples:

| `tp` | What |
|---|---|
| 10201 | Battery: `p` %, `v` mV, `cv` the 7 cells in mV, `c` current, `t` temperature, `chv` charger, `rc` mAh |
| 10101 | Suction motor: `rpm` |
| 10102 | *(?)* `s`, `c`, `maxc` |
| 10301 | Brush roller: `rpm` (about 4300) |
| 10501 | *(?)* `w` (probably the dirty tank sensor), `f`, `dd`, `da` |
| 10502 | Accelerometer: `x` `y` `z`, `r`, `p`, `gs`, `e`. When it works `e` is 0 and `gs` 2; when it gets stuck (`e` 1, `gs` 3) the machine no longer pauses when stood upright, and leaving it switched off and unplugged for a long while fixes it |
| 20101 | Base, during the self-clean: heating and fan *(?)* |

## HTTPS

Every request gets the same answer, which the cloud sends when there is no update:

```
HTTP/1.1 200
Content-Type: application/json;charset=utf-8

{"code":"0000","msg":"操作成功","time":<ms>,"data":null,"success":true}
```

("操作成功" means "operation succeeded".) The requests carry signed parameters (`authSign`, `authAppkey`), which Tin-foil Hat does not log.
