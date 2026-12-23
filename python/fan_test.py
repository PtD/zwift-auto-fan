import asyncio
from datetime import datetime
from bleak import BleakClient, BleakScanner

NAME = "ZwiftFan"
CHAR = "5a7f0002-6c0e-4b7e-9b3b-2f1e5d0c7a10"
STEPS = [0, 1, 2, 3]
HOLD = 15.0


def log(msg):
    print(f"{datetime.now():%H:%M:%S}  {msg}", flush=True)


async def main():
    dev = await BleakScanner.find_device_by_name(NAME, timeout=10.0)
    if dev is None:
        raise SystemExit(f"device '{NAME}' not found")
    async with BleakClient(dev, timeout=10.0) as c:
        char = c.services.get_characteristic(CHAR)
        resp = "write" in char.properties
        log(f"connected to {dev.name} ({dev.address})")
        for level in STEPS:
            await c.write_gatt_char(CHAR, str(level).encode("ascii"), response=resp)
            try:
                rb = (await c.read_gatt_char(CHAR)).decode("ascii", "replace")
            except Exception as e:
                rb = f"read failed: {e}"
            log(f"sent {level}  (readback: {rb!r}) - holding {HOLD:g}s")
            await asyncio.sleep(HOLD)
        await c.write_gatt_char(CHAR, b"0", response=resp)
        log("test done, sent 0 (off)")


asyncio.run(main())
