"""Gather OCR training samples from a running Zwift window.

Every INTERVAL seconds the script captures the Zwift window and saves, into
the output directory (default ./samples next to this script):

  <stamp>.png        the whole window (same kind of image as opencv-training/)
  <stamp>-free.png   crop of the "Free ride" power area (upper left)
  <stamp>-erg.png    crop of the "ERG" power area (upper middle)

Label/sort the files afterwards (see labels.csv / train_classifier.py). Keep a
mix of power values (especially digits 2-9), backgrounds, and non-riding
screens (menus, pause, loading) for negatives.

Requires the packages in dependencies.txt.
Usage:    python gather-training-samples.py [--interval 5] [--out DIR] [--title Zwift]
Stop with Ctrl+C.

Note: the capture is a screen grab of the window's rectangle, so the Zwift
window must be visible and not covered by other windows.
"""
import argparse
import time
from datetime import datetime
from pathlib import Path

import mss
import mss.tools
import numpy as np

import power_ocr as ocr
import zwift_capture as cap


def save_crop(frame_bgra, region, path):
    crop = np.ascontiguousarray(ocr.crop_region(frame_bgra, region)[:, :, 2::-1])  # BGRA -> RGB
    mss.tools.to_png(crop.tobytes(), (crop.shape[1], crop.shape[0]), output=str(path))


def main():
    default_out = Path(__file__).resolve().parent / "samples"
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--interval", type=float, default=5.0, help="seconds between captures (default 5)")
    ap.add_argument("--out", type=Path, default=default_out, help="output directory")
    ap.add_argument("--title", default="Zwift", help="exact title of the Zwift window")
    args = ap.parse_args()

    cap.enable_dpi_awareness()
    args.out.mkdir(parents=True, exist_ok=True)
    print(f"Saving to {args.out} every {args.interval:g}s. Ctrl+C to stop.")

    count = 0
    warned = False
    with getattr(mss, "MSS", mss.mss)() as sct:  # MSS in newer mss, mss() in older
        try:
            while True:
                started = time.monotonic()
                shot = cap.grab_window(sct, args.title)
                if shot is None:
                    if not warned:
                        print(f"Window '{args.title}' not found, minimized or off screen; waiting...")
                        warned = True
                else:
                    warned = False
                    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
                    mss.tools.to_png(shot.rgb, shot.size, output=str(args.out / f"{stamp}.png"))
                    frame = np.asarray(shot)  # BGRA
                    for name in ocr.REGIONS:
                        save_crop(frame, name, args.out / f"{stamp}-{name}.png")
                    count += 1
                    print(f"[{count}] {stamp} ({shot.width}x{shot.height})")
                time.sleep(max(0.0, args.interval - (time.monotonic() - started)))
        except KeyboardInterrupt:
            print(f"\nStopped. {count} sample(s) saved in {args.out}")


if __name__ == "__main__":
    main()
