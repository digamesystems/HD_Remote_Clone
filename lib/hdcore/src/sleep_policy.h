// SPDX-License-Identifier: GPL-2.0-or-later
#pragma once
// When the handheld may go into deep sleep, and which keys woke it. No
// hardware here: the firmware says each loop whether the board is quiet, and
// does the sleeping itself (esp_deep_sleep_start with ext1 wake on the keys).
//
// Quiet means nothing to send or show and nothing in progress: the key logic
// idle (no arrow, no release tail, no green window, not in setup mode), no key
// held, no serial command half typed, no capture or sniff running. The board
// sleeps once it has stayed quiet for idleMs. The green window (10 s) and setup
// mode (30 s) keep it awake by themselves, since their LED is lit.
//
// Sleeping is off unless the board's stored setting turns it on: a board on
// USB alone (bench, bridge) keeps its serial console. John's preference
// (2026-11-24, docs/HARDWARE.md): a handheld with a cell always sleeps when
// idle; rev 1 can't tell whether USB is present, so the setting decides.

#include <cstdint>

namespace hd {
namespace power {

struct SleepConfig {
  // Off on a new board during development, for cleaner debug output (decided
  // 2026-12-16, John). `sleep on` turns it on for a board that runs on its cell.
  bool enabled = false;
  // 2 s, for now (decided 2026-12-16, John). Short, because awake costs ~50 mA
  // against a ~15 uA sleep, and HARDWARE.md's battery estimate assumes ~0.7 s
  // awake per press. Changed with `sleep idle <ms>`.
  uint32_t idleMs = 2000;
};

constexpr uint32_t kMinIdleMs = 500;
constexpr uint32_t kMaxIdleMs = 600000;  // 10 min

class SleepPolicy {
 public:
  SleepConfig& config() { return cfg_; }
  const SleepConfig& config() const { return cfg_; }

  // Something happened (a key, serial input): the idle time starts again.
  void activity(uint32_t now) { quietSince_ = now; }

  // Call every loop. True when the board should sleep now: enabled, and quiet
  // for at least idleMs. Not quiet restarts the idle time.
  bool update(uint32_t now, bool quiet) {
    if (!quiet) quietSince_ = now;
    return cfg_.enabled && now - quietSince_ >= cfg_.idleMs;
  }

 private:
  SleepConfig cfg_;
  uint32_t quietSince_ = 0;
};

// GPIO bit mask (bit n = GPIO n) of the given pins, for ext1 wake.
inline uint64_t pinMask(const uint8_t* pins, int n) {
  uint64_t m = 0;
  for (int i = 0; i < n; i++) m |= uint64_t(1) << pins[i];
  return m;
}

// The ext1 wake status (bit n = GPIO n was high) as a key mask: bit i set when
// pins[i] woke the chip.
inline uint8_t keysFromWakeMask(uint64_t gpioMask, const uint8_t* pins, int n) {
  uint8_t keys = 0;
  for (int i = 0; i < n && i < 8; i++)
    if (gpioMask & (uint64_t(1) << pins[i])) keys |= static_cast<uint8_t>(1u << i);
  return keys;
}

}  // namespace power
}  // namespace hd
