# Firmware and pin map

> **TL;DR** (summary checked 2026-12-17): one PlatformIO codebase with a serial menu (type `help`). The default build is for the breadboard DevKitC; `pio run -e handheld` builds for the handheld PCB. Pins for both are in [`include/pins.h`](../include/pins.h).

One PlatformIO codebase runs on **two hardware targets**. Which one you get depends on the build environment you pick.

| Target | Build env | What it is | Status |
|---|---|---|---|
| **Breadboard** | `esp32dev` (default) | An ESP32-DevKitC wired to an IR receiver, an IR LED and an nRF24 module. This is where the reverse engineering was done and where the firmware is tested. | Working |
| **Handheld PCB, rev 1** | `handheld` | The custom remote board (ESP32-WROOM-32E, keys, A/B slider, indicator LED, no IR receiver). | Runs on boards 1, 2 and 3 (2026-11-25, 2026-12-08, 2026-12-17): flashes over its own USB; serial menu, keys, A/B slider, radio, IR LEDs and indicator work, and the board's own keys move shades by group and by point-and-press. Deep sleep works on boards 1 and 2 on USB (2026-12-16, 2026-12-17); board 1 runs on its cell (2026-12-16). Sleep current not yet measured ([BRINGUP.md](BRINGUP.md)) |

**What this firmware is today.** It is a serial-menu toolkit (type `help` in the monitor): IR capture and replay, nRF24 self-test, scan and sniff, and commands that drive shades directly (`send`, `grp`, `pair`). It is not yet the finished handheld firmware. The remote's key logic (group window, red/green arrows, setup mode, the 5 s cap, debouncing) is written and host-tested in [`lib/hdcore/src/handheld.h`](../lib/hdcore/src/handheld.h) (fw 0.9.11), and the breadboard's laptop keys 1–4 and arrows run through it. Since fw 0.9.14 the PCB's own keys and A/B slider do too ([`keypad.h`](../lib/hdcore/src/keypad.h)); they're ignored while `ir`, `sniff` or `scan` runs, and the setup mode's green blink has been seen: pressing SETUP on board 3 started it (John, 2026-12-17). Pairing through the keys hasn't been tried. Deep sleep is written (fw 0.9.16, `sleep` command, [`sleep_policy.h`](../lib/hdcore/src/sleep_policy.h)) and works on board 1 on USB power (John, 2026-12-16: every key wakes it, the waking press moves a shade, it sleeps after about 2 s idle); the sleep current is not yet measured. Still to write: the LED's PWM patterns and low-battery handling.

**How the targets are switched.** The `handheld` environment sets a compile-time flag, `-DHD_BOARD_HANDHELD`. Two headers then select what differs:

- [`include/pins.h`](../include/pins.h) holds each target's pin map (it is the only place GPIO numbers are defined) and what the board can have (`HAS_IR_RX`, …). Commands check these: on the handheld, `ir` prints a message instead of touching pins, and `btn` and `led` cover its keys, slider, battery sense and indicator.
- [`include/hw_config.h`](../include/hw_config.h) records what is actually wired on a given bench (`HW_NRF24`, `HW_IR_LOOPBACK`, `HW_BUTTONS`, …). The on-device tests read it and report anything not wired as IGNORED rather than failed. Keep it in sync with your wiring.

```
pio run -t upload         # breadboard
pio run -e handheld       # handheld PCB profile
```

The protocol logic ([`lib/hdcore/`](../lib/hdcore/)) is hardware-independent, shared by both targets and tested on the host. See [TESTING.md](../TESTING.md) for the test tiers and the [README](../README.md) for the project overview.

