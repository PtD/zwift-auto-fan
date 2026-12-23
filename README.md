# Zwift auto fan

A fan that follows your effort in Zwift. A Python app on the PC reads the current
wattage from the Zwift window (screen capture + OpenCV OCR), maps it to a fan level
0–3 and sends it over Bluetooth LE to an ESP32. The ESP32 switches one of three relays,
each feeding one tap of the fan winding. A custom PCB carries the mains side and the relays.

```
Zwift window ──capture──> OCR ──avg of last 5──> level 0..3 ──BLE──> ESP32 ──> 3 relays ──> fan taps
   (python/)                                                          (esp32/)   (hw/)
```

| Level | Condition (rolling average of the last 5 readings) | Fan |
|---|---|---|
| `0` | below 0.3 × FTP | off |
| `1` | up to 0.9 × FTP | relay 1 (low) |
| `2` | up to 1.3 × FTP | relay 2 |
| `3` | above 1.3 × FTP | relay 3 (high) |

A stopped fan starts only after the readings (not the average) have stayed at or above
0.3 × FTP for 10 s; the lower readings still in the average are then replaced with the
latest one. A running fan stops 15 s after the average is below 0.3 × FTP and there is no
power. Any reading above 0 W cancels that timer, so light pedalling keeps the fan on.

## Folders

| Folder | Contents |
|---|---|
| `python/` | The PC application, helper tools, OCR model and its training data labels. |
| `esp32/` | PlatformIO firmware for the ESP32 (BLE server and relay control). |
| `hw/` | KiCad project: schematic, PCB, custom symbols and footprints. |
| `opencv-training/` | Zwift screenshots used to train the digit classifier. |

Specifications the code was written from: `SPEC-python.md`, `SPEC-eps32.md`, `SPEC-hw.md`.
`hw/design-intake.md` has the hardware design evidence.

## `python/` — PC application

Windows only (it uses win32 and Windows Graphics Capture). Written for Python 3.12.

### Setup

```powershell
cd python
.\setup-venv.ps1                  # creates .venv and installs dependencies.txt
```

`setup-venv.ps1 -Python <path>` picks a specific interpreter. Run every script with
`.\.venv\Scripts\python.exe <script>.py`.

### Scripts

| Script | Purpose |
|---|---|
| `zwift_fan.py` | **The application.** Captures Zwift every 5 s, reads the wattage, sends the fan level over BLE. |
| `ocr-monitor.py` | Small always-on-top window showing the wattage as the OCR reads it. Use it to check the OCR. |
| `fan_test.py` | Bench test of the fan: sends off, 1, 2, 3 (15 s each) and then off. No Zwift needed. |
| `wgc-capture-test.py` | Compares Windows Graphics Capture with a plain screen grab while Zwift is covered. |
| `gather-training-samples.py` | Saves screenshots and crops from a running Zwift to build new training data. |
| `train_classifier.py` | Trains the digit classifier from `labels.csv` and writes `digit_model.xml`. |

Modules (not run directly): `zwift_capture.py` (window lookup and capture),
`power_ocr.py` (wattage segmentation and digit classifier).

Data: `digit_model.xml` (trained SVM), `labels.csv` (ground truth for the training images).

#### `zwift_fan.py`

```powershell
.\.venv\Scripts\python.exe zwift_fan.py --dry-run        # no Bluetooth, prints what would be sent
.\.venv\Scripts\python.exe zwift_fan.py                  # live
.\.venv\Scripts\python.exe zwift_fan.py --ftp 260
```

Options: `--ftp` (default 240), `--device` (BLE name, default `ZwiftFan`), `--char-uuid`,
`--title` (window title, default `Zwift`), `--interval` (default 5 s),
`--capture wgc|screen`, `--model`, `--dry-run`. Defaults are the constants at the top of
the script. A command is sent every cycle, and `0` is sent when the app exits. An
unreadable frame counts as 0 W in the average. Stop with Ctrl+C.

