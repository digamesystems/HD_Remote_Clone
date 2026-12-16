# Testing

Tests are split into three tiers by what they need to run. That decides when they can block a deploy.

## Tier 1: host unit tests (no hardware)

```
pio test -e native
```

These run on the PC with Unity and the MSYS2 gcc compiler, and take seconds. They cover hardware-independent logic in [`lib/hdcore/`](lib/hdcore/src), which the firmware and the tests share.

| Suite | Covers |
|---|---|
| `test_native_parse` | serial command tokenizing, hex parsing, data-rate parsing, arrow-key escape-sequence parsing, hold tracking (taps, key repeats, release) |
| `test_native_rf` | nRF24 on-air ↔ register address byte order, sniffer duplicate filter, Platinum RF payload decoding, packet runs (counts, gaps, idle flush, `micros()` wrap) |
| `test_native_ir` | HD IR frame encode/decode: layout, period, round trip of all 16 codes, decoding of real captured frames (including phase-shifted and truncated ones) |
| `test_native_handheld` | handheld key logic (`handheld.h`): group bytes, the 10 s green window (restart, takeover by another group, expiry), red-mode arrows with the A/B channel, group commands with the minimum hold and release tail, the 5 s cap, setup mode (group, add/remove, timeout), LED states, idle, key debouncing; deep sleep (`sleep_policy.h`): the idle time, the wake mask, and the key that woke the chip acting as a press (`Keypad::wake`) |
| `test_native_tx` | transmit scheduler (`tx_scheduler.h`): wake / setup steps interleaved with IR and rotating ch 33/52/71, the gap and `wake off` options, group and tail chunks, restarts on a new command; driven by the handheld logic: hold until release, the 5 s cap, the group minimum hold and tail |

**Rule:** logic that can run without hardware goes in `lib/hdcore/`, with a Tier 1 test, rather than in `src/`. This includes protocol encoding, IR frame analysis and state machines.

## Tier 2: on-device tests (ESP32, extra hardware optional)

```
pio test -e esp32dev_test --upload-port COM11                         # all device suites
pio test -e esp32dev_test --upload-port COM11 -f test_device_ir       # one suite
```

These flash a **test firmware** to the board, run Unity on it and report over serial. Afterwards the board is left running the test firmware, so re-upload the app (`pio run -t upload`).

On the **handheld PCB**, use the `handheld_test` environment (PCB pin map, `HD_BOARD_HANDHELD`), and restore the app with `pio run -e handheld -t upload`:

```
pio test -e handheld_test --upload-port COMx
```

[`include/hw_config.h`](include/hw_config.h) declares what's present on each board (the breadboard section, or the handheld section when built with `HD_BOARD_HANDHELD`). On the PCB the IR loopback test is always ignored: it has no IR receiver.

- Hardware declared **absent**: the test is **IGNORED** and reported as *not verified*.
- Hardware declared **present**: the test **must pass**. A failure blocks deploy.

Update `hw_config.h` whenever the breadboard changes. We can add loopbacks or other diagnostic wiring to make hardware testable.

| Suite | Needs | Covers |
|---|---|---|
| `test_device_board` | board only | chip is the original ESP32 (D0WD), no PSRAM (so not WROVER), flash ≥ 4 MB |
| `test_device_rf` | `HW_NRF24` | `begin()`, `isChipConnected()`, 200× register read-back at 1 and 2 Mbps, Platinum RX config applies |
| `test_device_ir` | `HW_IR_LOOPBACK` | TSAL6200 → receiver round trip of a synthetic frame within ±max(200 µs, 25%); 10/10 reliability; HD UP/DOWN bursts decode correctly |

`test_device_rf` shows a module answers over SPI, not that its radio works. The radio checks are manual: `sniff` hearing an original remote (acceptance A4, group-mode sniff) and `grp` moving a paired shade. Planned: button and deep-sleep wake tests (`HW_BUTTONS`).

