# Changelog

Firmware versions, newest first. The version is `kFwVersion` in [src/main.cpp](src/main.cpp), printed at boot and in `help`; the last number goes up with each improvement to the bring-up firmware. Each entry says what changed and what it was checked with: "built, not yet tried" means nobody has run it on a board or a shade yet. The commit named in each heading holds the details. Rebuilt from the git history on 2026-12-11; terms are in the [README's glossary](README.md#words-used-here).

## 0.9.16 (2026-12-16, `17d03ae`)

- Deep sleep on the handheld PCB. With `sleep on` (kept in flash; off by default on a new board during development, for cleaner debug output: decided 2026-12-16, John) the board goes into deep sleep after 2 s with nothing to send or show (`sleep idle <ms>` changes it; 2 s for now, decided 2026-12-16, John). Before sleeping it turns the LED off, holds the IR drive low and powers the nRF24 down. Any of the eight keys wakes it (ext1). The key that woke it acts as a press, even a tap that's over before the firmware starts, and a wake skips the boot delay and help text. `sleep now` sleeps at once, for testing.
- New in `lib/hdcore`: `sleep_policy.h` (the idle timer and the wake-pin mask) and `Keypad::wake()`. New in `src/rf_tools`: `rf::powerDown()`.

Evidence: host tests 117/117, nine of them new (2026-12-16). On board 1 (John, 2026-12-16, USB power): `sleep now` put it to sleep, and each of the eight keys woke it; the A/B slider does not, as designed. The wake line read about 300 ms after reset. The shade moved on the press that woke the board, and with `sleep on` the board slept by itself about 2 s after being left alone. Not yet measured: sleep current (needs the cell), pin levels while asleep, press-to-transmit time. Not covered: the sleep current (needs the cell and JP101, stage 7), the TX0 pull-up leak, and low-battery handling (not written).

Later evidence: board 2 slept and woke in John's serial log (2026-12-17). On board 3, John verified sleeping and waking over serial, then ran it for well over a day on its cell with sleep on without the cell running down (John, 2026-12-18). Sleep current still not measured.

## 0.9.15 (2026-12-08, `fae0b30`)

- `led swap on|off`, kept in flash, exchanges the indicator's red and green for a board whose D501 was fitted with its outer leads reversed. Used on board 1 only (decided 2026-12-08, John); boards built to the schematic leave it off.

Evidence: John reports the swap works on board 1 (2026-12-08). The same day board 1 got its IR LEDs, and point-and-press worked on every shade with the A/B slider on A (it failed on B). Board 2 runs 0.9.15 without the swap (2026-12-08, [BRINGUP.md](docs/BRINGUP.md)). Not yet measured: IR LED current, the codes on a receiver, battery.

## 0.9.14 (2026-11-25, `8045050`)

- The handheld PCB's own keys drive the shades. A new `Keypad` in `lib/hdcore` debounces the eight keys and feeds the handheld key logic; the A/B slider picks the IR channel. Keys are ignored while `ir`, `sniff` or `scan` runs. The indicator can blink green in setup mode.

Evidence: host tests 108/108, five of them for the keypad; on handheld board 1, John reports it works (2026-11-25). Not run: the breadboard's Tier 2 suites. Group commands still send the channel A action bytes with the slider on B. The setup-mode green blink is coded but not yet tried.

## 0.9.13 (2026-11-22, `247d1c3`)

- A transmit scheduler in `lib/hdcore` (`tx_scheduler`) turns the key logic's output into short RF and IR steps, so a release, the 5 s cap or a new key takes effect within one step. The arrow keys now run through it instead of the old blocking path; `wake off` applies to them too.

Evidence: new host suite `test_native_tx` (12 tests). On the shades (John, 2026-11-22): group 2 and 4 taps, up and down, moved them every time; 300 ms held plus a 340 ms tail, worst step overrun 1 ms.

## 0.9.12 (2026-11-21, `fb8a2b9`)

- The group window after a group key is 10 s (decided 2026-11-21, John; the original remote's is about 6.5 s). A different group key inside the window takes over with a fresh 10 s.

Evidence: host tests check the 10 s default.

## 0.9.11 (2026-11-21, `d108292`)

- The handheld's key logic, `hd::ui::Handheld` in `lib/hdcore`: debounced presses in; what to transmit (red-mode wake and IR, group frames, release tail, setup frames) and what the indicator shows, out. Assumptions are marked in its `Config`.
- On the breadboard, digits 1–4 on an empty command line act as group keys, and the arrow keys go through the new logic.

Evidence: 21 new host tests (89 in all). Confirmed on the shades by John (2026-11-21).

## 0.9.10 (2026-11-19, `cdbe2d2`)

- Covers changes made on 2026-11-19 without a version bump: the help menu grouped into User, IR testing, nRF testing and Misc, with a boxed version banner printed once at boot (`80d2d83`, `16bd109`); the `pa` command for the radio's power level (`2cef596`); the waketime preset now sends group 4 to 128 (was 0) (`390fe8a`).

## 0.9.9 (2026-11-18, `2bddd89`)

- Position presets `bedtime`, `waketime` and `sunset` (John's, 2026-11-18): each runs a fixed list of `pos` steps; a failed step skips the rest.
- There is no 0.9.8: the version went from 0.9.7 to 0.9.9.

## 0.9.7 (2026-11-18, `8f2dad8`)

- Experimental `pos <mask> <0-255>`: the Platinum App Bridge's position frames as [spitcool/hd-platinum-rf](https://github.com/spitcool/hd-platinum-rf) decoded them (`50` frames for 1490 ms, then `32` frames for 300 ms), with the stored remote ID.

Evidence: host tests for the payload, parsers and phase caps. Shade test (John, 2026-11-18): shades go to the target and stop; 0 and 255 are the limits, and 64/128/192 land at about 1/4, 1/2 and 3/4 from either end. A made-up ID gets no response. Log: [captures/rf_position_20261118.log](captures/rf_position_20261118.log).

## 0.9.6 (2026-11-18, `3c41717`)

- A unit with no remote ID in flash generates a random one at first boot (decided 2026-11-18, John). `id new` draws a fresh one, replacing `id clear`.

Evidence: host tests for the ID rules. Built for the breadboard only at the time; first seen on hardware when board 2 generated its own ID at first boot (2026-12-08, [BRINGUP.md](docs/BRINGUP.md)).

## 0.9.5 (2026-11-18, `5fb8ed0`)

- Every IR send is capped at 5 s, in both directions (decided 2026-11-18, John). Before, only the OPEN code was capped; on our top-down and bottom-up shades DOWN can be the arrow that opens.

Evidence: a host test covers DOWN on both channels.

## 0.9.4 (2026-11-18, `d0163e5`)

- Radio B, the optional second nRF24 for loopback tests, removed (the `beacon` command, its pins and tests), following the decision to drop it (2026-11-18, John). It was never wired.

Evidence: both firmware builds; host tests 58/58. Not run: Tier 2.

## 0.9.3 (2026-11-15, `22c77c8`)

- `hold on`: an arrow key sends RF wake and IR for as long as it's held, like the original remote, and prints the hold time. Release is inferred from the terminal's key repeats (`HoldTracker` in `lib/hdcore`, with host tests).

## 0.9.2 (2026-11-15, `44d167a`)

- `send` repeats the same steps as the arrow keys (RF wake on one channel, gap, IR; channels 33/52/71 in turn) for the whole duration, so the wake keeps coming through a long press. Before, it sent one 450 ms wake, then IR alone.

Evidence: in shade tests on 2026-11-15, the old `send` was unreliable while the arrow keys were reliable, and failures rose after a few seconds idle.

## 0.9.1 (2026-11-15, `044dc67`)

- IR per step cut from 170 ms to 50 ms (3 frames) in the arrow keys' RF/IR sequence; `pair` shares the timing.

Evidence: hand-aimed shade tests (2026-11-15): one frame per step unreliable, two good, three good (20 of 20 move-and-stop sequences).

## 0.9.0 (2026-11-15, `0bc3c4f`)

- The version first printed in the boot banner and `help`.

## Before 0.9.0 (2026-11-07 to 2026-11-15)

The reverse-engineering toolkit, before versions were numbered:

- **IR** (2026-11-07 and 08): capture and decode the original remote's IR, a frame codec, `send`, channel B codes. Captures in [captures/](captures/).
- **RF** (2026-11-09 to 11): the Platinum air settings, sniffing, and the finding that a shade needs the remote's RF wake alongside its IR. On 2026-11-11 the clone moved a shade on its own (`wake` plus IR), interleaved RF and IR on the arrow keys (`seq`), and sent group commands (`grp`) to all four groups and All.
- **Pairing** (2026-11-12): `pair` adds the clone to a group under its own ID.
- **Handheld** (2026-11-14 and 15): the PCB pin profile (`-e handheld`) and the `led` command.

Details and evidence: [IR_PROTOCOL.md](docs/IR_PROTOCOL.md), [RF_PROTOCOL.md](docs/RF_PROTOCOL.md), [RESEARCH.md](docs/RESEARCH.md).
