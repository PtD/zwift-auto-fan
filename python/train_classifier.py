"""Train the digit classifier from labels.csv and report blocked cross-validation.

labels.csv columns: file (in ../opencv-training), region (free|erg),
value (watts; empty = negative, no reading), frame (capture index, -1 = original image).
Files named <stamp>-free/-erg.png are crops already; other files are full windows.

Usage: python train_classifier.py [--no-cv]
Writes digit_model.xml next to this script.
"""
import argparse
import csv
import re
from collections import Counter
from pathlib import Path

import cv2
import numpy as np

import power_ocr as ocr

HERE = Path(__file__).resolve().parent
DATA = HERE.parent / "opencv-training"
CROP_RE = re.compile(r"^\d{8}-\d{6}-(free|erg)\.png$")


def load_items():
    items = []
    with open(HERE / "labels.csv", newline="") as f:
        for r in csv.DictReader(f):
            img = cv2.imread(str(DATA / r["file"]))
            if img is None:
                raise SystemExit(f"cannot read {r['file']}")
            crop = img if CROP_RE.match(r["file"]) else ocr.crop_region(img, r["region"])
            value = int(r["value"]) if r["value"] != "" else None
            items.append(dict(file=r["file"], region=r["region"], value=value,
                              frame=int(r["frame"]), crop=crop, digits=ocr.segment(crop)))
    return items


def folds(items, k=5):
    """Group id per item: 0 = original images, 1..k = contiguous blocks of captures."""
    frames = sorted({it["frame"] for it in items if it["frame"] >= 0})
    block = {fr: 1 + i * k // len(frames) for i, fr in enumerate(frames)}
    return [0 if it["frame"] < 0 else block[it["frame"]] for it in items]


def digit_samples(items):
    vecs, labels, owner = [], [], []
    bad = []
    for idx, it in enumerate(items):
        if it["value"] is None:
            continue
        want = str(it["value"])
        if it["digits"] is None or len(it["digits"]) != len(want):
            bad.append(it)
            continue
        for roi, ch in zip(it["digits"], want):
            vecs.append(ocr.normalize_digit(roi))
            labels.append(int(ch))
            owner.append(idx)
    return vecs, labels, owner, bad


def fit(vecs, labels):
    rng = np.random.default_rng(0)
    xv, yv = list(vecs), list(labels)
    for v, y in zip(vecs, labels):
        for a in ocr.augment(v, rng):
            xv.append(a)
            yv.append(y)
    return ocr.train_svm(xv, yv)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--no-cv", action="store_true")
    args = ap.parse_args()

    items = load_items()
    pos = [i for i in items if i["value"] is not None]
    neg = [i for i in items if i["value"] is None]
    vecs, labels, owner, bad = digit_samples(items)
    print(f"{len(pos)} positive items, {len(neg)} negatives, {len(vecs)} digit samples")
    print("digit counts:", [Counter(labels)[d] for d in range(10)])
    print(f"segmentation failures on positives: {len(bad)}")
    for it in bad:
        got = None if it["digits"] is None else len(it["digits"])
        print(f"   {it['file']} value={it['value']} segments={got}")
    fneg = [i for i in neg if i["digits"] is not None]
    print(f"negatives wrongly segmented as a reading: {len(fneg)} / {len(neg)}")
    for it in fneg[:10]:
        print("   ", it["file"], len(it["digits"]), "segments")

    if not args.no_cv:
        grp = folds(items)
        ok = tot = 0
        dig_ok = dig_tot = 0
        wrong = []
        for g in sorted(set(grp)):
            train_idx = {i for i, gg in enumerate(grp) if gg != g}
            tv = [v for v, o in zip(vecs, owner) if o in train_idx]
            tl = [l for l, o in zip(labels, owner) if o in train_idx]
            model = fit(tv, tl)
            for i, it in enumerate(items):
                if grp[i] != g or it["value"] is None:
                    continue
                tot += 1
                got = ocr.read_region(it["crop"], model)
                if got == it["value"]:
                    ok += 1
                else:
                    wrong.append((g, it["file"], it["value"], got))
        print(f"\nblocked CV, reading-level exact accuracy: {ok}/{tot} = {ok / max(tot, 1):.1%}")
        for w in wrong:
            print("   fold %d %s expected %s got %s" % w)

    model = fit(vecs, labels)
    model.svm.save(str(HERE / "digit_model.xml"))
    # Training-set sanity: negatives must read as None.
    leaks = sum(1 for it in neg if ocr.read_region(it["crop"], model) is not None)
    print(f"\nnegatives read as a value with the final model: {leaks} / {len(neg)}")
    print("saved digit_model.xml")


if __name__ == "__main__":
    main()
