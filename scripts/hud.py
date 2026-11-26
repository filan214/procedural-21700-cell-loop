"""Inspection graphics in 1080 × 1920 camera coordinates."""
from __future__ import annotations

import math
from functools import lru_cache
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageOps

if __package__:
    from . import cell
else:
    import cell


FONTS = Path(__file__).resolve().parents[1] / "fonts"
MONO = "FiraMono-Regular.ttf"
GROTESK = "SpaceGrotesk.ttf"
WHITE = (243, 245, 245)
COBALT = (115, 165, 236)
PALETTE_X = np.array([v for v, _ in cell.PALETTE])
PALETTE_RGB = np.array([list(bytes.fromhex(color)) for _, color in cell.PALETTE])
PRIMARY = (226, 231, 233)
MUTED = (151, 161, 170)
DIM = (94, 104, 115)
PHASE = {"acquire": "ACQUISITION", "separation": "AXIAL SEPARATION",
         "inspection": "SEGMENT INSPECTION", "core lock": "CORE LOCK",
         "reassembly": "AXIAL REASSEMBLY", "working": "THERMAL SCAN",
         "limit": "THERMAL SCAN", "recovery": "THERMAL RECOVERY"}


@lru_cache(maxsize=160)
def font(face, px):
    return ImageFont.truetype(str(FONTS / face), px)


def center(box):
    return np.array(((box[0] + box[2]) * .5, (box[1] + box[3]) * .5))


def boundary(part):
    if part.get("hull") and len(part["hull"]) > 2:
        return np.asarray(part["hull"], dtype=float)
    x, y, r, b = part["box"]
    return np.array(((x, y), (r, y), (r, b), (x, b)), dtype=float)


def find_part(parts, pid):
    p = parts.get(pid)
    return p if p and p.get("visible", True) else None


def clock(f):
    seconds = int(cell.sim_seconds(f))
    return f"{seconds // 60:02d}:{seconds % 60:02d}"


def thermal(temp):
    v = cell.value(temp)
    return tuple(int(np.interp(v, PALETTE_X, col)) for col in PALETTE_RGB.T)