`--capture wgc` (default) captures the window itself, so it works when other windows cover
Zwift. On older Windows 10 builds the yellow capture border may show, which does not
affect the result. `--capture screen` grabs the screen rectangle, so Zwift must not be covered.

#### `ocr-monitor.py`

```powershell
.\.venv\Scripts\python.exe ocr-monitor.py [--interval 1] [--title Zwift] [--capture wgc|screen]
```

Close the window to quit.

#### `fan_test.py`

```powershell
.\.venv\Scripts\python.exe fan_test.py
```

Connects to `ZwiftFan`, steps through 0, 1, 2, 3 with 15 s each, prints the value read
back from the characteristic, then sends 0. The connection is kept open for the whole run,
because the firmware opens all relays when the client disconnects. A readback of `0`
right after a change from one speed to another can be the 300 ms break-before-make gap.

#### `gather-training-samples.py` and `train_classifier.py`

To improve the OCR:

1. Run `gather-training-samples.py [--interval 5] [--out DIR]` while riding. It saves the
   whole window and the free-ride and ERG crops. Keep a mix of power values, backgrounds
   and non-riding screens (menus, pause), which serve as negatives.
2. Copy the images into `opencv-training/` and add a row per file to `python/labels.csv`
   (`file,region,value,frame`; an empty value means no reading).
3. Run `train_classifier.py [--no-cv]`. It prints a cross-validation report and rewrites
   `digit_model.xml`.

Training image names: `z<n>.png` free ride, `zz<n>.png` ERG, `n-z<n>.png` and
`nn-z<n>.png` negatives.

#### `wgc-capture-test.py`

```powershell
.\.venv\Scripts\python.exe wgc-capture-test.py [--title Zwift] [--out DIR]
```

Put a window on top of Zwift first. It saves one image from each method and the OCR result
for each. Output goes to `python/wgc-test/`.

## `esp32/` — firmware

PlatformIO project (`esp32dev`, Arduino framework, platform `espressif32@6.10.0`).
Source: `src/main.cpp`; settings: `include/config.h`.

- BLE device `ZwiftFan`, service `5a7f0001-6c0e-4b7e-9b3b-2f1e5d0c7a10`, characteristic
  `5a7f0002-6c0e-4b7e-9b3b-2f1e5d0c7a10` (write, write without response, read = current level).
- Accepts the ASCII characters `'0'`–`'3'` or the raw bytes 0–3. Anything else is ignored.
- Relays on GPIO 25, 26, 27, active low (`RELAY_ACTIVE_LOW` in `config.h`). Only one relay is
  closed at a time, with a 300 ms gap when switching (`SWITCH_GAP_MS`).
- Failsafe: all relays open when the client disconnects and when no valid command arrived
  for 30 s (`COMMAND_TIMEOUT_MS`).

Build and flash from VS Code with the PlatformIO extension, or:

```powershell
cd esp32
pio run                      # build
pio run -t upload            # flash over USB
pio device monitor           # serial monitor, 115200 baud
```

## `hw/` — PCB

KiCad project `zwift-fan.kicad_pro` (`.kicad_sch`, `.kicad_pcb`). Custom symbols and
footprints are in `lib/`. `zwift-fan.png` and `placement-checkpoint.png` are previews.

- 220 V mains in on terminal J1, through a fuse and a varistor, into an Aimtec AMEL3-5SVZ
  AC-DC module (5 V).
- An ESP32-DevKitC (38 pin) plugs into female headers and is powered from the board's 5 V.
- An L293D drives three HF46F relays. Each relay switches the fused live line to one fan tap
  on terminal J3 (neutral plus taps 1–3).
- 2 layers, 1.6 mm, 103 × 84 mm (per the enclosure work; the KiCad outline should be
  re-checked).

**Safety:** this board switches mains voltage. Creepage and clearance were not verified by any
tool, and the mains class clearance in KiCad is only 0.5 mm. Review it by hand, and keep it in a
closed enclosure. Details are in `SPEC-hw.md` under Status.
