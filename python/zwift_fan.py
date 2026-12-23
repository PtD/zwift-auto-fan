"""Zwift auto fan: read the wattage from the Zwift window and drive a BLE fan.

Every INTERVAL seconds (5): capture the Zwift window, OCR the wattage, average the
last 5 readings (an unreadable frame counts as 0 W), pick a fan level and write
it as ASCII text to the fan's BLE characteristic:

    avg <  0.3 * FTP          -> '0'
    avg <= 0.9 * FTP          -> '1'
    avg <= 1.3 * FTP          -> '2'
    avg >  1.3 * FTP          -> '3'

Switching on and off is delayed:
  - a stopped fan starts only after the readings (not the average) have stayed at
    or above 0.3 * FTP for 10 seconds. The readings below that still in the average
    are then replaced with the latest one;
  - a running fan keeps its level for another 15 seconds once the average calls
    for '0' and there is no power. Any reading above 0 W cancels that timer.

The command is sent every cycle. The fan is switched off ('0') when the app exits.

Usage: python zwift_fan.py [--ftp 240] [--device ZwiftFan] [--char-uuid UUID]
                           [--interval 5] [--capture wgc|screen] [--dry-run]
--dry-run skips Bluetooth entirely (prints what would be sent).
"""
import argparse
import asyncio
import time
from collections import deque
from datetime import datetime
from pathlib import Path

from bleak import BleakClient, BleakScanner

import power_ocr as ocr
import zwift_capture as cap

# ---- Configuration constants -------------------------------------------------
FTP = 240                       # functional threshold power, watts
BLUETOOTH_DEVICE_NAME = "ZwiftFan"
CHARACTERISTIC_UUID = "5a7f0002-6c0e-4b7e-9b3b-2f1e5d0c7a10"   # ESP32 firmware (esp32/include/config.h)
ZWIFT_WINDOW_TITLE = "Zwift"
INTERVAL_SECONDS = 5.0
CAPTURE_METHOD = "wgc"          # "wgc" works when Zwift is covered by other windows, "screen" does not
AVERAGE_SAMPLES = 5
ON_DELAY_SECONDS = 10.0         # sustained activity needed to start a stopped fan
OFF_DELAY_SECONDS = 15.0        # extra run time before a running fan stops
# -----------------------------------------------------------------------------

HERE = Path(__file__).resolve().parent


def fan_level(avg, ftp):
    if avg < 0.3 * ftp:
        return 0
    if avg <= 0.9 * ftp:
        return 1
    if avg <= 1.3 * ftp:
        return 2
    return 3


class FanController:
    """Rolling average of the readings and the fan level, with the on and off delays."""

    SLACK = 0.5     # samples are not exactly INTERVAL apart; don't slip a whole cycle

    def __init__(self, ftp):
        self.ftp = ftp
        self.level = 0
        self.window = deque(maxlen=AVERAGE_SAMPLES)
        self.average = 0.0
        self.active_since = None    # first reading of the current uninterrupted activity
        self.idle_since = None      # fan on: start of the stop timer

    def update(self, watts, now):
        """watts: latest reading (None if unreadable), now: seconds. Returns the fan level."""
        self.window.append(watts if watts is not None else 0)
        if watts is None or watts < 0.3 * self.ftp:
            self.active_since = None
        elif self.active_since is None:
            self.active_since = now
        active = (self.active_since is not None
                  and now - self.active_since >= ON_DELAY_SECONDS - self.SLACK)

        if self.level == 0 and active:
            # Replace the idle readings left in the history with the latest one,
            # so that the average doesn't lag behind.
            filled = [w if w >= 0.3 * self.ftp else watts for w in self.window]
            self.window.clear()
            self.window.extend(filled)

        self.average = sum(self.window) / len(self.window)
        target = fan_level(self.average, self.ftp)
        if self.level == 0:
            if active:
                self.level = target
                self.idle_since = None
            return self.level

        if target > 0:
            self.level = target
        if target > 0 or (watts is not None and watts > 0):
            self.idle_since = None          # any pedalling cancels the stop timer
        elif self.idle_since is None:
            self.idle_since = now
        elif now - self.idle_since >= OFF_DELAY_SECONDS - self.SLACK:
            self.idle_since = None
            self.level = 0
        return self.level


