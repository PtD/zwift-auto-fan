"""Small always-on-top window showing the wattage read from the Zwift window.

Captures the Zwift window every second, runs it through the OCR (power_ocr +
digit_model.xml) and shows the result. Close the window to quit.

Usage: python ocr-monitor.py [--interval 1] [--title Zwift] [--model digit_model.xml]
"""
import argparse
import threading
import time
import tkinter as tk
from pathlib import Path

import power_ocr as ocr
import zwift_capture as cap

HERE = Path(__file__).resolve().parent


class Reading:
    """Latest result shared between the capture thread and the UI."""

    def __init__(self):
        self.lock = threading.Lock()
        self.text = "..."
        self.detail = "starting"

    def set(self, text, detail):
        with self.lock:
            self.text, self.detail = text, detail

    def get(self):
        with self.lock:
            return self.text, self.detail


def capture_loop(args, source, model, reading, stop):
    while not stop.is_set():
        started = time.monotonic()
        try:
            frame = source.frame()
            if frame is None:
                reading.set("--", f"no '{args.title}' window")
            else:
                t0 = time.monotonic()
                watts = ocr.read_power(frame, model)
                ms = (time.monotonic() - t0) * 1000
                if watts is None:
                    reading.set("--", f"no reading ({ms:.0f} ms)")
                else:
                    reading.set(f"{watts} W", f"ok ({ms:.0f} ms)")
        except Exception as exc:  # keep running whatever happens
            reading.set("err", str(exc)[:40])
        stop.wait(max(0.0, args.interval - (time.monotonic() - started)))


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--interval", type=float, default=1.0, help="seconds between captures")
    ap.add_argument("--title", default="Zwift", help="exact title of the Zwift window")
    ap.add_argument("--model", type=Path, default=HERE / "digit_model.xml")
    ap.add_argument("--capture", choices=("wgc", "screen"), default="wgc",
                    help="wgc: Windows Graphics Capture (works when Zwift is covered); screen: plain screen grab")
    args = ap.parse_args()

    cap.enable_dpi_awareness()
    model = ocr.DigitModel.load(args.model)
    reading = Reading()
    stop = threading.Event()
    source = cap.make_source(args.capture, args.title)
    threading.Thread(target=capture_loop, args=(args, source, model, reading, stop), daemon=True).start()

    root = tk.Tk()
    root.title("Zwift power")
    root.geometry("200x50")
    root.resizable(False, False)
    root.attributes("-topmost", True)
    value = tk.Label(root, text="...", font=("Segoe UI", 20, "bold"))
    value.pack(side="left", expand=True, fill="both")
    detail = tk.Label(root, text="", font=("Segoe UI", 7), fg="gray40", wraplength=70, justify="left")
    detail.pack(side="right", padx=4)

    def refresh():
        text, info = reading.get()
        value.config(text=text, fg="black" if text.endswith("W") else "gray50")
        detail.config(text=info)
        root.after(200, refresh)

    def close():
        stop.set()
        source.close()
        root.destroy()

    root.protocol("WM_DELETE_WINDOW", close)
    refresh()
    root.mainloop()


if __name__ == "__main__":
    main()
