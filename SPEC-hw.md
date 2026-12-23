# Objective

Design an ESP-WROOM-32 circuit that controls fan speed via 3 relays

# Mode of operation

- Power source: 220V AC mains voltage
- 220VAC is converted to 5VDC by AMEOFL5-5S480HALPZ
- ESP-WROOM-32 is powered by 3.3V from LD1117AS33
- Relays 5V control voltage (HF46F/005-HS1T) are switched by an L293D IC
- L293D is powered directly by the 5VDC
- ESP32 control pins - check the esp32 project
- The usual components safeguarding the mains voltage

# Output
The target is a KiCAD project (both schematic and PCB layout)

# Restrictions
- For any additional components prefer widely available options.
- Prefer SMD for resistors, transistors, capacitors, but not smaller than 1206 / SOT-23 / SOT-223

# Design decisions (agreed during the KiCAD build, 2026-12-15 / 2026-12-16)

These decisions refine or override the lines above. The project is in `hw/zwift-fan/`;
`hw/zwift-fan/design-intake.md` holds the supporting evidence and the layout-physics gate.

## Changes to the original spec

- **AC-DC module:** the AMEOFL5-5S480HALPZ is replaced by the Aimtec AMEL3-5SVZ, to minimize
  components and space. Its external parts (47 uF 400 V capacitors, bleeder and filter
  resistors, CY1, L1, C3, the dummy load and the separate 1 A fuse) are removed.
- **3.3 V regulator:** the LD1117AS33 is dropped. The ESP32 is a 38-pin ESP32-DevKitC dev
  board, plugged into female headers (row spacing 25.4 mm) and programmed over its own USB.
  It is powered from the board's 5 V into VIN through a Schottky diode (D1), so no second
  USB supply is needed. The DevKitC pinout was assumed to be the Espressif DevKitC V4 and
  is not confirmed.

## Relays and control

- One relay per fan speed tap (three taps), interlocked in firmware: only one relay is on
  at a time, and no relay on means speed 0.
- Control pins come from `esp32/include/config.h`: GPIO 25, 26, 27, active low.
- The L293D sinks each relay coil (coil between +5 V and the L293D output), so GPIO low
  means relay on. A pin that floats at boot leaves the relay off.
- Each coil has a Schottky flyback diode (D3 to D5) and each L293D input has a pull-up to
  +5 V (R5 to R7).

## Mains side

- Mains enters on a 2-position screw terminal (J1). The live line passes through a 2 A
  5x20 mm fuse (F2) before everything else. The fan draws 0.5 A.
- A varistor (RV1) sits across live and neutral. The nearest footprint is a 15.5 mm disc,
  because KiCad has no 14 mm one.
- The fan connects to a 4-position screw terminal (J3): neutral plus the three speed taps.
- The F2 footprint is a custom copy of the Schurter 5x20 holder whose 2.7 mm locating
  hole is a plated, numbered hole, so the Specctra autorouter export accepts it.

## Board and layout

- 2 layers, 1.6 mm, 100 x 80 mm, JLCPCB rules.
- Placement was accepted before routing. Mains parts and terminals are on the left and
  bottom, low-voltage and relay parts on the right.
- Mains tracks were routed by hand with wide copper and locked: 2.0 mm for L_IN and N,
  1.5 mm for L_FUSED and the three taps.
- Netclasses (track width / clearance): Mains 1.5 / 0.5 mm, Power5V 1.0 / 0.3 mm,
  Coil 0.6 / 0.3 mm, Signal 0.4 / 0.25 mm. Wide traces were requested.
- The low-voltage nets were autorouted with Freerouting 2.6.0.
- A bottom-layer GND pour covers the low-voltage side only. It starts at y = 22.86 mm so
  that no copper sits under the DevKitC antenna, which lies between the two pin rows at
  the top. No pour runs across the mains area.
- Test points: only TP1 (+5 V) and TP2 (GND) remain. TP3 to TP9 (3V3, GPIO and coil nets)
  were deleted so their routes would not cross the antenna area.

## Status

- ERC: 0 errors, 0 warnings. DRC on the saved board: 0 errors, 0 unconnected items.
- Layout-physics gate: not fully passed. The L293D decoupling capacitors (C6, C7) are about
  4 mm from the supply pins with a 17 mm ground return, accepted as is. The antenna keepout
  size is not checked against the DevKitC datasheet. Test access is incomplete.
- Mains creepage and clearance are not verified by any tool. The Mains class clearance is
  only 0.5 mm; a real 220 V design needs at least 3 mm between mains and low-voltage
  copper. A hand review is required before anything is built.
- To verify against the real parts: DevKitC pinout, HF46F, RV1 and AMEL3-5SVZ footprints.
  No LCSC part numbers are selected yet.
- Obsolete library files to delete by hand from `hw/zwift-fan/lib/zwift_fan.pretty/`:
  `AMEOFL5-5S480HALPZ.kicad_mod` and
  `Fuseholder_Cylinder-5x20mm_Schurter_0031_8201_Horizontal_Open_MH.kicad_mod`.
