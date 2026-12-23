"""Power-reading OCR for Zwift: segmentation of the wattage text and digit classifier.

The wattage is large white digits followed by a small "w". We threshold white
pixels, take connected components, require a small "w" glyph at the right end
of a run of equally tall digit glyphs, and classify each digit with an SVM.
"""
import cv2
import numpy as np

# Regions of interest as fractions of the window (x0, y0, x1, y1).
REGIONS = {
    "free": (0.055, 0.050, 0.170, 0.125),
    "erg": (0.430, 0.160, 0.610, 0.280),
}

WHITE_MIN = 215          # a pixel is "white text" if its darkest channel >= this
DIGIT_W, DIGIT_H = 20, 30
MAX_DIGITS = 4


def crop_region(frame, region):
    h, w = frame.shape[:2]
    x0, y0, x1, y1 = REGIONS[region]
    return frame[int(y0 * h):int(y1 * h), int(x0 * w):int(x1 * w)]


def white_mask(crop):
    return (crop.min(axis=2) >= WHITE_MIN).astype(np.uint8) * 255


def _split_wide(mask, box, h_ref):
    """Split a component that is several touching digits into pieces."""
    x, y, w, h = box
    n = int(round(w / (0.72 * h_ref)))
    if n < 2:
        return [box]
    cols = (mask[y:y + h, x:x + w] > 0).sum(axis=0)
    cuts = [0]
    for k in range(1, n):
        c = int(round(k * w / n))
        lo, hi = max(cuts[-1] + 1, c - w // (4 * n) - 1), min(w - 1, c + w // (4 * n) + 1)
        cuts.append(lo + int(np.argmin(cols[lo:hi + 1])) if hi >= lo else c)
    cuts.append(w)
    return [(x + a, y, b - a, h) for a, b in zip(cuts, cuts[1:]) if b - a > 2]


def segment(crop):
    """Return a list of digit masks (left to right) or None if no 'NNNw' pattern."""
    H = crop.shape[0]
    mask = white_mask(crop)
    n, _, stats, _ = cv2.connectedComponentsWithStats(mask, connectivity=8)
    comps = [tuple(int(v) for v in stats[i][:4]) for i in range(1, n) if stats[i][4] >= 12]
    comps.sort()
    # Candidates for the small "w": short, wide-ish glyph.
    for wi in range(len(comps) - 1, -1, -1):
        wx, wy, ww, wh = comps[wi]
        if not (0.12 * H <= wh <= 0.55 * H and ww >= 0.7 * wh):
            continue
        # Tall-enough glyphs to the left of the candidate (ignores specks/bars), nearest first.
        left = [c for c in comps[:wi] if c[0] + c[2] <= wx + 2 and c[3] >= 0.22 * H]
        left.sort(key=lambda c: c[0] + c[2])
        if not left:
            continue
        last = left[-1]
        h_ref = last[3]
        if not (0.18 <= wh / h_ref <= 0.70):
            continue
        if abs((wy + wh) - (last[1] + last[3])) > 0.2 * h_ref:   # bottoms aligned
            continue
        if wx - (last[0] + last[2]) > 0.6 * h_ref:                  # w close to digits
            continue
        run = [last]
        for c in reversed(left[:-1]):
            if not (0.8 * h_ref <= c[3] <= 1.2 * h_ref):
                continue
            if abs((c[1] + c[3]) - (last[1] + last[3])) > 0.15 * h_ref:
                break
            if run[-1][0] - (c[0] + c[2]) > 0.45 * h_ref:
                break
            run.append(c)
        run.reverse()
        boxes = []
        for c in run:
            boxes.extend(_split_wide(mask, c, h_ref) if c[2] > 1.15 * c[3] else [c])
        if not (1 <= len(boxes) <= MAX_DIGITS):
            continue
        if any(y <= 0 or y + h >= H for _, y, _, h in boxes):   # clipped glyphs aren't digits
            continue
        return [mask[y:y + h, x:x + w] for x, y, w, h in boxes]
    return None


def normalize_digit(roi):
    """Scale a digit mask to a fixed-height, centred DIGIT_W x DIGIT_H float vector."""
    h, w = roi.shape
    th = DIGIT_H - 4
    tw = max(1, min(DIGIT_W - 2, int(round(w * th / h))))
    r = cv2.resize(roi, (tw, th), interpolation=cv2.INTER_AREA)
    canvas = np.zeros((DIGIT_H, DIGIT_W), np.uint8)
    x0, y0 = (DIGIT_W - tw) // 2, (DIGIT_H - th) // 2
    canvas[y0:y0 + th, x0:x0 + tw] = r
    return canvas.astype(np.float32).ravel() / 255.0


def augment(vec, rng):
    """A few shifted / slightly eroded / dilated variants of a digit vector."""
    img = vec.reshape(DIGIT_H, DIGIT_W)
    out = []
    for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
        out.append(np.roll(img, (dy, dx), axis=(0, 1)))
    k = np.ones((2, 2), np.uint8)
    out.append(cv2.erode(img, k))
    out.append(cv2.dilate(img, k))
    out.append(cv2.GaussianBlur(img, (3, 3), 0))
    return [o.ravel().astype(np.float32) for o in out]


class DigitModel:
    def __init__(self, svm):
        self.svm = svm

    @classmethod
    def load(cls, path):
        return cls(cv2.ml.SVM_load(str(path)))

    def predict(self, vecs):
        x = np.array(vecs, np.float32)
        _, res = self.svm.predict(x)
        return [int(v) for v in res.ravel()]


def train_svm(vecs, labels):
    svm = cv2.ml.SVM_create()
    svm.setType(cv2.ml.SVM_C_SVC)
    svm.setKernel(cv2.ml.SVM_RBF)
    svm.setC(10.0)
    svm.setGamma(0.01)
    svm.train(np.array(vecs, np.float32), cv2.ml.ROW_SAMPLE, np.array(labels, np.int32))
    return DigitModel(svm)


def read_region(crop, model):
    """Wattage shown in this region crop, or None."""
    digits = segment(crop)
    if digits is None:
        return None
    ds = model.predict([normalize_digit(d) for d in digits])
    if len(ds) > 1 and ds[0] == 0:
        return None
    return int("".join(map(str, ds)))


def read_power(frame, model):
    """Read the wattage from a full window frame (tries both display modes)."""
    for region in ("erg", "free"):
        value = read_region(crop_region(frame, region), model)
        if value is not None:
            return value
    return None