**Implementation note:** `pio test` defines `UNIT_TEST`, which switches IRremoteESP8266 into a host-stub mode. [`scripts/no_unit_test_define.py`](scripts/no_unit_test_define.py) strips that define for the ESP32 environments so device tests use the real library.

## Tier 3: manual acceptance (real shades, original remote)

These can't be automated. A feature is **done** once John confirms it and it's recorded below.

| # | Check | Result | Date |
|---|---|---|---|
| A1 | Capture IR from the original remote in red mode, every button | ✅ Format decoded; UP = 0101, DOWN = 0110 (log + analyzer); no other button sends IR (analyzer) | 2026-11-07 |
| A2 | Replay a captured IR code; target shade responds | ✅ With the original remote's RF present (remote aimed away): shade moves both ways and follows the clone when the two disagree. Clone alone: 0 of 20 (see docs/IR_PROTOCOL.md, Shade tests) | 2026-11-09 |
| A3 | RF scan shows the original remote's channels | ⏳ ch 33 confirmed by exact-match sniff (both remotes); 52 / 71 not checked; `scan` not run | 2026-11-11 |
| A4 | Sniffer decodes the original remote's group up/down/release packets | ⏳ group 1 UP held + release decoded from both remotes (docs/RF_PROTOCOL.md). DOWN not sniffed | 2026-11-11 |
| A6 | Clone RF group commands move the shades | ✅ `grp`: groups 1–4 independently and All, UP and DOWN, no original remote | 2026-11-11 |
| A7 | Clone pairs with a shade under its own ID | ✅ `pair 4 add` with a made-up ID: the shade jogged, then `grp 4` worked 5/5 up and 5/5 down (none before pairing). `pair 4 remove` (2026-11-15) jogged the shade, and `grp 4` under the made-up ID then got no response. With the working remote's ID, `grp 4` still worked, so only the clone's entry was removed | 2026-11-12; remove 2026-11-15 |
| A5 | RF-wake hypothesis: IR replay alone vs. with RF burst | ✅ Confirmed by two tests: clone IR alone 0/20, clone IR + remote RF works; remote's IR fails when a foil tube blocks its RF. RF captured 2026-11-11 (`ID 01 00 80`, docs/RF_PROTOCOL.md); our own wake + IR moves the shade with no original remote, reliably at ~1 ft (2026-11-11) | 2026-11-11 |

## Gate rules

Day-to-day development uses fast, ungated steps; the full gate runs on a release (`cpdt`). The shorthand commands are defined in [CLAUDE.md](CLAUDE.md).

| Step | Must pass |
|---|---|
| Deploy for a quick try (`d`) | `pio run` builds (no tests) |
| Commit (`c`) | `pio run` builds (no tests) |
| **Gated release (`cpdt`)** | build + **all** Tier 1 suites + Tier 2 suites for `board` and the areas changed (`-f test_device_<area>`), then commit, push and upload the app |
| Feature "done" | its Tier 3 row confirmed |

Ungated commits may reach GitHub between releases; `cpdt` is what certifies a build. If any required step fails: **halt**. No commit, push or deploy. Report the failure.

If Tier 2 tests are ignored because hardware is absent, the build may still be deployed, but the report must say plainly which areas were **not verified**.

## CI on GitHub

`.github/workflows/checks.yml` runs on every push and pull request: Tier 1, both firmware builds, `check_fp_overrides.py` and the advisory TL;DR check. It runs in full on docs-only pushes too. Left that way on 2026-11-27 (John): on a public repo it costs nothing and runs after the push.

**Proposed (Claude, 2026-11-27): a CI job for the case model.** CI doesn't check the enclosure. `assembly.py`'s fit checks and the mesh check in `export_case.py` run only when they're run by hand. That's how `0cb7c50` dropped the pilot holes from the top bosses and still passed CI; the export run before the `case-rev1` order found it. A job would install build123d and run the checks on pushes that touch `hardware/enclosure/**`. The board STEP (`out/hd_remote_board.step`) comes from KiCad and isn't committed, so the job would either skip the board-fit checks or need the STEP exported in CI or committed. Not built.