def read_zwift_power(source, model):
    """Capture + OCR in one go (runs in a worker thread). Returns (watts or None, status)."""
    frame = source.frame()
    if frame is None:
        return None, "no window"
    return ocr.read_power(frame, model), "ok"


class Fan:
    """BLE connection to the fan; reconnects when needed."""

    def __init__(self, name, char_uuid, dry_run):
        self.name, self.char_uuid, self.dry_run = name, char_uuid, dry_run
        self.client = None
        self.response = True

    async def _connect(self):
        device = await BleakScanner.find_device_by_name(self.name, timeout=8.0)
        if device is None:
            raise RuntimeError(f"device '{self.name}' not found")
        client = BleakClient(device, timeout=10.0)
        await client.connect()
        char = client.services.get_characteristic(self.char_uuid)
        if char is None:
            await client.disconnect()
            raise RuntimeError(f"characteristic {self.char_uuid} not found on the device")
        self.response = "write" in char.properties
        self.client = client
        print(f"  connected to {device.name} ({device.address})")

    async def send(self, level):
        if self.dry_run:
            return "dry-run"
        try:
            if self.client is None or not self.client.is_connected:
                await self._connect()
            await self.client.write_gatt_char(self.char_uuid, str(level).encode("ascii"),
                                              response=self.response)
            return "sent"
        except Exception as exc:
            self.client = None
            return f"BLE error: {exc}"

    async def close(self):
        if self.client is not None and self.client.is_connected:
            await self.client.disconnect()


async def run(args):
    cap.enable_dpi_awareness()
    model = ocr.DigitModel.load(args.model)
    source = cap.make_source(args.capture, args.title)
    fan = Fan(args.device, args.char_uuid, args.dry_run)
    controller = FanController(args.ftp)
    loop = asyncio.get_running_loop()
    print(f"FTP {args.ftp:g} W, thresholds {0.3 * args.ftp:.0f} / {0.9 * args.ftp:.0f} / {1.3 * args.ftp:.0f} W, "
          f"every {args.interval:g}s{' (dry run)' if args.dry_run else ''}. Ctrl+C to stop.")
    try:
        while True:
            started = time.monotonic()
            watts, status = await loop.run_in_executor(None, read_zwift_power, source, model)
            level = controller.update(watts, started)
            result = await fan.send(level)
            shown = (f"{watts} W" if watts is not None
                     else "-- (no window)" if status == "no window" else "-- (no reading)")
            print(f"{datetime.now():%H:%M:%S}  read {shown:<18} avg {controller.average:6.1f} W  level {level}  {result}")
            await asyncio.sleep(max(0.0, args.interval - (time.monotonic() - started)))
    finally:
        if not args.dry_run:
            await fan.send(0)       # best effort: switch the fan off on exit
        await fan.close()
        source.close()


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--ftp", type=float, default=FTP)
    ap.add_argument("--device", default=BLUETOOTH_DEVICE_NAME, help="BLE device name")
    ap.add_argument("--char-uuid", default=CHARACTERISTIC_UUID, help="GATT characteristic UUID")
    ap.add_argument("--title", default=ZWIFT_WINDOW_TITLE)
    ap.add_argument("--interval", type=float, default=INTERVAL_SECONDS)
    ap.add_argument("--capture", choices=("wgc", "screen"), default=CAPTURE_METHOD,
                    help="wgc: Windows Graphics Capture (works when Zwift is covered); screen: plain screen grab")
    ap.add_argument("--model", type=Path, default=HERE / "digit_model.xml")
    ap.add_argument("--dry-run", action="store_true", help="do not use Bluetooth")
    args = ap.parse_args()
    if not args.dry_run and not args.char_uuid:
        ap.error("CHARACTERISTIC_UUID is not set: edit zwift_fan.py or pass --char-uuid "
                 "(or use --dry-run)")
    try:
        asyncio.run(run(args))
    except KeyboardInterrupt:
        print("\nStopped.")


if __name__ == "__main__":
    main()