class Canvas:
    def __init__(self, im, slap):
        self.im = im
        self.draw = ImageDraw.Draw(im)
        self.scale = im.width / 1080
        self.slap = slap
        self.boxes = []

    def xy(self, point):
        return tuple(round(float(n) * self.scale) for n in point)

    def local(self, p, tier=0):
        if self.slap:
            return WHITE
        x, y = self.xy(p)
        samples = [self.im.getpixel((min(self.im.width - 1, max(0, x + dx)),
                                     min(self.im.height - 1, max(0, y + dy))))
                   for dx, dy in ((0, 0), (7, -3), (-7, 3), (3, 6), (-3, -6))]
        lum = np.median(np.asarray(samples) @ [.2126, .7152, .0722])
        return (((33, 37, 40), (65, 69, 72), (117, 119, 117)) if lum > 147
                else (PRIMARY, MUTED, DIM))[tier]

    def line(self, points, color=None, width=1.4):
        pts = [self.xy(p) for p in points]
        if len(pts) < 2:
            return
        col = WHITE if self.slap else color or self.local(points[len(points) // 2])
        self.draw.line(pts, fill=col, width=max(1, round(width * self.scale)), joint="curve")

    def excluded(self, points, width=2, strength=.86):
        if self.slap:
            self.line(points, WHITE, width)
            return
        pts = np.array([self.xy(p) for p in points])
        a, b = np.maximum(0, pts.min(axis=0) - 3)
        x, y = np.minimum((self.im.width, self.im.height), pts.max(axis=0) + 4)
        if x <= a or y <= b:
            return
        box = (int(a), int(b), int(x), int(y))
        src = self.im.crop(box)
        mask = Image.new("L", src.size)
        ImageDraw.Draw(mask).line([tuple(p - (a, b)) for p in pts],
                                  fill=round(255 * strength),
                                  width=max(1, round(width * self.scale)))
        self.im.paste(ImageOps.invert(src), box[:2], mask)

    def dash(self, points, color=None, width=1.4, on=9., off=6., phase=0.):
        points = np.asarray(points, dtype=float)
        col = color or self.local(points[0])
        cycle = on + off
        carried = phase % cycle
        for a, b in zip(points, points[1:]):
            delta = b - a
            dist = float(np.linalg.norm(delta))
            if dist < .01:
                continue
            pos = 0.
            while pos + .01 < dist:
                at = (carried + pos) % cycle
                if at >= cycle - 1.e-7:
                    at = 0.
                end = min(dist, pos + (on - at if at < on - 1.e-7 else cycle - at))
                if at < on - 1.e-7:
                    self.line((a + delta * (pos / dist), a + delta * (end / dist)), col, width)
                pos = max(pos + .01, end)
            carried = (carried + dist) % cycle

    def text(self, pos, value, size=22, face=MONO, anchor="lt", tier=0, color=None, name="label"):
        if not value:
            return
        if face==MONO:
            size=28 if size>=26 else 24
        fnt = font(face, max(1, round(size * self.scale)))
        point = self.xy(pos)
        box = self.draw.textbbox(point, value, font=fnt, anchor=anchor)
        p = ((box[0] + box[2]) / (2 * self.scale), (box[1] + box[3]) / (2 * self.scale))
        col = WHITE if self.slap else color or self.local(p, tier)
        if self.slap:
            self.draw.text(point, value, font=fnt, fill=WHITE, anchor=anchor,
                           stroke_width=max(1, round(2*self.scale)), stroke_fill=(15,15,15))
        elif color:
            self.draw.text(point, value, font=fnt, fill=col, anchor=anchor)
        else:
            # Use both polarities if the baseline crosses the silhouette boundary.
            region = self.im.crop(box)
            lum = np.asarray(region.convert("L"))
            sigma = max(.7, 3 * self.scale)
            field = cv2.GaussianBlur(lum, (0, 0), sigma)
            if field.min() < 140 < field.max():
                mask = Image.new("L", region.size)
                ImageDraw.Draw(mask).text((point[0] - box[0], point[1] - box[1]), value,
                                          font=fnt, fill=255, anchor=anchor)
                light = (PRIMARY, MUTED, DIM)[tier]
                dark = ((33, 37, 40), (65, 69, 72), (90, 93, 95))[tier]
                fill = Image.fromarray(np.where((field > 140)[:, :, None], dark,
                                                light).astype(np.uint8))
                self.im.paste(fill, box[:2], mask)
            else:
                self.draw.text(point, value, font=fnt, fill=col, anchor=anchor)
        self.boxes.append({"name": name, "text": value,
                           "box": [round(n / self.scale, 1) for n in box]})

    def patch(self, image, x, y, w, h):
        target = image.resize((max(1, round(w * self.scale)), max(1, round(h * self.scale))),
                              Image.Resampling.NEAREST)
        self.im.paste(target, self.xy((x, y)))


def _frame_header(c, f):
    c.text((76, 254), PHASE[cell.act(f)], 34, GROTESK, name="mode")
    start, pid, event = next(e for e in reversed(EVENTS) if e[0] <= f)
    shown = min(len(event), (f-start+1)*4)
    head = event[:shown] + ("/|+"[(f-start)%3] if shown<len(event) else "")
    c.text((76, 298), f"{clock(start)}  {pid}  {cell.probe(cell.BY_ID[pid],start):.1f} °C  {head}", 24, name="event log")
    c.line(((76, 332), (924, 332)), c.local((220, 332), 2), 1.1)
    c.line(((76, 329), (76, 336)), c.local((76, 332)), 2)
    c.line(((924, 329), (924, 336)), c.local((924, 332)), 2)


EVENTS = ((0, "P01", "ENVELOPE ACQUIRED"), (12, "P01", "AXIAL RELEASE"),
          (54, "P03", "SEGMENTS RESOLVED"), (90, "P05", "WINDING LOCK"),
          (132, "P04", "RETURN TO SEAT"), (166, "P04", "CRIMP SEATED"),
          (168, "P13", "CHARGE START"), (203, "P05", "CHARGE RANGE EXCEEDED"),
          (216, "P05", "APPROACHING ALARM"), (222, "P05", "OVER LIMIT"),
          (234, "P15", "PTC TRIPPED / CURRENT CUT"), (240, "P05", "CORE PEAK"),
          (246, "P03", "SURFACE COOLING"), (266, "P15", "PTC RESET / CURRENT OFF"))


def _record(c, f, pid, qualifier):
    p = cell.BY_ID[pid]
    c.line(((76, 1338), (914, 1338)), c.local((86, 1338), 2), 1.2)
    c.text((76, 1351), f"{pid}  /  {p.name.upper()}", 34, GROTESK, name="probe identity")
    c.text((914, 1351), "SIM TIME", 24, anchor="rt", tier=1, name="clock label")
    c.text((76, 1395), f"{cell.probe(p, f):.1f} °C", 28, MONO, name="probe reading")
    multiplier = cell.compression(f)
    rate = f"{multiplier}×" if multiplier else "HOLD"
    c.text((914, 1395), f"{clock(f)}  /  {rate}", 26, anchor="rt", name="simulated time")
    c.text((76, 1453), f"PTC {cell.ptc(f)}   /   CID INTACT", 24, name="device states", tier=1)
    if qualifier:
        c.text((914, 1453), qualifier, 24, anchor="rt", tier=1, name="probe state")


def _acquire(c, parts, f, alpha):
    p = find_part(parts, "P01")
    if p is None:
        return
    # A hull fitted to the alpha pass also follows a transparent sheath's optical outline.
    mini = cv2.resize(alpha, (270, 480), interpolation=cv2.INTER_AREA)
    contours, _ = cv2.findContours((mini > 23).astype(np.uint8),
                                   cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    if contours:
        cloud = cv2.convexHull(np.concatenate(contours))
        poly = cv2.approxPolyDP(cloud, .9, True)[:, 0, :].astype(float) * 4
    else:
        poly = boundary(p)
    mid = poly.mean(axis=0)
    poly = mid + (poly - mid) * (1.036 + .035 * (1 - cell.smooth(0, 8, f)))
    ring=np.vstack((poly,poly[0]))
    lengths=np.linalg.norm(np.diff(ring,axis=0),axis=1)
    cumulative=np.r_[0,np.cumsum(lengths)]
    end=cumulative[-1]*cell.smooth(0,10,f)
    i=min(len(lengths)-1,np.searchsorted(cumulative,end,side='right')-1)
    tip=ring[i]+(ring[i+1]-ring[i])*(end-cumulative[i])/max(lengths[i],1e-8)
    c.dash(np.vstack((ring[:i+1],tip)), c.local((80, 500), 1), 2, 10, 7, f * 2)
    for point in (poly[poly[:, 0].argmin()], poly[poly[:, 0].argmax()]):
        x, y = point
        c.line(((x - 5, y), (x + 5, y)), c.local(point), 2)
        c.line(((x, y - 5), (x, y + 5)), c.local(point), 2)


def _separate(c, track, f):
    ids = ("P01", "P04", "P15", "P13", "P05", "P14", "P03")
    parts = track[f]["parts"]
    active = [(pid, center(parts[pid]["box"])) for pid in ids if find_part(parts, pid)]
    for i, (pid, to) in enumerate(active):
        points = []
        for j in range(max(12, f - 12), f + 1, 2):
            old = find_part(track.get(j, {}).get("parts", {}), pid)
            if old:
                points.append(center(old["box"]))
        if len(points) > 1:
            c.line(points + [to], c.local(to, 1), 2.2)
        if i + 1 == len(active):
            continue
        end = active[i + 1][1]
        delta = end - to
        side = np.array((-delta[1], delta[0]))
        side *= min(.35, 35 / max(1, np.linalg.norm(side))) * (-1 if i % 2 else 1)
        bezier = [to + t * delta + 4 * t * (1 - t) * side for t in np.linspace(0, 1, 16)]
        c.dash(bezier, c.local(to, 2), 1.25, 5, 9, f)
    opening = cell.BY_ID["P01"]
    v = cell.spread(opening, f) - cell.spread(opening, f - 1)
    earlier = cell.spread(opening, f - 1) - cell.spread(opening, f - 2)
    term = "AT REST" if v < .00015 else "ACCELERATING" if v > earlier else "DECELERATING"
    c.text((76, 355), f"AXIAL VELOCITY  /  {term}", 19, tier=1, name="velocity")


def _corner_box(c, box, color):
    l, t, r, b = box
    arm = max(3, min(16, (r - l) / 4, (b - t) / 4))
    for x, y, dx, dy in ((l, t, 1, 1), (r, t, -1, 1), (l, b, 1, -1), (r, b, -1, -1)):
        c.line(((x + dx * arm, y), (x, y), (x, y + dy * arm)), color, 1.6)


def _inspection(c, parts, f):
    sets = (("P01", "P04", "P15", "P05", "P03"), ("P02", "P17", "P13", "P11", "P22"),
            ("P04", "P16", "P21", "P06", "P14"))
    wanted = sets[min(2, (f - 54) // 12)]
    candidates = [(pid, parts[pid]) for pid in wanted if find_part(parts, pid)]
    candidates.sort(key=lambda item: center(item[1]["box"])[1])
    split = [[], []]
    for i, item in enumerate(candidates):
        split[i % 2].append(item)
    for side, group in enumerate(split):
        ys = np.array([np.clip(center(p["box"])[1], 434, 1244) for _, p in group])
        for i in range(1, len(ys)):
            ys[i] = max(ys[i - 1] + 85, ys[i])
        if len(ys) and ys[-1] > 1255:
            ys -= ys[-1] - 1255
        for (pid, p), label_y in zip(group, ys):
            box = np.array(p["box"], dtype=float)
            box = np.r_[np.floor(box[:2]/30)*30, np.ceil(box[2:]/30)*30]
            point = np.array((box[2 if side else 0], (box[1] + box[3]) / 2))
            ink = c.local(point)
            _corner_box(c, box, ink)
            x = 915 if side else 77
            elbow = 739 if side else 248
            end = 895 if side else 97
            c.line((point, (elbow, label_y + 12), (end, label_y + 12)), c.local((elbow, label_y), 2))
            c.text((x, label_y - 20), pid, 25, anchor="rt" if side else "lt", name="part id")
            c.text((x, label_y + 13), cell.BY_ID[pid].name, 34, GROTESK,
                   anchor="rt" if side else "lt", tier=1, name="part name")


def _cross(c, point, length=55):
    x, y = point
    for dx, dy in ((-1, 0), (1, 0), (0, -1), (0, 1)):
        c.excluded(((x + dx * 12, y + dy * 12), (x + dx * length, y + dy * length)), 1.7)
    c.line(((x - 2, y), (x + 2, y)), c.local(point), 2)


def _source_window(rgb, alpha, box):
    h, w = alpha.shape
    x0, y0, x1, y1 = box
    x0, x1 = sorted(np.clip(np.rint([x0 * w / 1080, x1 * w / 1080]).astype(int), 0, w))
    y0, y1 = sorted(np.clip(np.rint([y0 * h / 1920, y1 * h / 1920]).astype(int), 0, h))
    if x1 - x0 < 3 or y1 - y0 < 3:
        return rgb, alpha
    return rgb[y0:y1, x0:x1], alpha[y0:y1, x0:x1]


def _dither(rgb, alpha):
    gray = cv2.cvtColor(rgb, cv2.COLOR_RGB2GRAY)
    mask = alpha > 48
    if np.any(mask):
        lo, hi = np.percentile(gray[mask], (4, 96))
        gray = cv2.convertScaleAbs(np.clip(gray.astype(np.float32) - lo, 0, 255),
                                   alpha=218 / max(22., hi - lo), beta=12)
    gray[~mask] = 0
    gray = cv2.resize(gray, (114, 70), interpolation=cv2.INTER_AREA)
    bayer = np.array(((0, 8, 2, 10), (12, 4, 14, 6), (3, 11, 1, 9), (15, 7, 13, 5)))
    threshold = np.tile((bayer + .5) * 16, (18, 29))[:70, :114]
    return Image.fromarray(np.where(gray > threshold, 228, 17).astype(np.uint8)).convert("RGB")


def _field_inset(parts, f, alpha):
    # Project each measured part at its actual depth. This readout is a probe map.
    w, h = 71, 126
    field = np.zeros((h, w, 3), dtype=np.uint8)
    field[:] = (9, 12, 16)
    for pid, p in sorted(parts.items(), key=lambda item: -item[1]["depth"]):
        if pid not in cell.BY_ID or not p["visible"]:
            continue
        xy = np.rint(boundary(p) * (w / 1080, h / 1920)).astype(np.int32)
        val = cell.probe(cell.BY_ID[pid], f)
        col = thermal(val)
        cv2.fillPoly(field, [xy], col)
        edge = tuple(min(255, int(a * .8 + b * .2)) for a, b in zip(col, (152, 180, 220)))
        cv2.polylines(field, [xy], True, edge, 1)
    matte = cv2.resize(alpha, (w, h), interpolation=cv2.INTER_AREA)
    field[matte < 10] = (9, 12, 16)
    return Image.fromarray(field)


def _bore(parts, f):
    # Fit the projected cell axis against the stationary and travelling axial fiducials.
    # Projection of a straight 3D axis has a common linear perspective denominator.
    matrix, observations = [], []
    for pid in ("P01", "P02", "P03", "P04", "P15", "P16", "P17", "P22"):
        p = parts.get(pid, {})
        if "seat" not in p:
            continue
        spec = cell.BY_ID[pid]
        z = spec.z + cell.spread(spec, f) * spec.xv[2]
        x, y = p["seat"]
        matrix.extend(((z, 1, 0, 0, -x * z), (0, 0, z, 1, -y * z)))
        observations.extend((x, y))
    if len(matrix) < 6 or "seat" not in parts["P05"]:
        return center(parts["P05"]["box"])
    a, b, d, e, g = np.linalg.lstsq(matrix, observations, rcond=None)[0]
    x, y = parts["P05"]["seat"]
    divisor = np.array([g * x - a, g * y - d])
    z = (np.array([b - x, e - y]) @ divisor) / max(1.e-9, divisor @ divisor)
    crown = z + cell.D["roll_height"] / 2
    return np.array([a*crown + b, d*crown + e]) / (1 + g*crown)


def _core(c, row, rgb, alpha, f):
    parts = row["parts"]
    p = find_part(parts, "P05") or parts["P05"]
    point = _bore(parts, f)
    if "core" in row and isinstance(row["core"], (list, tuple)) and len(row["core"]) == 2:
        point = row["core"]
    _cross(c, point, 78)
    # The two adjacent windows show a thresholded optical crop and the registered probe pass.
    x, y = 76, 1080
    radius = np.clip((p["box"][2] - p["box"][0]) * .49, 90, 275)
    crop_box = [point[0] - radius, point[1] - radius * .615,
                point[0] + radius, point[1] + radius * .615]
    _corner_box(c,crop_box,c.local(point,1))
    crop, mask = _source_window(rgb, alpha, crop_box)
    c.patch(_dither(crop, mask), x, y + 33, 228, 140)
    c.patch(_field_inset(parts, f, alpha), x + 235, y + 33, 79, 140)
    c.text((x, y), "P05  /  1-BIT", 24, name="core optical window")
    c.text((x + 314, y), "FIELD", 24, anchor="rt", name="core field window")
    c.line(((x, y + 178), (x + 314, y + 178)), c.local((x, y), 1))
    c.text((x, y + 190), "WOUND LAMINATE", 24, tier=1, name="core material")


def _seat(c, row, f):
    parts = row["parts"]
    pt = row.get("seat")
    if pt is None:
        pt = center(parts.get("P04", {"box": [530, 770, 550, 790]})["box"])
    target = np.array(pt, dtype=float)
    selected = ("P01", "P02", "P03", "P04", "P05", "P06",
                "P11", "P13", "P14", "P15", "P17", "P20")
    for i, pid in enumerate(selected):
        p = find_part(parts, pid)
        if not p:
            continue
        poly = boundary(p)
        d = poly - target
        idx = int(np.argmax(np.sum(d * d, axis=1)))
        start = poly[idx]
        end = target + (start - target) * .065
        portion = max(.24, 1 - .62 * cell.smooth(132, 165, f))
        if np.linalg.norm(start - target) > 8:
            c.dash((end + portion * (start - end), end), c.local(start, 2), 1,
                   9, 8, i + f)
    _cross(c, target, 34 - 19 * cell.smooth(132, 165, f))
    c.text((76, 355), "CRIMP SEAT  /  " + ("SEATED" if f >= 166 else "REGISTERING"),
           19, tier=1, name="seat status")


def _axis(parts):
    top = parts.get("P04") or parts.get("P02")
    bottom = parts.get("P22") or parts.get("P14")
    if not top or not bottom:
        return np.array((440., 570.)), np.array((640., 1240.))
    return center(top["box"]), center(bottom["box"])


def _front(c, parts, f):
    top, bottom = _axis(parts)
    v = bottom - top
    norm = max(1, np.linalg.norm(v))
    n = np.array((-v[1], v[0])) / norm
    t = np.clip((cell.probe(cell.BY_ID["P05"], f) - 25) / 35, 0, 1)
    p = top + t * v
    length = min(124., max(42., norm * .20))
    c.excluded((p - n * length, p + n * length), 2)
    for sign in (-1, 1):
        anchor = p + n * length * sign
        c.line((anchor, anchor - v / norm * 11), c.local(anchor), 2)


def _scale(c, f):
    x, y0, y1 = 82, 570, 1090
    ambient = cell.probe(cell.BY_ID["P05"], 0)
    peak = cell.probe(cell.BY_ID["P05"], 240)
    live = cell.probe(cell.BY_ID["P05"], f)
    ceiling = cell.RUNAWAY_REF if 216 <= f < 246 else peak
    def yp(deg):
        return y1 - (deg - ambient) * (y1 - y0) / (ceiling - ambient)
    c.text((x - 5, y0 - 67), "°C", 24, name="temperature axis")
    c.line(((x, y0), (x, y1)), c.local((x, y0), 2), 1)
    for deg in range(int(ambient), int(ceiling) + 1, 5):
        y = yp(deg)
        c.line(((x - (9 if deg in (25, 45, 60, 95) else 4), y), (x, y)),
               c.local((x, y), 1), 1)
    if ceiling > peak:
        c.dash(((x, yp(ceiling)), (x+155, yp(ceiling))), c.local((x,y0),1), 2, 7, 5, 0)
        c.text((x+11, yp(ceiling)-28), f"{int(ceiling)}  RUNAWAY REF", 24, name="runaway reference")
    for d, label in ((25, "25"), (45, "45  CHG MAX"), (60, "60  ALARM"), (95, "95")):
        c.text((x + 11, yp(d) - 7), label, 24,
               tier=1, name="scale calibration")
    for deg in np.arange(ambient, live, 1.5):
        c.line(((x, yp(deg)), (x, yp(min(live, deg + 1.5)))), thermal(deg), 4)
    y = yp(live)
    c.line(((x - 11, y - 4), (x - 3, y), (x - 11, y + 4)), c.local((x, y)), 2)


def _alarm(c, f):
    if f < 222:
        c.text((76, 356), "APPROACHING 60 °C", 25, name="limit warning")
        return
    # Keep only the alarm lamp emissive; the legend itself stays steady for recognition.
    rate = .5 + .5 * math.cos((f - 222) * 2 * math.pi * 2.5 / 30)
    y = 360
    lamp = WHITE if c.slap else (round(192 + 37 * rate), 45, 41)
    height=80 if f>=234 else 48
    left,top=c.xy((76,y-5)); right,bottom=c.xy((366,y+height))
    zone=c.im.crop((left,top,right,bottom))
    c.im.paste(Image.blend(zone,Image.new('RGB',zone.size,(12,15,19)),.86),(left,top))
    c.draw.rectangle((c.xy((76, y-5)), c.xy((84, y+height))), fill=lamp)
    c.text((99, y+2), "PTC TRIPPED" if f>=234 else "OVER LIMIT", 34, GROTESK, name="alarm",color=WHITE)
    if f >= 234:
        c.text((100, y + 46), "CURRENT CUT", 24, name="protection state",color=WHITE)


def _recovery(c, parts, f):
    # Follow measured threshold crossings from the exposed bottom to the central winding.
    ordered = ("P22", "P03", "P14", "P11", "P06", "P05")
    tracks = [(pid, parts[pid]) for pid in ordered if pid in parts]
    top, base = _axis(parts)
    q = np.asarray(base) + (np.asarray(top) - base) * cell.smooth(246, 269, f)
    _cross(c, q, 26)
    groups = [[pid for pid, _ in tracks if cell.probe(cell.BY_ID[pid], f) < 45],
              [pid for pid, _ in tracks if cell.probe(cell.BY_ID[pid], f) >= 45]]
    pick = groups[1][0] if groups[1] else ordered[-1]
    c.text((76, 355), "SURFACE → CORE", 23, name="cooling direction")
    c.text((76, 394), "CHARGER OFF", 17, tier=1, name="charger state")
    return pick


def draw_frame(c, track, rgb, alpha, f):
    phase = cell.act(f)
    row = track[f]
    parts = row["parts"]
    if f<6:
        if f>0:_acquire(c,parts,f,alpha)
        return
    _frame_header(c, f)
    pid, status = "P05", ""
    if phase == "acquire":
        _acquire(c, parts, f, alpha)
        pid = "P01"
    elif phase == "separation":
        _separate(c, track, f)
        pid = "P01"
    elif phase == "inspection":
        _inspection(c, parts, f)
        pid = ("P03", "P17", "P14")[min(2, (f - 54) // 12)]
    elif phase == "core lock":
        _core(c, row, rgb, alpha, f)
    elif phase == "reassembly":
        _seat(c, row, f)
        pid = "P04"
    elif phase in ("working", "limit"):
        _front(c, parts, f)
        _scale(c, f)
        if phase == "limit":
            _alarm(c, f)
        pid = "P15" if 234 <= f < 240 else "P05"
        status = "CURRENT CUT" if f >= 234 else "CHARGING"
    elif phase == "recovery":
        pid = _recovery(c, parts, f)
        status = "SOLID" if cell.probe(cell.BY_ID[pid], f) < 45 else "FIELD"
    if not status and pid in parts:
        status = ("SOLID", "GLASS", "FIELD")[parts[pid]["st"]]
    _record(c, f, pid, status)
