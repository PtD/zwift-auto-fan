# Objective

Write an ESP-WROOM-32 firmware that switches 3 relays based on Bluetooth commands

# Mode of operation

- The Bluetooth device is named ZwiftFan
- The commands are received with GATT ; you can decide the service and characteristic details
- It's output are 3 relays, each relay is attached to one of the windings of a fan
- It accepts single byte commands, targeting different fan speeds. 0 means fan is off, 3 means that the fan should run at the highest power.
- Every other value is ignored

# Target IDE

The project should be using PlatformIO

# Location

Firmware project location is ./esp32

# Build & deploy chain
Don't install anything without asking. You can use VS Code with PlatformIO plugin, that is already installed (at d:\softdev\VSCode, profile  PlatformIO).

# Clarifications

- Fan wiring: one winding with several taps, each relay feeds one tap. Relays are therefore **exclusive**: only one is ever closed (cumulative switching would short parts of the winding).
- Command 0 = all relays open; 1, 2, 3 = relay 1, 2, 3 closed (speed low to high).
- Break-before-make: when the speed changes, the closed relay opens first and the new one closes only after a 300 ms gap (constant). All relays are open at boot, and the pins are driven to the "off" level before they are enabled as outputs.
- Relay pins: GPIO 25, 26, 27 (relay 1, 2, 3). Relay polarity is a constant (default active-LOW, typical for opto-isolated relay boards): the relays must be verified against the actual board.
- Commands are accepted as the ASCII characters '0'..'3' (what the Python app sends) or as raw bytes 0x00..0x03. Anything else, including writes longer than one byte, is ignored.
- Failsafe: all relays open when the BLE client disconnects, and when no valid command has arrived for 30 s (constant; the Python app sends every 5 s).
- BLE: Arduino built-in BLE library (already installed with the PlatformIO ESP32 framework), custom service and characteristic UUIDs (see the firmware config), advertised as "ZwiftFan"; the characteristic supports write, write-without-response and read (current level).
- Build only: compile with the installed PlatformIO (platform espressif32 6.10.0, board esp32dev); flashing is done by the user.
