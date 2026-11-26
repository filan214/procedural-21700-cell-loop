"""Composite the transparent optical pass and frame-accurate inspection graphic."""
from __future__ import annotations

import argparse
import json
import re
from functools import lru_cache
from pathlib import Path

import cv2
import numpy as np
from PIL import Image

if __package__:
    from . import cell, hud
else:
    import cell
    import hud


ROOT = Path(__file__).resolve().parents[1]
TRACK = ROOT / "board" / "track2d.json"
cv2.setNumThreads(2)


def load_track(path=TRACK):
    with open(path, encoding="utf-8-sig") as stream:
        return {int(row["frame"]): row for row in json.load(stream)}


@lru_cache(maxsize=2)
def _tracked(path, modified):
    return load_track(path)


def _default_track():
    return _tracked(TRACK, TRACK.stat().st_mtime_ns)


def _read(raw, size):
    if isinstance(raw, Image.Image):
        rgba = np.asarray(raw.convert("RGBA"))
    else:
        pixels = cv2.imread(str(raw), cv2.IMREAD_UNCHANGED)
        if pixels is None:
            raise ValueError(f"Cannot read optical frame {raw}")
        if pixels.ndim != 3 or pixels.shape[-1] != 4:
            raise ValueError(f"Expected a transparent, four-channel PNG at {raw}")
        if pixels.dtype == np.uint16:
            pixels = cv2.convertScaleAbs(pixels, alpha=1 / 257)
        rgba = cv2.cvtColor(pixels, cv2.COLOR_BGRA2RGBA)
    if size:
        if isinstance(size, int):
            size = (size, round(size * rgba.shape[0] / rgba.shape[1]))
        if tuple(size) != (rgba.shape[1], rgba.shape[0]):
            rgba = cv2.resize(rgba, tuple(size), interpolation=cv2.INTER_AREA
                              if size[0] < rgba.shape[1] else cv2.INTER_CUBIC)
    return np.ascontiguousarray(rgba[:, :, :3]), np.ascontiguousarray(rgba[:, :, 3])


@lru_cache(maxsize=4)
def _studio(w, h, light):
    # Shape the sweep at a low frequency, then put the stationary grain on the native raster.
    y, x = np.mgrid[0:480, 0:270].astype(np.float32)
    x, y = x / 269, y / 479
    if light:
        field = 11 * np.exp(-((x - .24) / .66)**2 - ((y - .31) / .56)**2)
        field -= 12 * (x - .28)**2 + 4.5 * y
        base = np.array([224, 222, 213])
    else:
        field = 9 * np.exp(-((x - .42) / .60)**2 - ((y - .47) / .38)**2)
        field -= 1.5 * x
        base = np.array([12, 14, 18])
    low = np.uint8(np.clip(base + field[:, :, None], 0, 255))
    sweep = cv2.resize(low, (w, h), interpolation=cv2.INTER_CUBIC)
    rng = np.random.default_rng(21700)
    grain = np.clip(np.rint(rng.normal(0, 1.15, (h, w))), -4, 4).astype(np.int8)
    for c in range(3):
        sweep[:, :, c] = np.clip(sweep[:, :, c].astype(np.int16) + grain, 0, 255)
    return sweep


def _scene_back(alpha, f):
    h, w = alpha.shape
    light = f < 12 or f >= 270
    background = _studio(w, h, light).copy()
    mh = 384
    mw = max(1, round(w * mh / h))
    mat = cv2.resize(alpha, (mw, mh), interpolation=cv2.INTER_AREA).astype(np.float32) / 255
    if light:
        shadow = np.zeros_like(mat)
        for x, y, blur, density in ((3, 5, 2.4, .08), (9, 12, 5.2, .17),
                                    (18, 24, 13.5, .10)):
            offset = np.float32([[1, 0, x], [0, 1, y]])
            displaced = cv2.warpAffine(mat, offset, (mw, mh))
            shadow += density * cv2.GaussianBlur(displaced, (0, 0), blur)
        shadow = cv2.resize(shadow, (w, h), interpolation=cv2.INTER_LINEAR)
        for c, attenuation in enumerate((.94, .99, 1.10)):
            background[:, :, c] = np.uint8(background[:, :, c] * (1 - shadow * attenuation))
    elif 192 <= f < 270:
        hot = max(0, (cell.probe(cell.BY_ID["P05"], f) - 40) / 55)
        spill = cv2.GaussianBlur(mat, (0, 0), 14)
        spill = cv2.resize(spill, (w, h), interpolation=cv2.INTER_LINEAR) * hot
        for c, gain in enumerate((16, 6, 2)):
            background[:, :, c] = cv2.add(background[:, :, c], (gain * spill).astype(np.uint8))
    return background


