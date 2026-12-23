"""Check whether Windows Graphics Capture can grab the Zwift window while it is covered.

Grabs the window twice, once with Windows Graphics Capture (WGC) and once with a
plain screen grab (mss, the method used so far), saves both as PNG and runs the
OCR on each.

Test: start Zwift (or any window titled "Zwift"), put another window on top of
it, then run this script. WGC should show the Zwift picture, the screen grab the
covering window.

Usage: python wgc-capture-test.py [--title Zwift] [--out DIR]
"""
import argparse
import threading
from pathlib import Path

import cv2
import mss

import power_ocr as ocr
import zwift_capture as cap

HERE = Path(__file__).resolve().parent


def grab_wgc(hwnd, timeout=5.0):
    """One frame of the window via Windows Graphics Capture, as BGR, or None."""
    from windows_capture import WindowsCapture

    got = {}
    done = threading.Event()
    capture = WindowsCapture(window_hwnd=hwnd, cursor_capture=False, draw_border=False)

    @capture.event
    def on_frame_arrived(frame, control):
        got["bgr"] = frame.frame_buffer[:, :, :3].copy()
        done.set()
        control.stop()

    @capture.event
    def on_closed():
        done.set()

    control = capture.start_free_threaded()
    done.wait(timeout)
    try:
        control.stop()
        control.wait()
    except Exception:
        pass
    return got.get("bgr")


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--title", default="Zwift")
    ap.add_argument("--out", type=Path, default=HERE / "wgc-test")
    ap.add_argument("--model", type=Path, default=HERE / "digit_model.xml")
    args = ap.parse_args()

    cap.enable_dpi_awareness()
    args.out.mkdir(parents=True, exist_ok=True)
    model = ocr.DigitModel.load(args.model)
    hwnd = cap.find_window(args.title)
    if hwnd is None:
        raise SystemExit(f"window '{args.title}' not found (or minimized)")

    with mss.MSS() if hasattr(mss, "MSS") else mss.mss() as sct:
        screen = cap.to_bgr(cap.grab_window(sct, args.title))
    wgc = grab_wgc(hwnd)

    for name, img in (("screen-grab", screen), ("wgc", wgc)):
        if img is None:
            print(f"{name:12} no frame received")
            continue
        path = args.out / f"{name}.png"
        cv2.imwrite(str(path), img)
        print(f"{name:12} {img.shape[1]}x{img.shape[0]}  OCR: {ocr.read_power(img, model)}  -> {path}")


if __name__ == "__main__":
    main()
