# Captures

The raw evidence behind the protocol docs: serial logs from the firmware, and logic-analyzer recordings. Each file is named for what it shows and the date it was taken (2026). Remote IDs are redacted as `xx xx` (the weak remote) and `yy yy` (the working remote); a made-up test ID may appear as it is.

Most `.log` files open with `#` comment lines saying what was tested, on what hardware and firmware, and how. The serial logs were written by the firmware's commands (`ir`, `sniff`, `pos` and so on), captured over USB.

| File | What it shows | Used in |
|---|---|---|
| `ir_red_open_close_20261107_132807.log` | First IR captures of the original remote's OPEN and CLOSE in red mode | [IR_PROTOCOL.md](../docs/IR_PROTOCOL.md) |
| `ir_red_hold_open_then_close_20261107_133330.log` | A held OPEN, then CLOSE: frames repeat for as long as the key is held | [IR_PROTOCOL.md](../docs/IR_PROTOCOL.md) |
| `la_ir_red_up_arrow_20261107.sr`, `la_ir_red_down_arrow_20261107.sr` | Logic-analyzer recordings of the UP and DOWN IR frames at the receiver. Open in [PulseView](https://sigrok.org/wiki/PulseView) (sigrok) | [IR_PROTOCOL.md](../docs/IR_PROTOCOL.md) |
| `ir_ab_channel_20261108.log` | IR codes with the remote's A/B slider on A and on B | [IR_PROTOCOL.md](../docs/IR_PROTOCOL.md) |
| `ir_shield_tests_20261109.log` | Shielding tests on the original remote: the shade needs its RF alongside the IR | [IR_PROTOCOL.md](../docs/IR_PROTOCOL.md) |
| `rf_sniff_20261111.log` | nRF24 sniffs of both original remotes on channel 33: the wake and group frames | [RF_PROTOCOL.md](../docs/RF_PROTOCOL.md) |
| `rf_ir_setup_mode_20261112.log` | Setup-mode (pairing) frames and the IR sent with them | [RF_PROTOCOL.md](../docs/RF_PROTOCOL.md), [IR_PROTOCOL.md](../docs/IR_PROTOCOL.md) |
| `shade_timing_20261115.log` | Shade timing tests with the clone alone: how long the wake must run, sleep after idle | [RF_PROTOCOL.md](../docs/RF_PROTOCOL.md), [IR_PROTOCOL.md](../docs/IR_PROTOCOL.md) |
| `rf_position_20261118.log` | The clone's absolute-position frames (`pos`) and where the shades stopped | [RF_PROTOCOL.md](../docs/RF_PROTOCOL.md), [CHANGELOG.md](../CHANGELOG.md) (0.9.7) |
| `rf_ab_slider_20261125.log` | Group commands sniffed with the A/B slider on A and on B, received on handheld board 1 | [RF_PROTOCOL.md](../docs/RF_PROTOCOL.md) |

The docs say which conclusions each file supports, and what is confirmed and what is still a hypothesis. Terms are in the [README's glossary](../README.md#words-used-here).

**Adding a capture:** name it like the files above (what it is, then the date), start it with `#` lines saying what was tested, on what hardware and firmware, redact the remote IDs before committing, and add a row here.
