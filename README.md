# HD Platinum Remote Clone

| ![Assembled handheld: black shells, grey keys, two IR LEDs at the end](docs/images/enclosure/enclosure_finish.png) | ![Exploded view with both shells see-through, showing the PCB, keys and indicator](docs/images/enclosure/enclosure_exploded.png) |
|:---:|:---:|
| Assembled (CAD render) | Exploded (CAD render) |

![Handheld board rev 1, top side: ESP32 module in the middle, key switches at the right, two IR LEDs on the right-hand edge](docs/images/pcb/hd_remote_rev1_3d.png)

*The board inside, rev 1 (KiCad render). More in [hardware/](hardware/README.md).*

![First article: a rev 1 board in its printed case, powered over USB. Grey keys on a black shell, with the indicator and two IR LEDs at the end](docs/images/first_article.jpg)

*First article: a rev 1 board in its 3D-printed case, on USB power (photo).*

A DIY replacement for the handheld remote used with Hunter Douglas **Platinum Technology** motorized shades (the 2013-era system, before PowerView). It's built on an ESP32 with an IR LED (plus an IR receiver on the breadboard version, for capturing the original remote) and an nRF24L01+ 2.4 GHz radio.

> Personal hobby project. Not affiliated with or endorsed by Hunter Douglas. "Hunter Douglas", "Platinum" and "PowerView" are their trademarks and are used here only to say what this works with.

**TL;DR** (summary checked 2026-12-18)

