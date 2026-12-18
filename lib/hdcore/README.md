# hdcore

The hardware-independent half of the firmware: plain C++ with no Arduino calls, so it builds both for the ESP32 and for the PC, where the Tier 1 tests run it (`pio test -e native`, see [TESTING.md](../../TESTING.md)). The firmware in `src/` does the hardware: pins, the radio, the IR LED, timing.

If you want to reuse what this project learned about the Platinum protocols in other firmware, start with `hd_ir` and `hd_rf`. The protocol behind them is described in [IR_PROTOCOL.md](../../docs/IR_PROTOCOL.md) and [RF_PROTOCOL.md](../../docs/RF_PROTOCOL.md); terms are in the [README's glossary](../../README.md#words-used-here).

| Module | What it does | Tests |
|---|---|---|
| `hd_ir` | The IR frame format: the four codes (channel A and B, UP and DOWN), `encodeFrame()` / `encodeBurst()` to mark/space timings, `decodeFrames()` from captured timings, and the 5 s send cap (`maxSendMs()`) | `test_native_ir` |
| `hd_rf` | The radio side: air settings, payload builders (`wakePayload()`, `groupPayload()`, `setupPayload()`, `positionPayload()`), `describePayload()` for sniffed frames, and the remote-ID rules (`isUsableRemoteId()`, `remoteIdFromRandom()`) | `test_native_rf` |
| `nrf_addr` | Converts an nRF24 address from on-air byte order to the order its registers take | `test_native_rf` |
| `run_tracker`, `dup_filter` | Sniffer helpers: collapse a stream of identical packets into runs, and suppress one-off noise | `test_native_rf` |
| `handheld` | The remote's key logic as a state machine: debounced key presses in; what to transmit (red-mode wake and IR, group frames, release tail, setup frames) and what the indicator shows, out | `test_native_handheld` |
| `keypad` | Debounces the handheld PCB's eight keys (the arrows, groups 1–4, ALL and SETUP), feeding `handheld` | `test_native_handheld` |
| `sleep_policy` | When the handheld may go into deep sleep: an idle timer that runs while the board is quiet (nothing to send or show, no key held), and the mask of keys that wake it. The firmware does the sleeping itself | `test_native_handheld` |
| `tx_scheduler` | Turns `handheld`'s output into short RF and IR steps, so a release, the 5 s cap or a new key takes effect within one step | `test_native_tx` |
| `parse`, `key_parser`, `hold_tracker` | Serial console helpers: split a command line, pick arrow keys out of terminal escape sequences, and infer a key's release from its repeats | `test_native_parse` |

Each header starts with a comment describing the module, its assumptions and where its facts come from. The RF air settings come from [spitcool/hd-platinum-rf](https://github.com/spitcool/hd-platinum-rf), cited in `hd_rf.h`.

License: the code is GPL-2.0-or-later, like the rest of the firmware; this README, like the project's other docs, is CC-BY-SA-4.0 (see the [README](../../README.md#license)).