The pin map below is the **breadboard's**. The handheld's is in [HARDWARE.md](HARDWARE.md#pin-map-esp32-wroom-32e).

## Pin map

| Function | GPIO | Notes |
|---|---|---|
| IR receive (TSOP OUT) | 14 | TSOP VS via 100 Ω, 100 nF decoupling |
| IR transmit (NPN base) | 4 | via 1 kΩ; LED + 33 Ω from 5 V |
| Button UP | 32 | active-high, 10 kΩ pull-down, RTC wake |
| Button DOWN | 33 | active-high, 10 kΩ pull-down, RTC wake |
| nRF24 SCK / MISO / MOSI | 18 / 19 / 23 | VSPI |
| nRF24 CSN | 5 | |
| nRF24 CE | 17 | |
| nRF24 IRQ (optional) | 16 | |

This is the breadboard (DevKitC). The handheld PCB uses a different map for the keys, slider, battery sense and LEDs: see [HARDWARE.md, Pin map](HARDWARE.md#pin-map-esp32-wroom-32e) and `include/pins.h` (`HD_BOARD_HANDHELD`, env `handheld`).

Buttons are active-high so the original ESP32 can wake from deep sleep with `ext1` / `ESP_EXT1_WAKEUP_ANY_HIGH`.

## Firmware

PlatformIO + Arduino framework. Libraries: [IRremoteESP8266](https://github.com/crankyoldgit/IRremoteESP8266) 2.8.6 and [RF24](https://github.com/nRF24/RF24) 1.4.11 on `espressif32@6.9.0`.

```
pio run -t upload         # breadboard (esp32dev)
pio device monitor        # 115200 baud
pio run -e handheld       # handheld PCB profile (runs on rev 1 boards 1 and 2)
```

The firmware version is shown at boot and in `help`. Type `help` in the monitor. Sending any line stops a running capture, scan or sniff, except a `#` comment.

| Command | What it does |
|---|---|
| `ir [quiet]` | Capture IR; print the decoded HD frame summary (code, frames, duration) plus the raw `uint16_t rawData[]` (`quiet`: summary only) |
| `send <up\|down\|bbbb> [ms]` | Repeat `seq` steps (RF wake, then HD frames at 40 kHz) for `ms` (default 1000). With `wake off`, IR alone. `up`/`down` are channel A; use `1001`/`1010` for B. Max 5000 ms, either direction |
| Up / Down arrow keys | The handheld's arrows, at the prompt or during capture (fw 0.9.13): each press runs through the handheld key logic and the transmit scheduler (`lib/hdcore/src/tx_scheduler.h`), in short steps, as the handheld firmware will. Red mode: RF wake on one channel, then the IR code (channel A), rotating ch 33/52/71, with the `seq` timings. Inside a group window (below): the group command (`ID 20 GG A1/A2`, at least 300 ms) and then the 330 ms release tail. A press is a 300 ms tap, or with `hold on` lasts while the key repeats; either way it stops at 5 s. Each press prints a summary (steps, packets, hold time, worst step overrun). Checked on the shades 2026-11-22 (John): group 2 and 4 taps, up and down, moved the shades every time; each sent A1/A2 for 300 ms and a 340 ms tail (the last 20 ms chunk rounds up), about 2,070 packets, with steps overrunning by 1 ms at most. Red mode and `hold on` through the scheduler aren't checked on a shade yet. `seq off` gives the old pattern in red mode (one 450 ms wake, then a 500 ms IR burst) |
| 1–4 on an empty line | Group key 1–4, as on the handheld (fw 0.9.11): sends nothing, opens the green window (10 s from fw 0.9.12, decided 2026-11-21 by John; the original remote's is about 6.5 s). Pressing a group key again restarts it, and a different group key takes over with a fresh 10 s. Arrow keys pressed in the window send the group command; a message says when the window closes. Digits typed inside a command (`grp 2 up`, `id 1234`) are unaffected. Uses the handheld logic in `lib/hdcore/src/handheld.h` |
| `seq [on\|off\|rf\|gap\|ir <ms>]` | Arrow-key pattern. `on` (default, experimental): RF on ch 33, IR, RF on ch 52, IR, RF on ch 71, IR, with `rf` ms of wake per channel (default 50), a `gap` before each IR (0) and `ir` ms per IR step (50, three frames). `off`: one 450 ms wake on all channels, then one 500 ms IR burst |
| `hold [on\|off\|first <ms>]` | `on`: an arrow press lasts as long as the keyboard repeats the key (a terminal sends no key-up, so the release is when the repeats stop), and the hold time is printed. `first` is the release timeout before the keyboard's first repeat (default 700 ms). `off` (default): each press is a 300 ms tap. Either arrow stops at 5000 ms |
| `id [hex\|new]` | Show the remote ID used in wake, group and setup frames; set it (e.g. an original remote's, from a sniff); or `new` for a fresh random one. Saved in the ESP32's flash, not in the source. A unit with none generates a random one at boot |
| `grp <1-4\|all> <up\|down> [ms]` | RF group command, as in green mode: `ID 20 <group> A1/A2` for `ms` (default 300, max 5000), then the `21`/`22` release tail for 330 ms, on ch 33/52/71. RF only, no aiming. DOWN works on the shades (2026-11-11); the DOWN codes come from spitcool's notes and haven't been sniffed by us |
| `pos <mask> <0-255> [ms50 ms32]` | **Experimental** (fw 0.9.7). Absolute-position frames as spitcool decoded them from the Platinum bridge: `ID 50 <mask> <pos>` for `ms50` (default 1490), then `ID 32 <mask> <pos>` for `ms32` (default 300), on ch 33/52/71, with the stored ID. `mask` is one hex byte (nonzero; the bridge's are one-hot, `01`–`40`), `pos` is decimal 0–255. Each phase max 2000 ms; `0` skips a phase. Works on our shades (2026-11-18): the mask is the handheld group byte, `01`–`08`, combinable; 0 and 255 are the two limits; the ID must be paired. See [RF_PROTOCOL.md](RF_PROTOCOL.md#absolute-position-experimental) |
| `bedtime` | Preset: `pos 08 255` (group 4), then `pos 02 255` (group 2), about 3.6 s in all (fw 0.9.8) |
| `waketime` | Preset: `pos 08 128` (group 4), `pos 02 40` (group 2), then `pos 05 255` (groups 1 and 3), about 5.4 s in all (fw 0.9.9) |
| `sunset` | Preset: `pos 01 100` (group 1), then `pos 04 50` (group 3), about 3.6 s in all |
| `pair <1-4\|all> <add\|remove>` | Group assignment under the stored ID: setup frames (`ID 30\|31 GROUP 80`) interleaved with OPEN / CLOSE IR, using the `seq` timings. Aim at one shade's eye from a few inches. Wake the shade first, or retry |
| `wake [ms\|on\|off]` | Send the RF wake (`ID 01 00 80` on ch 33/52/71) alone for `ms` (default 450), or turn the automatic wake before `send` / arrow keys on or off |
| `# <note>` | Comment for the serial log. Doesn't stop a running capture, scan or sniff |
| `play [slot\|last] [n] [gap_ms]` | Replay a capture at 40 kHz |
| `save <slot>` / `list` / `dump [slot]` | Keep up to 8 captures in RAM |
| `test [label]` | nRF24 self-test: register read-back per data rate → PASS/FAIL (needs 2 Mbps) |
| `info` | Print the nRF24 register details |
| `scan` | Carrier-detect sweep over channels 0–125 |
| `sniff` | Receive with the current settings. Prints one line per run of identical packets: count, payload, decoded fields, span and packet gaps |
| `hd` | Preset for the Platinum handheld (the default): ch 33, 2 Mbps, `E7E7E7`, CRC-16, 5 bytes. Use `ch 52` / `ch 71` for the other channels |
| `promisc aa\|55` | Fallback preset for address-less sniffing; turns the duplicate filter on |
| `ch`, `rate`, `aw`, `addr`, `crc`, `pl`, `filter`, `cfg` | Sniffer settings |
| `pa [min\|low\|high\|max]` | Transmit power for wake, `send`, arrow keys, `grp`, `pair`, `pos` and the presets. With no argument, shows the current level. On a genuine nRF24L01+ the levels are −18 / −12 / −6 / 0 dBm; clones such as the Si24R1 map the register bits differently (our modules may be clones). RAM only: `high` at boot, about what the original remote sends |
| `btn` | Show button state (breadboard: UP and DOWN; handheld PCB: all keys, the A/B slider and the battery voltage) |
| `led <r\|g\|both\|off>` | Drive the indicator LED (handheld PCB only) |
| `led swap [on\|off]` | Exchange red and green on this board, for a D501 soldered the wrong way round; kept in flash (handheld PCB only, fw 0.9.15) |
| `sleep [on\|off\|idle <ms>\|now]` | Deep sleep (handheld PCB only, fw 0.9.16; on board 1, sleeping, waking on every key and the waking press moving a shade observed by John, 2026-12-16). `on`: the board sleeps after `idle` ms with nothing to send or show (no arrow, tail, green window or setup mode, no key down, no command half typed); default 2000 ms, for now (decided 2026-12-16, John). `off` keeps it awake; it's the default on a new board during development, for cleaner debug output (decided 2026-12-16, John). Both are kept in flash. `now` sleeps at once, even when off. Any key wakes it, and that key acts as a press; serial input doesn't wake it |
| `pin <gpio> [ms]` | Logic probe: level, edge count and % low on a GPIO (default 3000 ms). Refuses the flash pins and the IR and nRF24 outputs |

Source layout:

```
include/pins.h        pin maps (breadboard default; handheld PCB with HD_BOARD_HANDHELD)
include/hw_config.h   what's present on each board (gates hardware tests)
src/main.cpp          serial menu / dispatch
src/ir_tools.*        IR capture, dump, replay
src/rf_tools.*        nRF24 self-test, scanner, sniffer, wake / group / setup frames
lib/hdcore/           hardware-independent logic (HD IR frame codec, Platinum RF payloads, parsing,
                      address order, dup filter, packet runs, arrow-key hold tracking,
                      handheld key logic and debouncing, transmit step scheduler)
test/                 Tier 1 host tests (test_native_*) and Tier 2 device tests (test_device_*)
```
