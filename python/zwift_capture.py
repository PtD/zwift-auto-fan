"""Locate and capture the Zwift window (Windows).

Two frame sources, both with `.frame()` -> BGR numpy array or None, and `.close()`:

  WgcGrabber     Windows Graphics Capture: gets the window's own rendering, so it
                 works even when other windows cover Zwift. (default)
  ScreenGrabber  plain screen grab of the window's rectangle (mss): whatever is on
                 top of Zwift ends up in the picture.
"""
import ctypes
import itertools
import threading
import time

import mss
import numpy as np
import win32gui


def enable_dpi_awareness():
    """Make window rectangles and screen grabs use the same physical pixels."""
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(2)
    except Exception:
        try:
            ctypes.windll.user32.SetProcessDPIAware()
        except Exception:
            pass


def find_window(title):
    """hwnd of a visible, non-minimized window titled exactly `title`, or None."""
    found = []

    def visit(hwnd, _):
        if (win32gui.IsWindowVisible(hwnd) and not win32gui.IsIconic(hwnd)
                and win32gui.GetWindowText(hwnd) == title):
            found.append(hwnd)

    win32gui.EnumWindows(visit, None)
    return found[0] if found else None


def window_rect(hwnd, sct):
    """Window rectangle clamped to the virtual screen, as an mss region dict."""
    left, top, right, bottom = win32gui.GetWindowRect(hwnd)
    virtual = sct.monitors[0]
    left = max(left, virtual["left"])
    top = max(top, virtual["top"])
    right = min(right, virtual["left"] + virtual["width"])
    bottom = min(bottom, virtual["top"] + virtual["height"])
    if right - left < 200 or bottom - top < 200:
        return None
    return {"left": left, "top": top, "width": right - left, "height": bottom - top}


def grab_window(sct, title):
    """Screen grab of the window as an mss ScreenShot (BGRA), or None if not available."""
    hwnd = find_window(title)
    rect = window_rect(hwnd, sct) if hwnd else None
    return sct.grab(rect) if rect else None


def to_bgr(shot):
    """mss ScreenShot -> contiguous BGR numpy array."""
    return np.ascontiguousarray(np.asarray(shot)[:, :, :3])


class ScreenGrabber:
    def __init__(self, title):
        self.title = title

    def frame(self):
        with getattr(mss, "MSS", mss.mss)() as sct:
            shot = grab_window(sct, self.title)
        return to_bgr(shot) if shot is not None else None

    def close(self):
        pass


class WgcGrabber:
    """Keeps a Windows Graphics Capture session on the Zwift window and serves the latest frame.

    Frames arrive at most every `interval_ms`, and only when the window content changes.
    """

    def __init__(self, title, interval_ms=1000):
        self.title = title
        self.interval_ms = interval_ms
        self._lock = threading.Lock()
        self._hwnd = None
        self._control = None
        self._closed = threading.Event()
        self._first = threading.Event()
        self._frame = None
        self._time = 0.0

    def _start(self, hwnd):
        from windows_capture import WindowsCapture

        self._stop()
        self._closed.clear()
        self._first.clear()
        with self._lock:
            self._frame = None
        def on_frame_arrived(frame, control):
            # Throttle here too: without minimum_update_interval frames come at up to 60 fps.
            if time.monotonic() - self._time < self.interval_ms / 1000.0 and self._frame is not None:
                return
            bgr = frame.frame_buffer[:, :, :3].copy()
            with self._lock:
                self._frame, self._time = bgr, time.monotonic()
            self._first.set()

        def on_closed():
            self._closed.set()

        # Older Windows 10 builds reject some options (hiding the cursor / border, a minimum
        # update interval; the yellow capture border is then always drawn): try every
        # combination, the most complete first.
        features = [("cursor_capture", False), ("draw_border", False),
                    ("minimum_update_interval", self.interval_ms)]
        combos = sorted(itertools.product([False, True], repeat=len(features)),
                        key=lambda use: -sum(use))
        last_error = None
        for use in combos:
            opts = {name: value for (name, value), on in zip(features, use) if on}
            capture = WindowsCapture(window_hwnd=hwnd, **opts)
            capture.event(on_frame_arrived)
            capture.event(on_closed)
            try:
                self._control = capture.start_free_threaded()
                break
            except Exception as exc:
                last_error = exc
        else:
            raise last_error
        self._hwnd = hwnd

    def _stop(self):
        control, self._control, self._hwnd = self._control, None, None
        if control is not None:
            try:
                control.stop()
                control.wait()
            except Exception:
                pass

    def frame(self):
        hwnd = find_window(self.title)
        if hwnd is None:
            self._stop()
            return None
        if hwnd != self._hwnd or self._control is None or self._closed.is_set():
            self._start(hwnd)
            self._first.wait(2.0)
        # WGC only delivers a frame when the window content changes, so a static window
        # (e.g. paused) legitimately keeps serving its last frame. A minimized window is
        # caught above (find_window skips it).
        with self._lock:
            return self._frame

    def close(self):
        self._stop()


def make_source(kind, title):
    """kind: 'wgc' (default, works when covered) or 'screen'."""
    if kind == "screen":
        return ScreenGrabber(title)
    return WgcGrabber(title)