_SRGB = np.linspace(0, 1, 256)
_LINEAR = np.uint16(np.rint(np.where(_SRGB <= .04045, _SRGB / 12.92,
                                     ((_SRGB + .055) / 1.055)**2.4) * 4095))
_L = np.linspace(0, 1, 4096)
_ENCODE = np.uint8(np.rint(np.where(_L <= .0031308, 12.92 * _L,
                                    1.055 * _L**(1 / 2.4) - .055) * 255))


def _over(subject, alpha, background):
    result = background
    x, y, w, h = cv2.boundingRect(alpha)
    for start in range(y, y + h, 96):
        sl = np.s_[start:min(start + 96, y + h), x:x + w]
        a = alpha[sl].astype(np.uint32)[:, :, None]
        mix = _LINEAR[subject[sl]] * a + _LINEAR[result[sl]] * (255 - a)
        result[sl] = _ENCODE[(mix + 127) // 255]
    return result


def _optics(frame):
    h, w = frame.shape[:2]
    # Longitudinal fringe is restricted to strong optical edges. Text is drawn downstream.
    gray = cv2.cvtColor(frame, cv2.COLOR_RGB2GRAY)
    dx = cv2.Sobel(gray, cv2.CV_16S, 1, 0, ksize=3, scale=.023 * w / 1080)
    for c, sign in ((0, 1), (2, -1)):
        frame[:, :, c] = cv2.add(frame[:, :, c], dx * sign, dtype=cv2.CV_8U)
    small = cv2.resize(frame, (max(w // 5, 1), max(h // 5, 1)), interpolation=cv2.INTER_AREA)
    highlights = cv2.subtract(small, (192, 192, 192, 0))
    bloom = cv2.GaussianBlur(highlights, (0, 0), max(.8, 1.6 * w / 1080))
    cv2.addWeighted(frame, 1, cv2.resize(bloom, (w, h)), .075, 0, dst=frame)
    return frame


def grade_rgb(rgb, f):
    hsv = cv2.cvtColor(rgb, cv2.COLOR_RGB2HSV)
    hue, sat, val = cv2.split(hsv)
    green = (hue >= 34) & (hue <= 87) & (sat > 17)
    hue[green] = 104
    flags = green
    if f <= 221:
        red = ((hue <= 13) | (hue >= 166)) & (sat >= 87) & (val >= 68)
        hue[red & (hue <= 13)] = 19
        sat[red] = np.minimum(sat[red], 92)
        flags = flags | red
    if np.any(flags):
        corrected = cv2.cvtColor(cv2.merge((hue, sat, val)), cv2.COLOR_HSV2RGB)
        np.copyto(rgb, corrected, where=flags[:, :, None])
    return rgb


GLITCH = ((27, 3, "P01"), (66, 2, "P03"), (111, 2, "P05"), (151, 3, "P04"),
          (199, 2, "P13"), (230, 3, "P15"), (248, 2, "P03"))


def _glitch(frame, alpha, row, f):
    for start, count, pid in GLITCH:
        part = row["parts"].get(pid)
        if not (start <= f < start + count and part and part["visible"]):
            continue
        h, w = frame.shape[:2]
        x0, y0, x1, y1 = np.rint(np.array(part["box"]) * [w / 1080, h / 1920,
                                                          w / 1080, h / 1920]).astype(int)
        x0, x1 = sorted(np.clip([x0, x1], 0, w))
        y0, y1 = sorted(np.clip([y0, y1], 0, h))
        for i, frac in enumerate((.35, .41, .63)):
            y = round(y0 + (y1 - y0) * frac)
            end = min(y1, y + max(1, round((2 + 2 * i) * w / 1080)))
            step = max(1, round((7 + 4 * i - 2 * (f - start)) * w / 1080))
            if end <= y or x1 - x0 <= 2 * step:
                continue
            source = frame[y:end, x0:x1 - step].copy()
            mask = alpha[y:end, x0:x1 - step] > 50
            target = frame[y:end, x0 + step:x1]
            np.copyto(target, source, where=mask[:, :, None])


def _frame_pair(raw_path, f, track, size, with_graphics=True):
    rgb, alpha = _read(raw_path, size)
    if f < 12:
        # Thin overlapping transparent shells leave isolated chroma and coverage outliers
        # in the alpha pass after OptiX denoising. Keep coherent coil edges at full resolution.
        median=cv2.medianBlur(rgb,3)
        delta=cv2.absdiff(rgb,median).max(axis=2)
        rgb=np.where(((delta>15)&(alpha>3))[:,:,None],median,rgb)
        coverage=cv2.medianBlur(alpha,3)
        alpha=np.where(cv2.absdiff(alpha,coverage)>9,coverage,alpha)
    clean_arr = grade_rgb(_optics(_over(rgb, alpha, _scene_back(alpha, f))), f)
    clean = Image.fromarray(clean_arr)
    if not with_graphics or f >= 270:
        return clean, clean, []
    row = track[f]
    slap = any(0 <= f - start <= 8 and (f - start) // 3 != 1 for start in (12, 168, 222))
    if slap:
        holdout=cv2.bitwise_not(alpha)
        matte=np.clip((cv2.bitwise_not(holdout).astype(np.float32)-127.5)*1.5+127.5,0,255).astype(np.uint8)
        canvas = cv2.cvtColor(matte, cv2.COLOR_GRAY2RGB)
    else:
        canvas = clean_arr.copy()
        _glitch(canvas, alpha, row, f)
    overlay = hud.Canvas(Image.fromarray(canvas), slap)
    hud.draw_frame(overlay, track, rgb, alpha, f)
    image = overlay.im
    if not slap:
        image = Image.fromarray(grade_rgb(np.array(image), f))
    return image, clean, overlay.boxes


def compose(raw_path, f, clean=False, size=None):
    """Return one RGB image. Size accepts an output width or a (width, height) pair."""
    f = int(f)
    return _frame_pair(raw_path, f, {} if clean or f >= 270 else _default_track(),
                       size, not clean)[1 if clean else 0]


def _frame_nums(ranges):
    frames = set()
    for token in ranges.split(","):
        ends = [int(n) for n in token.strip().split("-")]
        if len(ends) > 2 or min(ends) < 0 or max(ends) >= 288 or ends[0] > ends[-1]:
            raise ValueError(f"Invalid frame selector {token!r}")
        frames.update(range(ends[0], ends[-1] + 1))
    return sorted(frames)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--frames", default="0-287")
    p.add_argument("--source", type=Path, default=ROOT / "renders/raw")
    p.add_argument("--output", type=Path, default=ROOT / "renders/comp")
    p.add_argument("--clean-output", type=Path)
    p.add_argument("--track", type=Path, default=TRACK)
    p.add_argument("--boxes", type=Path, default=ROOT / "board/hud-boxes.json")
    p.add_argument("--width", type=int)
    args = p.parse_args()
    frames = _frame_nums(args.frames)
    sources = {}
    for path in args.source.glob("*.png"):
        key = re.search(r"(\d+)$", path.stem)
        if key:
            sources[int(key.group(1))] = path
    missing = set(frames) - sources.keys()
    if missing:
        p.error("Missing optical PNGs for " + ", ".join(map(str, sorted(missing))))
    track = load_track(args.track)
    args.output.mkdir(parents=True, exist_ok=True)
    if args.clean_output:
        args.clean_output.mkdir(parents=True, exist_ok=True)
    boxes = json.loads(args.boxes.read_text(encoding="utf-8")) if args.boxes.exists() else {}
    for f in frames:
        image, clean, placements = _frame_pair(sources[f], f, track, args.width)
        suffix = f"{f:04d}.png"
        image.save(args.output / suffix, compress_level=2)
        if args.clean_output:
            clean.save(args.clean_output / suffix, compress_level=2)
        boxes[str(f)] = placements
        if f % 12 == 0:
            print(f"Composited {f:04d}", flush=True)
    args.boxes.parent.mkdir(parents=True, exist_ok=True)
    args.boxes.write_text(json.dumps(boxes, separators=(",", ":")), encoding="utf-8")


if __name__ == "__main__":
    main()
