#pragma once
// ---- ZwiftFan firmware configuration ---------------------------------------

// BLE
#define BLE_DEVICE_NAME      "ZwiftFan"
#define BLE_SERVICE_UUID     "5a7f0001-6c0e-4b7e-9b3b-2f1e5d0c7a10"
// Writable characteristic: one byte, '0'..'3' (ASCII) or 0x00..0x03. Read returns the current level.
#define BLE_CHARACTERISTIC_UUID "5a7f0002-6c0e-4b7e-9b3b-2f1e5d0c7a10"

// Relays: index 0 = fan speed 1 (low) ... index 2 = speed 3 (high). One tap of the fan winding each.
// GPIO 25/26/27 are not boot-strapping pins, so they stay quiet while the chip starts.
static const int RELAY_PINS[3] = {25, 26, 27};

// Opto-isolated relay boards usually switch ON when the input is pulled LOW.
// Set to false for boards that switch ON with a HIGH input. VERIFY WITH YOUR BOARD.
#define RELAY_ACTIVE_LOW     true

// Break-before-make: a closed relay opens, and the next one closes only after this gap.
#define SWITCH_GAP_MS        300

// All relays open if no valid command arrives for this long (the PC app sends every 5 s).
#define COMMAND_TIMEOUT_MS   30000
