"""The camera and the two-dimensional tracker share one millimetre projection."""
from dataclasses import dataclass
from math import cos, radians, sin

import numpy as np

from cell import PARTS, smooth, spread


WIDTH, HEIGHT = 1080, 1920
CENTRE = np.array((540.0, 890.0))
SENSOR_MM = 3.2
DISTANCE_MM = 365.0
WINDINGS = {p.id for p in PARTS if p.material == "Laminate"}


def core_lock(f):
    return smooth(90, 104, f) * (1 - smooth(117, 131, f))


def section_open(f):
    return smooth(168, 199, f) * (1 - smooth(252, 269, f))


def pose(part, f):
    s = spread(part, f)
    if part.id in WINDINGS:
        s *= 1 - .985 * core_lock(f)
    return np.array((0., 0., part.z)) + np.asarray(part.xv) * s

def fold(part, f):
    if part.id in ('P13','P23','P25'):
        return radians(37)*spread(part,f)
    if part.id in ('P14','P24','P26'):
        return radians(-31)*spread(part,f)
    return 0.

def placed(points, part, f):
    angle=fold(part,f)
    if angle:
        c,s=cos(angle),sin(angle)
        points=points @ np.array(((c,0,-s),(0,1,0),(s,0,c)))
    return points+pose(part,f)


def opacity(part, f):
    if 0 <= f < 12 and part.id not in WINDINGS:
        if part.id in ('P01','P03'):
            return .78
        if part.id in ('P02','P04','P15','P16','P17','P18','P19','P20','P21','P23','P25'):
            return .032
        return .18
    return 1.0 if part.id in WINDINGS else 1.0 - smooth(0, .55, core_lock(f))


def _axes(azimuth, elevation, roll=-27.):
    az, el, theta = map(radians, (azimuth, elevation, roll))
    back = np.array((sin(az) * cos(el), -cos(az) * cos(el), sin(el)))
    right = np.array((cos(az), sin(az), 0))
    up = np.cross(back, right)
    return np.stack((cos(theta)*right + sin(theta)*up,
                     -sin(theta)*right + cos(theta)*up, back))


def sample(points, size=900):
    """Keep evenly spaced surface vertices and exact supports along 26 directions."""
    if len(points) <= size:
        return points
    dirs = np.array([(x,y,z) for x in (-1,0,1) for y in (-1,0,1)
                     for z in (-1,0,1) if (x,y,z) != (0,0,0)])
    # Separate reductions avoid allocating a points-by-directions table.
    extra = [np.argmax(points @ direction) for direction in dirs]
    return points[np.unique(np.r_[np.linspace(0, len(points)-1, size, dtype=int),extra])]


@dataclass
class View:
    axes: np.ndarray
    eye: np.ndarray
    focal_px: float
    centre: np.ndarray
    focus: float

    def rays(self, points):
        local = (points - self.eye) @ self.axes.T
        z = -local[:, 2]
        return local[:, :2] / z[:, None] * (1., -1.), z

    def project(self, points):
        xy, depth = self.rays(points)
        return self.centre + xy*self.focal_px, depth

    @property
    def lens_mm(self):
        return self.focal_px * SENSOR_MM / HEIGHT


class Shot:
    def __init__(self, vertices):
        self.samples = {k:sample(v) for k,v in vertices.items()}
        self.base_spread, self.full_spread = self._spread_targets()

    def _raw(self, f, override=None):
        lock = core_lock(f)
        inspect = smooth(12, 88, f) * (1 - smooth(132, 167, f))
        scan = smooth(168, 246, f) * (1 - smooth(246, 287, f))
        az = 18 + 23*inspect + 11*lock + 9*scan
        el = 36 - 15*inspect + 54*lock + 3.5*scan
        if override == 'cap':
            az, el = 28, 48
        axes = _axes(az, el)
        pivot = np.array([0., 0., 25.*lock])
        if override == 'cap':
            pivot[2] = 76.
        view = View(axes, pivot + DISTANCE_MM*axes[2], 1., np.zeros(2), DISTANCE_MM)
        clouds, centres = {}, []
        for part in PARTS:
            xy, _ = view.rays(placed(self.samples[part.id],part,f))
            clouds[part.id] = xy
            centres.append((xy.min(axis=0)+xy.max(axis=0))*.5)
        centres = np.array(centres)
        raw_spread = np.linalg.norm(centres - centres.mean(axis=0), axis=1).mean()
        points = np.concatenate(list(clouds.values()))
        return view, clouds, points.min(axis=0), points.max(axis=0), raw_spread

    def _spread_targets(self):
        _, _, lo, hi, spread0 = self._raw(0)
        px0 = min(756./(hi[0]-lo[0]), 1120./(hi[1]-lo[1]))
        _, _, lo, hi, spread1 = self._raw(89)
        px1 = min(910./(hi[0]-lo[0]), 1540./(hi[1]-lo[1]))
        # Keep more width on the separation if that is needed for a monotone seat.
        return spread0*px0, max(spread1*px1, spread0*px0*1.025)

    def view(self, f, override=None):
        v, clouds, lo, hi, raw_spread = self._raw(f, override)
        s = spread(PARTS[0], f)
        target = self.base_spread + (self.full_spread-self.base_spread)*s
        scan = smooth(168, 242, f) * (1.-smooth(246, 287, f))
        base_px = target / raw_spread * (1 + .035*scan)
        centre = .5*(lo+hi)
        lock = core_lock(f)
        if lock > 0:
            crown = []
            for part in PARTS:
                if part.id in WINDINGS:
                    points = self.samples[part.id]
                    points = points[points[:,2] > points[:,2].max()-1.8]
                    crown.append(v.rays(points + pose(part, f))[0])
            crown = np.concatenate(crown)
            crown_lo, crown_hi = crown.min(axis=0), crown.max(axis=0)
            core_px = 755. / (crown_hi[0]-crown_lo[0])
            centre = centre*(1.-lock) + ((crown_lo+crown_hi)*.5)*lock
            base_px = np.exp(np.log(base_px)*(1-lock)+np.log(core_px)*lock)
            v.focus -= 6.5*lock
        if override == 'cap':
            cap = np.concatenate([clouds[k] for k in ('P02','P04','P15','P16','P17','P18','P19','P20')])
            a,b=cap.min(axis=0),cap.max(axis=0)
            base_px=min(790./(b[0]-a[0]),1010./(b[1]-a[1]))
            centre=(a+b)*.5
        v.focal_px = float(base_px)
        v.centre = CENTRE - centre*base_px
        v.focus -= 7.0*(1.-s)*(1.-lock)
        return v