- **What it is:** a DIY replacement for the handheld remote of Hunter Douglas **Platinum Technology** shades (the 2013-era system, before PowerView), built on an ESP32 with an IR LED and an nRF24 2.4 GHz radio.
- **What it does:** everything the original remote does. It moves one shade by point-and-press (IR, with the RF wake a sleeping shade needs), moves groups by radio, and pairs with shades under its own remote ID, so no original remote is needed. It can also send absolute positions, which the original handheld can't.
- **Two forms:** a **breadboard** version you can build today and drive from a serial terminal ([BUILD.md](docs/BUILD.md)), and a **handheld** PCB in a 3D-printed case, now in bring-up.
- **The protocols are documented with their evidence:** [IR_PROTOCOL.md](docs/IR_PROTOCOL.md) and [RF_PROTOCOL.md](docs/RF_PROTOCOL.md) say what is confirmed and what is a hypothesis, and the raw captures are in [captures/](captures/README.md). The RF air settings come from [spitcool/hd-platinum-rf](https://github.com/spitcool/hd-platinum-rf).
- **Progress:** [Status](#status) below; firmware versions and their evidence are in [CHANGELOG.md](CHANGELOG.md).
- **Open:** firmware GPL-2.0-or-later, hardware CERN-OHL-S-2.0, docs CC-BY-SA-4.0.

## Goal

Replace a degraded original remote with a homemade one that can:

- **Point and press (IR, 40 kHz):** control a single shade by aiming at its sensor eye. This is the arrows' default mode (red LED).
- **Group control (RF, 2.4 GHz):** pressing a group key (1–4 or ALL) opens a short window in which the arrows control that group over RF (green LED), as on the original.
- Run on batteries, sleeping deeply between presses and waking on a button press.

The protocols aren't documented, so the first phase was reverse engineering. This repo's firmware is the toolkit for that: it captures, dumps and replays IR, tests, scans and sniffs nRF24, and drives shades on its own. The current phase is the handheld: a custom PCB and its firmware.

## Where things are

| Want to… | Go to |
|---|---|
| **Use it** | |
| **Build one and control your shades** | **[docs/BUILD.md](docs/BUILD.md)** (the breadboard version) |
| Wire the breadboard / nRF24 modules | [docs/WIRING.md](docs/WIRING.md) |
| Run the firmware, see the serial commands and pin map | [docs/FIRMWARE.md](docs/FIRMWARE.md) |
| Look up a word used here | [Words used here](#words-used-here), below |
| **Understand the protocols** | |
| Understand the IR codes | [docs/IR_PROTOCOL.md](docs/IR_PROTOCOL.md) |
| Understand the 2.4 GHz RF frames and pairing | [docs/RF_PROTOCOL.md](docs/RF_PROTOCOL.md) |
| See what is still unknown | [docs/RESEARCH.md](docs/RESEARCH.md) |
| Check the raw evidence | [captures/](captures/README.md) (serial logs, logic-analyzer files; remote IDs redacted) |
| Reuse the protocol code in other firmware | [lib/hdcore/](lib/hdcore/README.md) |
| **Build the handheld** (in bring-up: no build guide yet; these are the design files and records) | |
| The board's spec and pin map | [docs/HARDWARE.md](docs/HARDWARE.md) |
| The PCB (KiCad) and fab files | [hardware/](hardware/README.md) |
| The 3D-printed case | [hardware/enclosure/](hardware/enclosure/README.md) |
| Parts to buy | [docs/BOM.md](docs/BOM.md) |
| Bringing up a new board, stage by stage | [docs/BRINGUP.md](docs/BRINGUP.md) |
| **Project records** | |
| See what changed in each firmware version, and the evidence | [CHANGELOG.md](CHANGELOG.md) |
| Test a change | [TESTING.md](TESTING.md) |
| See ideas beyond the stock remote | [docs/FEATURE_IDEAS.md](docs/FEATURE_IDEAS.md) |
| What the prototypes cost | [docs/COSTS.md](docs/COSTS.md) |
| The checklist run before ordering a board | [docs/DESIGN_REVIEW.md](docs/DESIGN_REVIEW.md) |

## Contributing

Hardware-independent logic belongs in `lib/hdcore/` with a host unit test; hardware-touching code goes in `src/`. Read [TESTING.md](TESTING.md) first. `include/hw_config.h` records what hardware is present on each board (breadboard, or the handheld PCB with `-e handheld`). Docs say what is confirmed and what is hypothesis; please keep it that way.

Some files are specific to the maintainer's setup. [CLAUDE.md](CLAUDE.md) holds the working rules for the AI coding assistant used on this project (its shorthand commands, safety rules and where each topic is documented); you don't need it to build or use anything here. The helper scripts in `scripts/` are PowerShell for Windows, and `COM11` in the commands below is the maintainer's breadboard port: use your own (`pio device list`), or leave `--upload-port` out and let PlatformIO find it.

## Quick start

```
pio run -t upload         # breadboard (esp32dev)
pio device monitor        # 115200 baud, then type help
pio run -e handheld       # handheld PCB profile (runs on the rev 1 boards)
pio test -e native        # host unit tests, no hardware
```

Commands and pin map: [docs/FIRMWARE.md](docs/FIRMWARE.md).

## Status

| Part | State |
|---|---|
| IR protocol | ✅ decoded: 4-bit codes, channels A and B (2026-11-07 and 08). [IR_PROTOCOL.md](docs/IR_PROTOCOL.md) |
| RF protocol | ✅ air settings confirmed by sniffing both remotes (2026-11-11); wake, group, setup and position frames. [RF_PROTOCOL.md](docs/RF_PROTOCOL.md) |
| Breadboard clone | ✅ moves shades with no original remote: point-and-press with its own wake and group commands (2026-11-11), pairing under its own ID (2026-11-12), absolute position (experimental, 2026-11-18) |
| Handheld PCB, rev 1 | ⏳ five boards received 2026-11-25. On boards 1, 2 and 3 the board's own keys move shades by group and by point-and-press (2026-12-08, 2026-12-09, 2026-12-17). Boards 1 and 3 run on their cells (John, 2026-12-16 and 2026-12-18). Not yet measured: charging, battery and sleep current, IR LED current. [BRINGUP.md](docs/BRINGUP.md) |
| Handheld firmware | ⏳ the key logic is host-tested and runs on the PCB. Deep sleep (fw 0.9.16) sleeps and wakes on boards 1, 2 and 3 (John, 2026-12-16 to 2026-12-18); board 3 ran for well over a day on its cell with sleep on without running it down (John, 2026-12-18). Sleep current not yet measured. Not yet written: LED patterns, low-battery handling. [CHANGELOG.md](CHANGELOG.md) |
| Case | ⏳ five printed cases arrived 2026-12-07. The first A/B slider was fussy, so a saddle slider replaced it (adopted 2026-12-18, John): printed saddles work in boards 1, 2 and 3 (John, 2026-12-18). [enclosure README](hardware/enclosure/README.md) |
| nRF24 modules | ⏳ 4 of the 5 tested from a 10-pack pass `test` (in boards 1–3, and the breadboard now used for hd-shade-bridge); the one that failed was discarded (John, 2026-12-18); 5 untested |

## Next steps

1. **Finish bring-up on boards 1–3:** charging and battery current (stage 7), the board in its case (stage 8), and the IR LED current. Log in [BRINGUP.md](docs/BRINGUP.md).
2. **Handheld firmware:** the indicator's LED patterns and low-battery handling; the setup-mode blink is seen on board 3 (John, 2026-12-17), and pairing from the keys is still to try ([FIRMWARE.md](docs/FIRMWARE.md)).
3. **The A/B slider's slot:** try a slightly wider slot in the top shell, perhaps first by filing a spare shell (John's idea, 2026-12-18; [enclosure README](hardware/enclosure/README.md)).
4. **First user trial:** a non-developer in the household uses a finished handheld every day ([BRINGUP.md](docs/BRINGUP.md#after-bring-up-first-user-trial)).
5. **Open protocol questions:** how a channel-B shade treats group commands, the shade's receptive window after a wake, and the weak remote's extra tail ([RESEARCH.md](docs/RESEARCH.md)).

## Words used here

| Word | Meaning |
|---|---|
| **Platinum** | Hunter Douglas's 2013-era motorized-shade system, before PowerView. Its handheld remote talks to the shades by IR and by 2.4 GHz radio |
| **Original remote** | The Platinum handheld this project replaces (FCC ID UXURC4U2 here). "Working" and "weak" name our two, one of them degraded |
| **Clone** | This project's remote: the breadboard, or the handheld PCB |
| **Breadboard / handheld** | The two hardware targets. The breadboard (ESP32-DevKitC on jumpers) did the reverse engineering; the handheld is the custom PCB in a printed case. Build envs `esp32dev` and `handheld` |
| **Red mode / green mode** | The original remote's two ways to use the arrows, named after its indicator colour. Red: point-and-press, IR to the one shade it's aimed at. Green: a group command over RF, after a group key |
| **Point-and-press** | Red mode: aim at a shade's sensor eye and press an arrow. Moves only that shade |
| **Wake** | The RF frame (`ID 01 00 80`) a red-mode arrow sends alongside its IR. A sleeping shade ignores the IR without it ([RF_PROTOCOL.md](docs/RF_PROTOCOL.md)) |
| **Sleep** | After a few seconds idle, a shade often misses a short press: the first press of a session needs the wake to keep coming for about 1–2 s along with the IR ([RESEARCH.md](docs/RESEARCH.md)) |
| **Group** | One of four groups (1–4) a shade can be paired to; **All** addresses every group. One group command moves every shade in the group |
| **Group window** | The time after a group key in which the arrows send a group command (green). About 6.5 s on the original remote, 10 s on the clone; pressing a group key again restarts it |
| **Setup mode / pairing** | Adding a shade to a group or removing it: SETUP, a group key, then OPEN (add) or CLOSE (remove) aimed at the shade. Sends setup frames plus the normal IR. Not the Master Reset, which this project never uses |
| **Remote ID** | The two bytes that identify a remote. Shades obey group commands only from IDs paired to them; the wake isn't checked. Private: redacted as `xx xx` / `yy yy` |
| **Frame** | One 5-byte radio packet, `ID0 ID1 MODE GROUP ACTION`, sent repeatedly on channels 33, 52 and 71 in rotation. An IR frame is a header plus 4 bits |
| **Release tail** | The different frame a remote sends for a short time after a key is let go (for example `21` after `A1` in group mode) |
| **Channel A / B** | Two IR code sets, chosen with the remote's A/B slider; a shade is set to one of them. The slider also changes group frames' action byte, though channel-A shades obey both |
| **Position** | Experimental: an absolute target for a group's rail, 0 (bottom) to 255 (top), sent as `50` frames then `32` frames. From spitcool's decoding of the Platinum App Bridge; replayed by the clone (2026-11-18) |
| **Rail; top-down / bottom-up** | The one moving bar on our shades. A top-down shade's fabric hangs from the top of the window to the rail; a bottom-up shade's rises from the bottom to it. On bottom-up shades DOWN opens |
| **5 s cap** | No transmit lasts more than 5 s: holding OPEN 6 s at a fully open shade resets its limits |
| **nRF24** | The nRF24L01+ 2.4 GHz radio module, the same kind of radio as in the original remote. Ours may be Si24R1 clones |
| **Capture** | A recording kept as evidence in [captures/](captures/): serial logs and logic-analyzer files |

## How it works

- **IR (red mode):** a 4-bit code on a 40 kHz carrier, repeated every 17.19 ms while the key is held. It carries no shade address: the shade the remote is aimed at responds.
- **RF (green mode):** an nRF24 at 2 Mbps on channels 33, 52 and 71 in rotation, sending a static 5-byte payload, `ID0 ID1 MODE GROUP ACTION`, with no rolling code. Group commands are obeyed only from a remote ID paired to the shade; pairing sends setup frames together with the IR.
- **The two work together:** a red-mode press also sends an RF wake (`ID 01 00 80`), and a sleeping shade ignores the IR without it. That was our finding (2026-11-11), and it explains why learning remotes fail.

The RF air settings come from [spitcool/hd-platinum-rf](https://github.com/spitcool/hd-platinum-rf) and the [Arduino forum](https://forum.arduino.cc/t/nrf24l01-hack-on-hunter-douglas-shades/676940); our sniffs confirmed them. Details, evidence and open questions: [IR_PROTOCOL.md](docs/IR_PROTOCOL.md), [RF_PROTOCOL.md](docs/RF_PROTOCOL.md), [RESEARCH.md](docs/RESEARCH.md).

## Hardware

Two targets. The **breadboard** was used for the reverse engineering and is what the [pin map](docs/FIRMWARE.md#pin-map) describes:

- **MCU:** ESP32-DevKitC with ESP32-WROOM-32D (PlatformIO `esp32dev`)
- **IR receive:** TSOP38238 (38 kHz part, fine for a 40 kHz remote at close range)
- **IR transmit:** TSAL6200 LED driven by an NPN transistor (2N2222) at ~100 mA pulses
- **RF:** nRF24L01+ module with a PCB antenna, 3.3 V supply and a 10 µF cap at the module

The **handheld PCB** (rev 1, DRC-clean; ordered from JLCPCB 2026-11-17, received 2026-11-25, in [bring-up](docs/BRINGUP.md)) has an ESP32-WROOM-32E, two TSAL6200 IR LEDs on constant-current sinks, no IR receiver, the nRF24 module in a low-profile 2×4 socket (Samtec SLW-104-01-G-D, with the module's header pins trimmed), seven keys plus a recessed SETUP button and an A/B channel slider, a red/green indicator LED seen through a light pipe, a LiPo cell charged over USB-C, and a USB-serial bridge for flashing and debugging. It lives in a 3D-printed clamshell case. See [docs/HARDWARE.md](docs/HARDWARE.md) (spec), [hardware/README.md](hardware/README.md) (layout status), [docs/BOM.md](docs/BOM.md) and [hardware/enclosure/](hardware/enclosure/README.md).

Pin map and firmware commands: [docs/FIRMWARE.md](docs/FIRMWARE.md). The handheld PCB uses a different pin map: see [docs/HARDWARE.md](docs/HARDWARE.md#pin-map-esp32-wroom-32e) and `include/pins.h`.

## Testing

```
pio test -e native                          # host unit tests, no hardware
pio test -e esp32dev_test --upload-port COM11    # on-device tests
```

See [TESTING.md](TESTING.md) for the three test tiers and the gate a release must pass.

## License

Copyright © 2026 John Price.

| Part | License |
|---|---|
| Firmware and tools (`src/`, `lib/`, `include/`, `test/`, `hardware/tools/`) | GNU General Public License, version 2 or (at your option) any later version (`GPL-2.0-or-later`). See [LICENSE](LICENSE). |
| Hardware design (`hardware/hd_remote/` KiCad files, `hardware/enclosure/` enclosure models) | CERN Open Hardware Licence v2, strongly reciprocal (`CERN-OHL-S-2.0`). See [hardware/LICENSE](hardware/LICENSE). |
| Documentation, captures and images (`docs/`, `captures/`, the READMEs, and the root-level docs `CHANGELOG.md` and `TESTING.md`) | Creative Commons Attribution-ShareAlike 4.0 (`CC-BY-SA-4.0`). See [docs/LICENSE](docs/LICENSE). |

Source files carry an `SPDX-License-Identifier` line. Third-party libraries keep their own licenses: [RF24](https://github.com/nRF24/RF24) (GPL-2.0) and [IRremoteESP8266](https://github.com/crankyoldgit/IRremoteESP8266) (LGPL-2.1). RF protocol facts credited to [spitcool/hd-platinum-rf](https://github.com/spitcool/hd-platinum-rf) are cited, not copied.

## Related projects

Found through [spitcool's CREDITS.md](https://github.com/spitcool/hd-platinum-rf/blob/main/CREDITS.md), which records the wider lineage in detail. Links checked 2026-11-18.

**Companion project:** [hd-shade-bridge](https://github.com/digamesystems/hd-shade-bridge), by the same author: an ESP32 that serves a phone page on the home network for setting each group's position, with presets and daily schedules. It sends exactly what this firmware sends, and it's an experiment toward the bridge in [FEATURE_IDEAS.md](docs/FEATURE_IDEAS.md#web-interface-and-an-always-on-bridge).

**Have the Platinum App Bridge?** These control Platinum shades through the Bridge over your LAN (TCP port 522), with no radio hardware to build:

- [node-hunterdouglas](https://github.com/exPHAT/node-hunterdouglas): JavaScript client, the earliest of these
- [homebridge-hunterdouglas-platinum](https://github.com/schemers/homebridge-hunterdouglas-platinum): Apple HomeKit via Homebridge
- [aio-powerrise-api](https://pypi.org/project/aio-powerrise-api/): asynchronous Python client
- [smartthings-hunterdouglasplatinum](https://github.com/schwark/smartthings-hunterdouglasplatinum): SmartThings integration
- [Platinum Shade Vera plug-in](https://community.ezlo.com/t/hunter-douglas-platinum-bridge-app/187439?page=3): Vera/Ezlo forum thread

**RF research and tools:**

- [spitcool/hd-platinum-rf](https://github.com/spitcool/hd-platinum-rf): SDR-based protocol research and an ESP32 bridge; the source of our RF air settings
- [gr-nrf24-sniffer](https://github.com/kittennbfive/gr-nrf24-sniffer): GNU Radio nRF24 receiver for an SDR such as a HackRF; supports 2 Mbps and 3-byte addresses (its own docs call 3-byte addresses untested)
- [gr-nordic](https://github.com/BastilleResearch/gr-nordic): GNU Radio Nordic ShockBurst receiver/transmitter (built around 5-byte addresses)
- [NRF24_Sniffer](https://github.com/Yveaux/NRF24_Sniffer): promiscuous sniffing with an nRF24 module

**Other Platinum devices** (FCC IDs; descriptions from spitcool's notes): [UXURC4U](https://fccid.io/UXURC4U) handheld remote, [UXURC4U2](https://fccid.io/UXURC4U2) handheld remote (ours), [UXURC4U3](https://fccid.io/UXURC4U3) later handheld remote, [UXUWS4U](https://fccid.io/UXUWS4U) wall switch. Only the UXURC4U2 has been tested with this project.

**Not compatible:** Hunter Douglas says current PowerView remotes and accessories, such as the Pebble, use a different communication method from Platinum Technology products and can't control older shades ([FAQ](https://www.hunterdouglas.com/faqs/can-i-use-my-new-powerview-pebble-remote-to-operate-my-older-powerrise-shades)).

## References

- [NRF24L01+ hack on Hunter Douglas shades](https://forum.arduino.cc/t/nrf24l01-hack-on-hunter-douglas-shades/676940) (Arduino forum)
- [ESP8266 and NRF24L01+ Hunter Douglas Platinum Remote](https://forum.arduino.cc/t/esp8266-and-nrf24l01-hunter-douglas-platinum-remote/918887) (Arduino forum)
- [spitcool/hd-platinum-rf](https://github.com/spitcool/hd-platinum-rf): protocol research
- [Platinum Technology remote guide (PDF)](https://blindparts.com/wp-content/uploads/1970/01/Hunter-Douglas-Platinum-Technology-Remote-Control-Guide.pdf)
- [Bond forum: IR replay attempts / RF wake theory](https://forum.bondhome.io/t/hunterdouglas-powerrise-2-0-with-platinum-technology/3050)
- [AVS forum: automating PowerRise (2007)](https://www.avsforum.com/threads/automating-hunter-douglas-powerrise.852487/)
