# HD Platinum IR protocol (point-and-press / red mode)

> **TL;DR** (summary checked 2026-12-10): only the UP and DOWN arrows send IR, and only outside the green group window. A frame is a 2.75 ms header mark and space, then 4 pulse-distance bits (MSB first). Frames repeat back to back every 17.19 ms while the key is held, with no toggle bit, counter or shade address. Codes: channel A UP `0101`, DOWN `0110`; channel B UP `1001`, DOWN `1010`. The carrier is 40 kHz per the manual; the clone's 39.7 kHz works. **IR alone doesn't move a shade:** it also needs the RF wake frame `ID 01 00 80` ([RF_PROTOCOL.md](RF_PROTOCOL.md)), and a sleeping shade needs RF and IR together for about 1–2 s.

Reverse engineered on 2026-11-07 from the original Platinum remote. The source of truth in code is [`lib/hdcore/src/hd_ir.h`](../lib/hdcore/src/hd_ir.h).

| Status | |
|---|---|
| Frame format | ✅ decoded; matches the ESP32 capture and the logic analyzer |
| UP / DOWN codes, channel A | ✅ confirmed by both |
| UP / DOWN codes, channel B | ✅ ESP32 capture only (2026-11-08) |
| Other buttons | ✅ **none send IR in normal use**; only the up/down arrows transmit (logic analyzer, 2026-11-07). In setup mode (group assignment), OPEN and CLOSE send the **normal** `0101` / `0110`; SETUP and the group keys send no IR or RF (2026-11-12, [capture](../captures/rf_ir_setup_mode_20261112.log)). The RF frame marks the press as add or remove ([RF_PROTOCOL.md](RF_PROTOCOL.md#pairing-group-assignment)) |
| Carrier frequency / duty cycle | 🔲 the original remote's: not measured (manual says 40 kHz). Our clone's: 39.7 kHz, ~50 % duty (scope across the LED's series resistor, 2026-11-12), and the shade accepts it |
| Shade responds to synthesized frames | ✅ **yes, with the clone's own RF wake, no original remote** (2026-11-11), reliably with the LED about 1 ft from the sensor eye. Earlier: with the original remote's RF (2026-11-09); never with IR alone (0 of 20). See [Shade tests](#shade-tests) |
| RF needed alongside IR? | ✅ **shown by two independent tests** (2026-11-09): foil tube (remote's IR fails when its RF is blocked) and clone IR + remote RF. The RF was sniffed on 2026-11-11: a red-mode arrow sends `ID 01 00 80`, a wake frame with no direction. See [RF_PROTOCOL.md](RF_PROTOCOL.md) |

## When the remote sends IR

The remote has 7 keys: **UP, DOWN, 1, 2, 3, 4, ALL**, plus an **A/B slide switch**, which the manual calls the **Infrared Channel Selector**. It changes the IR code (see [Codes](#codes)). Each shade listens on one channel, and most are set to A (manual pp. 18, 22). In group mode it also changes the RF action byte (2026-11-25; [RF_PROTOCOL.md](RF_PROTOCOL.md#the-ab-slider-in-group-mode)).

- **Group keys (1–4, ALL) are RF-only.** Pressing one always flashes the green LED and opens an **RF window of ≈ 6.5 s** (stopwatch measurement, 2026-11-07; the manual says 5 s). Pressing a group key again during the window **restarts** it.
- **The arrow keys are IR by default (red LED).** During an RF window they act as RF group commands instead (green). Once the window expires, they go back to IR.
- So IR is sent **only by UP or DOWN pressed with no recent group key**. Arrows pressed during an RF window send **no IR** (verified 2026-11-07 with the receiver and `ir quiet`).

The indicator light, per the manual (pp. 5, 7, 8, 17–20): red when an arrow sends IR; steady green on an arrow press during the group window; flashing green for about 30 s in setup mode, and after holding ALL for 6 s to set an intermediate stop; flashing red on a backup remote waiting to copy an original after a Master Reset; no light means flat batteries. In green mode, holding an arrow for 2 s is "express mode" (fully open or close, ignoring the intermediate stop; PowerRise only).

Not yet known:
- whether arrow presses extend the window
- whether the original sends its IR during or after its RF. Red-mode arrows send an RF wake frame while held (`ID 01 00 80`, see [RF_PROTOCOL.md](RF_PROTOCOL.md)); the relative timing hasn't been measured
- what IR is sent during the other setup procedures: intermediate stop (p. 8) and channel change (p. 22). Group assignment (p. 5) uses the normal OPEN / CLOSE codes (2026-11-12); two setup OPEN presses both gave exactly 32 frames, so setup mode may send a fixed-length burst (unconfirmed; a 1.2 s CLOSE press gave 68)

## Frame structure

A frame is a **header followed by 4 data bits, MSB first**. "Mark" means IR on (carrier bursts) and "space" means IR off. Data is **pulse-distance encoded**: every bit starts with the same short mark, and the length of the space after it gives the bit value.

| # | Part | Type | Duration |
|---|---|---|---|
| 1 | Header | mark | 2.75 ms |
| 2 | Header | space | 2.75 ms |
| 3 | Bit 3 (MSB) | mark | 1.03 ms |
| 4 | Bit 3 value | space | 1.03 ms = **0**, 2.75 ms = **1** |
| 5 | Bit 2 | mark | 1.03 ms |
| 6 | Bit 2 value | space | 0 / 1 as above |
| 7 | Bit 1 | mark | 1.03 ms |
| 8 | Bit 1 value | space | 0 / 1 |
| 9 | Bit 0 (LSB) | mark | 1.03 ms |
| 10 | Bit 0 value | space | 0 / 1 (also serves as the gap before the next frame) |

There is no stop bit and no extra gap between frames. The next header mark follows right after bit 0's space.

## Codes

| Switch | Button | Code (binary) | Hex | Header | Bit 3 | Bit 2 | Bit 1 | Bit 0 |
|---|---|---|---|---|---|---|---|---|
| A | Up arrow (OPEN) | `0101` | 0x5 | 2.75 / 2.75 | 1.03 / 1.03 | 1.03 / **2.75** | 1.03 / 1.03 | 1.03 / **2.75** |
| A | Down arrow (CLOSE) | `0110` | 0x6 | 2.75 / 2.75 | 1.03 / 1.03 | 1.03 / **2.75** | 1.03 / **2.75** | 1.03 / 1.03 |
| B | Up arrow (OPEN) | `1001` | 0x9 | 2.75 / 2.75 | 1.03 / **2.75** | 1.03 / 1.03 | 1.03 / 1.03 | 1.03 / **2.75** |
| B | Down arrow (CLOSE) | `1010` | 0xA | 2.75 / 2.75 | 1.03 / **2.75** | 1.03 / 1.03 | 1.03 / **2.75** | 1.03 / 1.03 |

(Each cell is mark / space in ms.)

The four codes fit a simple split, inferred from these four values only:

| Bits | Meaning | Values |
|---|---|---|
| 3–2 | IR channel | `01` = A, `10` = B |
| 1–0 | Command | `01` = OPEN, `10` = CLOSE |

Every code seen has exactly two 1-bits, so all frames are the same length.

In normal use, the arrows are the only keys that send IR (checked with the logic analyzer on channel A). This matches the manual: in point-and-press mode you stop a moving shade by pressing the opposite arrow, so there's no separate STOP code. The group buttons (1–4, All) only apply to RF mode.

It's unknown what the shades do with the 12 unused codes, or whether setup procedures use any of them. Sending unused codes at a shade is a possible experiment, at our own risk.

**Caution:** per the manual (p. 21), holding OPEN for 6 s while aimed at a fully open shade clears its stops and motor limits. A long IR send could do the same, so `send` limits every code to 5 s (CLOSE included since fw 0.9.5, decided 2026-11-18 (John): on bottom-up shades DOWN is the arrow that opens, and it isn't known whether the reset follows the OPEN code or holding at the open limit).

### Up arrow, `0101`

```
       header          bit3=0    bit2=1         bit1=0    bit0=1
 ┌─────────┐         ┌──┐      ┌──┐           ┌──┐      ┌──┐
 │  2.75   │  2.75   │1 │ 1.03 │1 │   2.75    │1 │ 1.03 │1 │   2.75    ┌─ next header
─┘         └─────────┘  └──────┘  └───────────┘  └──────┘  └───────────┘
   mark      space    m    s    m      s       m    s    m      s
```

### Down arrow, `0110`

```
       header          bit3=0    bit2=1         bit1=1         bit0=0
 ┌─────────┐         ┌──┐      ┌──┐           ┌──┐           ┌──┐
 │  2.75   │  2.75   │1 │ 1.03 │1 │   2.75    │1 │   2.75    │1 │ 1.03 ┌─ next header
─┘         └─────────┘  └──────┘  └───────────┘  └───────────┘  └──────┘
```

## Frame timing

| Component | Duration |
|---|---|
| Header (mark + space) | 2.75 + 2.75 = 5.50 ms |
| 4 bit marks | 4 × 1.03 = 4.12 ms |
| Spaces for a code with two 1-bits | 2 × 1.03 + 2 × 2.75 = 7.56 ms |
| **Total** | **17.18 ms** (measured: **17.19 ms**) |

UP and DOWN both have two 1-bits, so their frames are the same length. A code with a different number of 1-bits would be 1.72 ms longer or shorter per 1-bit.

## Button-press behaviour

```
press ────────────────────────────── hold ────────────────────── release
      [frame][frame][frame][frame] … [frame][fra┤ cut off
       17.19 ms each, back to back, all identical
```

- **Frames repeat back to back** for as long as the button is held (a 2.5 s hold ≈ 150 frames). A quick press sends about 20 frames (0.35 s).
- **Every frame in a burst is identical**: no toggle bit, no rolling counter, no checksum.
- **On release, transmission stops immediately**, even partway through a frame (seen in the analyzer captures). There is **no release or stop frame**.
- **No shade address:** whichever shade's sensor the remote is aimed at responds. This fits the manual's point-and-press description.

## Measured vs. nominal values

Measurements come from demodulating receivers (TSOP38238 / VS1838B), which distort mark and space lengths by tens of microseconds. The nominal values are what `send` transmits.

| Element | ESP32 capture (µs) | Logic analyzer @100 kHz (µs) | Nominal (µs) |
|---|---|---|---|
| Header mark | 2700–2750 | 2700–2750 | 2750 |
| Header space | 2750–2800 | 2750–2800 | 2750 |
| Bit mark | 990–1050 | 990–1050 | 1030 |
| 0-bit space | 1050–1100 | 1050–1110 | 1030 |
| 1-bit space | 2750–2800 | 2750–2800 | 2750 |

The decoder treats any duration above **1900 µs** as long (header or 1-bit space), well clear of both clusters.

**To refine:** probe the remote's IR LED drive (transistor base or LED cathode) with the logic analyzer at ≥1 MHz to get the true mark and space lengths, the carrier frequency and the duty cycle.

## The clone's transmitter at the LED (scope, 2026-11-12)

These traces show **our clone's** drive, measured directly at the LED rather than through a demodulating receiver. Setup: the breadboard driver (5 V → 33.8 Ω → TSAL6200 → NPN → GND, base from GPIO 4), with the scope across the 33.8 Ω series resistor. The trace is the voltage across the resistor, so it's proportional to LED current (1 V ≈ 30 mA). The original remote's carrier is still unmeasured.

**Carrier.** 25.2 µs per cycle, **39.7 kHz**, at **~50 % duty** (IRremoteESP8266's default). The pulses peak at about 2.96 V, which is **88 mA** through the LED. The tops are flat with clean edges, so the supply holds up during the pulse. The shade accepts this carrier.

<img src="images/scope_clone_ir_carrier_20261112.png" width="480" alt="Scope at 10 us/div, 2 V/div: square pulses about 3 V high, cursors 25.2 us apart (39.68 kHz)">

**Single frames.** `send up 1` and `send down 1` ask for a 1 ms burst, and the firmware rounds that up to exactly one complete frame, so each trace is one frame with nothing around it. Timebase 2.5 ms/div, 12 divisions. The `send` command's RF wake goes out first, but it's on the radio and doesn't show here.

| | UP, `0101` | DOWN, `0110` |
|---|---|---|
| Header mark + space | ~2.8 + ~2.7 ms | ~2.75 + ~2.65 ms |
| Bit 3 (mark + space) | short space: **0** | short space: **0** |
| Bit 2 | long space: **1** | long space: **1** |
| Bit 1 | short space: **0** | long space: **1** |
| Bit 0 | mark early, long space to the next frame: **1** | mark late, short space to the next frame: **0** |

Widths are read from the screenshots to about ±0.1 ms. The proportions are the clearer evidence: header mark, header space and long spaces all match, and bit marks match short spaces.

<img src="images/scope_clone_ir_up_frame_20261112.png" width="420" alt="Scope at 2.5 ms/div: header burst, then four bit bursts with short, long, short spacing: code 0101 (UP)"> <img src="images/scope_clone_ir_down_frame_20261112.png" width="420" alt="Scope at 2.5 ms/div: header burst, then four bit bursts with short, long, long spacing: code 0110 (DOWN)">

**How the last bit is carried.** A frame is always 17.19 ms, and bit 0 has no mark after it, so its value shows as *where* the last mark sits. In UP (`0101`) the last mark comes early, leaving a long space before the next frame. In DOWN (`0110`) it comes late, leaving only a short space.

**Marks read slightly long here** (~1.1 ms against 1.03 ms nominal), while the demodulating receivers read them slightly short (see the table above). That's consistent with the receivers trimming marks, but screenshot resolution limits how far to trust it. A logic-analyzer capture at ≥1 MHz on the LED drive would pin it down.

## Shade tests

All tests used one shade, with the remote's switch on A. The shade is a battery model converted to DC power, so it has the same electronics and firmware as a battery shade. The original remote operates it in red mode from more than 10 ft.

**This is a bottom-up shade (one moving rail, fabric rising from the bottom of the window), so DOWN opens and UP closes.** Before any shade test, put the shade mid-travel and check that the original remote moves it both ways. Otherwise a command can fail only because the shade is already at that end.

### Summary

**IR carries the command, and the shade also needs the remote's RF alongside it.** Two independent tests on 2026-11-09 agree:

1. **Foil tube:** the original remote moves the shade when bare, but not when sealed in a foil tube that blocks its RF while its IR still gets out.
2. **Clone IR + remote RF:** our synthesized IR never moves the shade on its own (0 of 20), but does whenever the original remote is pressed at the same moment with its IR aimed away. When the two disagree (clone UP, remote DOWN), the shade follows the clone.

So IR selects the shade and gives the direction, and our IR encoding is correct. The RF from a red-mode press doesn't override the IR's direction; it acts as an enable or wake-up. The sniff on 2026-11-11 fits this: the red-mode RF is `ID 01 00 80`, the remote's ID with no direction ([RF_PROTOCOL.md](RF_PROTOCOL.md)). A replacement should send that frame, with an ID the shade accepts, before each IR command.

This is the first hands-on evidence we know of for the RF wake-up claim, which until now existed only as secondhand forum reports.

**Clone only, 2026-11-11:** the clone's own RF wake followed by its IR moves the shade with no original remote involved.

**Timing, 2026-11-15:** the shade seems to sleep more deeply after a few seconds idle. From there it needs RF and IR together for about 1–2 s before it responds. Once it's awake (moving, or just commanded), a short press of about 0.2–0.7 s works. Holding the opposite arrow doesn't reverse the blind at any consistent time.

### 2026-11-15: wake from sleep, press length, stop and reverse

**Setup.** Clone only, made-up ID `C1 0E`, one group-4 shade. The TSAL6200 is on a long extension lead, **taped to the shade beside the sensor eye with its tip pointing up**, so the shade gets side light only and the aim is fixed. The tape failed once; the runs it spoiled are left out. A **step** is the clone's basic unit: the wake `ID 01 00 80` on one channel for 50 ms, then 50 ms of IR (3 frames), with the channel moving 33 → 52 → 71 each step. Results are hand-counted: a repeated command means the previous one failed, unless the tester noted otherwise. Log: [`captures/shade_timing_20261115.log`](../captures/shade_timing_20261115.log).

**IR per step** (earlier the same day, hand-aimed, `seq rf 50`, 3 steps per press):

| IR per step | Result |
|---|---|
| 1 frame (17 ms) | works, but unreliably |
| 2 frames (34 ms) | works well (no counts) |
| 3 frames (50 ms) | 20 of 20 move/stop sequences; became the default |
| 10 frames (170 ms) | works, occasional stop-then-go doubles |

So **one frame is marginal**; send several.

**Press length vs. time since the last command** (fixed LED):

| Pattern | ~1 s since the last command | ~4–14 s since the last command |
|---|---|---|
| 3 steps (~0.32 s), the arrow keys | 11 of 11 after the first presses (the first 3 failed) | 8 of 18 |
| One 450 ms wake on all channels, then 3 frames of IR (old `send`) | — | 2 of 11 |
| 4 steps (0.41 s) | — | 0 of 3 |
| 9 steps (0.92 s) | — | 9 of 12 |
| 19 steps (1.94 s) | — | **9 of 9** |

**Reading.**
- **Battery-style sleep:** the first press after a pause fails much more often, and a longer press fixes it. Our shades are DC-powered battery models, so their power saving is still active. A plausible design: light sleep right after a command, deeper sleep after a few seconds, with the radio checked only now and then.
- **RF needs to keep coming during the press.** The old `send` put all its RF first and its IR after; it did worse than three short steps. The real remote sends RF and IR for as long as the key is held.
- **Untested idea:** our steps leave each channel quiet for 250 ms of every 300 ms, while the remote rotates channels on every packet. If a sleeping shade checks one channel briefly, rotating within each step could shorten the press it needs.

**Stopping and reversing** (the shade is awake while moving):

| Press | Result |
|---|---|
| 0.2 s (2 steps), about 4 s after starting the blind | stopped it |
| About 40 taps of 0.7 s or 0.3 s, including move/stop pairs | stopped it every time; never reversed |
| Opposite arrow held until the blind reversed | **4.9, 7.2 and 9.0 s; one 10 s hold hit the send limit** |

The reversal times scatter too much for a designed timer. Two explanations fit. First, the shade may ignore the held key after stopping until it sees a release, and our IR, with a 50 ms break every 100 ms, sometimes looks like one. Second, there may be a hold-to-reverse timer that our breaks keep restarting. Timing the real remote's hold-to-reverse would tell them apart. The user describes it as "stops, and after a pause moves the other way"; not timed yet.

**The earlier doubles.** At `rf 200` / `ir 400` (three 400 ms bursts with 200 ms breaks, 1.2 s in all), reversing presses always stopped the blind, then started it the other way. At `rf 200` / `ir 170` (the same breaks) they didn't. So the shade may read long bursts with breaks as separate presses, and may need a minimum burst to start after a stop. That's a hypothesis.

**For the handheld:** send while the key is held, with no fixed length. To start a sleeping shade, the user holds until it moves (about 1–2 s). To stop or reverse a moving or just-stopped shade, a tap works. The user prefers this tap-once-awake style. An unintended reversal would need a multi-second hold.

### 2026-11-11: clone only (RF wake + IR)

The clone sends the wake frame `ID 01 00 80`, using the working remote's ID (set with `id`), for 450 ms. It rotates through ch 33/52/71, about 1,500 packets at roughly 300 µs each. The IR command (30 frames, 516 ms) follows with no gap, driven from the PC arrow keys. Both original remotes were out of reach. RF: one hiBCTR nRF24 module (marked `NRF24L01+`), no 10 µF cap, PA set to RF24's "high" level (−6 dBm on a genuine part). IR: one TSAL6200 at ~97 mA peak.

| Setup | Shade |
|---|---|
| Breadboard LED, aimed by hand | **moves, intermittently.** Better when held steady |
| LED on an extension lead (~6 ft of wire), about 1 ft from the sensor eye and 1 ft below it | **reliable:** sequences of up, stop, down, down, stop, up "with hardly a miss" |

**Reading.**
- The clone controls the shade on its own. The wake frame and the IR encoding are both right, and a wake with the working remote's ID is accepted.
- **Stops and same-direction repeats work** when each command gets its own wake, as the 2026-11-09 tests predicted.
- The misses track the aim, not the RF: steadier and closer aiming fixed them. So IR power and beam width are the limiting factors now. The TSAL6200's beam is narrow (±17°), and the shade's receiver appears less sensitive than ours.
- **Off-axis impression (user, unconfirmed):** the LED seemed to work best pointed slightly off what looked like "straight at the sensor eye". Possible causes: the receiver may sit behind the window at an angle or offset, or the LED's peak may be off its mechanical axis. Not yet tested.

**Interleaved sequence (same day).** The PC arrow keys were changed to send RF on ch 33 (50 ms), IR (170 ms, 10 frames), RF on ch 52, IR, RF on ch 71, IR: about 660 ms in all (`seq`). With the LED hand-held and aimed by eye, this **worked every time at more than 6 ft, and aiming felt much less critical** than with one 450 ms wake followed by 500 ms of IR. That's an impression, since hand shake varies the aim. A controlled comparison with a fixed mount is planned: an A/B test of the two patterns, then a sweep of the RF-to-IR gap to find how long the shade listens after a wake.

The leading explanation: the shade opens a fixed listening window when it first hears the wake. In the old pattern, much of the IR arrived late in that window. The interleaved pattern starts IR 50 ms after the RF and gives three fresh chances. It's probably also closer to the original, which appears to send RF and IR together while the key is held.

**ID control (same day, revised 2026-11-12):** with the wake carrying a made-up ID (`id 1234`), the shade seemed to ignore the clone on 2026-11-11. On 2026-11-12 the same shade moved with a `12 34` or `C1 0E` wake + IR (`seq` on), as it did with both real remotes' IDs. We now think the 2026-11-11 misses were hand-aimed IR. Group commands do check the ID (0 of 12 with `12 34`, 12 of 12 with the working ID). See [RF_PROTOCOL.md](RF_PROTOCOL.md#what-the-shade-needs).

**`wake off` control (2026-11-12):** with `seq off` and `wake off`, the clone sends IR only, and the shade didn't respond. With both back on, it moved. So the wake is still required. (`seq` ignores `wake off`, so IR-only tests need `seq off`.)

**Not yet done:** exact trial counts; the maximum reliable range; the wake length the shade needs (450 ms copies the remote's shortest tap; the 2026-11-15 tests below found a sleeping shade needs 1–2 s of wake and IR).

### 2026-11-09: clone IR + remote RF

Suggested by a reviewer as the direct test of both the wake-up and our IR encoding. Shade mid-travel. The clone's LED was aimed at the sensor eye and driven from the PC arrow keys (500 ms `up` / `down` bursts on channel A). The original remote, unmodified, was held in red mode with its IR window aimed away from the shade.

| Trial | Shade |
|---|---|
| Remote alone, aimed away, about 10 presses of each arrow (control: no stray IR reaches the shade) | no response |
| Clone alone, 10 UP + 10 DOWN (control: IR alone) | **no response, 0 of 20** |
| Clone + remote pressed at the same time, same direction | **moves**, both directions |
| Clone UP + remote DOWN (and the reverse) | **follows the clone** |

**Reading.**
- Our synthesized IR is accepted, so the frame format and codes in this document are right (acceptance A2, with RF present).
- IR alone fails and IR with the remote's RF works: the second, independent confirmation that the shade needs RF alongside IR.
- The shade obeys the IR's direction when the two disagree, so the red-mode RF acts as an enable, not as the command.
- The remote was aimed away, and its own presses moved nothing, so the clone's IR is what the shade decoded.

**One RF enable, one IR command, within a second** (follow-ups, same session):

| Question | Result |
|---|---|
| Second clone command after one is accepted (e.g. UP after DOWN)? | ignored until a remote arrow is pressed again; either arrow works |
| Same direction twice (DOWN, DOWN)? | also needs a new remote press |
| Opposite arrow while the shade moves ("stop")? | ignored without a new remote press |
| Delay between the remote press and the clone's IR | must be short: **under about 1 s** (rough, by hand) |

So the RF arms the shade for a single IR command, briefly. A replacement must send its RF enable immediately before **every** IR command, stops and repeats included, as the original remote presumably does on each red-mode press.

**Still to measure:** the exact receptive window and the original remote's RF-to-IR timing (logic analyzer on its nRF24 and LED drive, or our sniffer plus IR receiver), and the exact number of combined trials.

### 2026-11-09: foil tube ("burrito")

<img src="images/foil_tube_bench.jpg" width="420" alt="Remote sealed in a long aluminium foil tube on the bench next to the ESP32 test rig"> <img src="images/foil_tube_mouth.jpg" width="300" alt="Looking into the open end of the foil tube: the remote's IR window is visible at the back">

**Method.** The remote was sealed in a long aluminium foil tube, about 5 cm across (estimated from the photo), with the back end twisted shut and the front end open. IR leaves through the open end. 2.4 GHz should be attenuated, because a round metal tube only passes it if it's wider than about 7 cm (waveguide cutoff), and the remote sits some way back from the mouth. Buttons were pressed through the foil.

**Why a tube.** Smaller covers leak. With a hand wrapped around the remote's front, our receiver still decoded 14–18 of 20 frames per press (log Part 1). Our 2026-11-08 attempts with a hole in a full wrap couldn't separate the links either (see below).

**IR gets out (receiver checks, `ir quiet`, log Parts 2 and 3).**

| Burrito position | Result |
|---|---|
| Open end aimed at the receiver, 30 cm (two runs) | 14 of 14 presses decoded cleanly, 20 frames each (one 24-frame longer press), no bad frames |
| Pointed up, 90° off axis, 30 cm | 6 of 6 clean, probably by reflection from nearby surfaces |
| Pointed into free space away from the receiver | nothing in about a minute |
| Swept up and down out of the receiver's plane | mostly clean near the axis, some presses at 17, 10 or 6 frames, and no valid frames at the extremes |

**Shade results** (shade with travel available, about 30 cm from the sensor eye):

| Remote | IR out | RF out | Shade |
|---|---|---|---|
| Bare, red-mode arrow | yes | yes, if it sends any | **moves** |
| Wrapped, red-mode arrow, aimed at the sensor eye | yes, decoded cleanly at the same 30 cm | blocked | **no response** |
| Bare, group key + arrow (green mode) | none (green mode sends no IR) | yes | **moves** |
| Wrapped, group key + arrow | none | blocked | **no response** (the RF control: the foil blocks RF) |

The bare, wrapped, bare sequence was repeated with the same results. Exact trial counts weren't recorded.

**Reading.** The same remote, distance and code worked bare and failed wrapped. The foil can't change the IR's code or timing, and our receiver confirmed the IR reaches 30 cm cleanly, so the difference we can show is that RF was blocked.

**Caveats.**
- The tube narrows the IR beam compared with the bare remote. The clean decode at the same distance makes this unlikely to matter.
- The shade's receiver may be less sensitive than ours (TSOP38238 / VS1838B type). It ignored IR at a distance where ours decoded every frame, and the bare remote works from more than 10 ft.
- The RF wasn't observed during this test. It was sniffed later (2026-11-11, [RF_PROTOCOL.md](RF_PROTOCOL.md)).

**To repeat it.** Record the tube's opening width and how far back the remote sits, and mark the insertion depth on the remote. Re-run the green-mode control after any rewrap. Check that IR gets out with a receiver at the same distance as the shade.

### 2026-11-08: synthesized IR and foil with a hole

**Synthesized IR.** `send down 10000` with a TSAL6200 at about 1 ft, aimed in several directions around the sensor eye. The shade did not move. **This test was flawed:** the shade was open and DOWN opens these shades, so it may have had no travel available. A failure is consistent with the foil-tube result, but this test doesn't show it on its own.

<img src="images/clone_led_drive_scope.png" width="420" alt="Scope trace across the 33 ohm LED resistor: header burst, then four bit bursts">

The scope across the 33 Ω LED resistor showed about 3.2 V p-p (about 97 mA peak) and the expected frame: header, then marks with short and long spaces. The burst tops are flat, so the supply holds up. The on-screen timebase reads 50 µs/div, which doesn't match the trace (individual 40 kHz cycles would be visible at that setting), so treat its horizontal scale as unknown. Calibrated traces of the same drive, with the carrier and single UP / DOWN frames, are in [The clone's transmitter at the LED](#the-clones-transmitter-at-the-led-scope-2026-11-12).

<img src="images/clone_led_off.jpg" width="200" alt="Clone IR LED on the breadboard, off"> <img src="images/clone_led_on.jpg" width="200" alt="Clone IR LED glowing purple through a phone camera while sending"> <img src="images/remote_ir_led_on.jpg" width="300" alt="Original remote's IR window glowing purple through a phone camera; the red mode indicator is lit on top"> <img src="images/remote_ir_led_off.jpg" width="300" alt="Original remote's IR window, idle">

Phone camera views of the clone LED (off, sending) and the original remote's single IR window (sending, idle). A camera only shows that an LED emits; it can't compare output or show that a cover blocks IR.

**Foil wrap with a hole**, operated through the foil:

| Shield | RF (group key + arrow) | IR (red-mode arrow) |
|---|---|---|
| Fully wrapped | no response | not applicable |
| Small hole showing the whole LED face | no response | no response at about 30 cm |
| Hole about 1.5 cm across | **works** | works |

The small-hole result agrees with the foil tube, but on its own it was weak: the IR leaving the hole was never checked, and the travel issue above applies. A 1.5 cm hole is small compared with the 12.5 cm wavelength but still leaks enough RF to work, so always run the RF control for each shield.

### Next

1. **Clone alone:** ✅ works (2026-11-11, above). The controls are done (2026-11-12): with `wake off`, IR alone gets no response, and a made-up ID's wake still works (see [RF_PROTOCOL.md](RF_PROTOCOL.md)). Still to do: improve IR range (a second LED, a wider-angle LED, or a test of the off-axis aim). The handheld board has two LEDs, and its beam looks wider than the original remote's single LED (John, 2026-12-08); point-and-press works on all his shades from boards 1 and 2 with the slider on A. Range hasn't been measured.
2. **Receptive window.** Partly answered 2026-11-15: the time since the last command matters more than the RF-to-IR layout, and a 1–2 s press wakes a sleeping shade (see above). Still open: the `seq gap` sweep (its first attempt was spoiled by the tape), how long until the shade sleeps (sweep the pause between presses), whether rotating channels within each step shortens the wake, and the real remote's hold-to-reverse time.
3. ~~**nRF24 sniff**~~ Done 2026-11-11: red-mode presses send `ID 01 00 80`, as predicted. See [RF_PROTOCOL.md](RF_PROTOCOL.md).
4. **Measure the foil directly** with a module at the tube's mouth, remote bare vs. wrapped.
5. **Probe the remote's own LED drive** for the true carrier frequency, duty cycle and timings.

## Evidence

| File | What |
|---|---|
| [`captures/ir_red_open_close_20261107_132807.log`](../captures/ir_red_open_close_20261107_132807.log) | ESP32 capture, short presses: 5 bursts, codes `0101` / `0110` |
| [`captures/ir_red_hold_open_then_close_20261107_133330.log`](../captures/ir_red_hold_open_then_close_20261107_133330.log) | ESP32 capture, ~2.5 s holds |
| [`captures/la_ir_red_up_arrow_20261107.sr`](../captures/la_ir_red_up_arrow_20261107.sr) | PulseView, up arrow: 150 × `0101`, last frame cut off at release |
| [`captures/la_ir_red_down_arrow_20261107.sr`](../captures/la_ir_red_down_arrow_20261107.sr) | PulseView, down arrow: 74 × `0110` |
| [`captures/ir_ab_channel_20261108.log`](../captures/ir_ab_channel_20261108.log) | ESP32 capture: captures 1–4 switch on A, 5–8 on B |
| [`captures/ir_shield_tests_20261109.log`](../captures/ir_shield_tests_20261109.log) | ESP32 captures for the foil-tube tests: hand over the remote (Part 1), tube aimed and off axis (Part 2), tube at 30 cm (Part 3) |
| [`captures/shade_timing_20261115.log`](../captures/shade_timing_20261115.log) | Clone shade tests with a fixed LED: press length vs. time since the last command, stopping, holding to reverse, pairing remove |
| [`docs/images/`](images/) | Photos of the foil tube, the remote's IR window and the clone LED; scope traces of the clone's LED drive (2026-11-08, and the calibrated 2026-11-12 set: `scope_clone_ir_carrier`, `_up_frame`, `_down_frame`) |

The receiver OUT was on GPIO 32 for the Nov 7 ESP32 captures, GPIO 14 from Nov 8, and on analyzer D0 for the PulseView captures. The analyzer files open in PulseView, and the serial logs are plain text.

## Firmware support

- `ir` / `ir quiet`: capture and print a decoded summary per burst, e.g. `HD: code=0101 (A UP) frames=147 other=0 duration=2.53 s`.
- `send up|down|bbbb [ms]`: repeat steps (RF wake on one channel, then IR, at the `seq` timings) for about `ms` (default 1000), whole steps only (from v0.9.2). The wake needs a remote ID set with `id`; with `wake off` it sends IR alone for `ms`. `up` and `down` are channel A; use `1001` / `1010` for B. Every code is limited to 5000 ms (from v0.9.5; before that OPEN was limited to 5000 ms and others to 10000 ms). `play` replays raw captures and has no such limit.
- PC Up/Down arrow keys in the serial monitor: 3 steps per press (`seq`, about 0.32 s), or one wake then 500 ms of IR with `seq off`.
- `hold on` (v0.9.3): the arrow keys send steps for as long as the key is held and print the hold time. Release is inferred from the terminal's key repeats; `hold first <ms>` sets how long to wait for the first repeat (default 700).
- Lines starting with `#` are comments: echoed to the log, and they don't stop a running capture. Use them to annotate tests.
- Codec: `hd::ir::encodeFrame`, `encodeBurst`, `decodeFrames`, `summarize` in [`hd_ir.h`](../lib/hdcore/src/hd_ir.h), tested in [`test/test_native_ir`](../test/test_native_ir/test_main.cpp) against real captured frames.
