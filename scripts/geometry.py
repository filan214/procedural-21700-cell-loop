"""Build the tracked 21700 mesh cache in millimetres, without a DCC runtime.

Thin drawn sections use a nonuniform cylindrical lattice. Stampings, punched
discs, tapes and bent tabs use Cartesian surface nets on anisotropic grids.
"""
from pathlib import Path
import argparse
import os

import numpy as np

from cell import D, PARTS


CACHE = Path(__file__).resolve().parents[1] / 'renders' / 'cache'
TAU = 2 * np.pi


def smoothstep(lo, hi, v):
    t = np.clip((v - lo) / (hi - lo), 0, 1)
    return t * t * (3 - 2 * t)


def gaussian(v, centre, width):
    return np.exp(-((v - centre) / width) ** 2)


def sdf_box(*axes, rounding=0.):
    """Rounded intersection of intervals, given signed coordinate distances."""
    ds = np.broadcast_arrays(*(d + rounding for d in axes))
    positive = sum(np.maximum(d, 0.) ** 2 for d in ds)
    return np.sqrt(positive) + np.minimum(np.maximum.reduce(ds), 0.) - rounding


def arc_distance(x, y, radius, angle, half, width):
    # Distance to a finite circular centreline, including its round endpoints.
    t = np.arctan2(y, x) - angle
    a = (t + np.pi) % TAU - np.pi
    closest = angle + np.clip(a, -half, half)
    return np.hypot(x - radius * np.cos(closest), y - radius * np.sin(closest)) - width


def periodic_arc(x, y, radius, count, half, width, offset=0.):
    a = np.arctan2(y, x) - offset
    step = TAU / count
    local = (a + step / 2) % step - step / 2
    angle = a - local + offset
    closest = angle + np.clip(local, -half, half)
    return np.hypot(x - radius * np.cos(closest), y - radius * np.sin(closest)) - width


def surface_nets(field, bounds, step, material=None):
    """One projected vertex per straddling voxel, a quad per crossed edge."""
    axes = [np.linspace(a, b, int(np.ceil((b-a)/s)) + 1) for (a,b),s in zip(bounds, step)]
    dx = np.array([a[1]-a[0] for a in axes])
    origin = np.array([a[0] for a in axes])
    samples = field(*np.ix_(*axes))
    inside = samples < 0.
    shape = np.array(samples.shape) - 1
    corners = np.array([(i,j,k) for i in (0,1) for j in (0,1) for k in (0,1)])
    cell = lambda a, c: a[tuple(slice(i,i+n) for i,n in zip(c,shape))]
    signs = [cell(inside,c) for c in corners]
    mask = np.logical_or.reduce(signs) & ~np.logical_and.reduce(signs)
    ijk = np.array(np.nonzero(mask)).T
    ids = np.full(shape, -1, np.int32)
    ids[mask] = np.arange(len(ijk))
    offsets = np.zeros_like(ijk, dtype=float)
    count = np.zeros(len(ijk))
    for c in corners:
        for axis in np.where(c == 0)[0]:
            q = c.copy()
            q[axis] = 1
            a, b = (samples[tuple((ijk + s).T)] for s in (c,q))
            hit = (a < 0) != (b < 0)
            fraction = a[hit] / (a[hit] - b[hit])
            offsets[hit] += c
            offsets[hit, axis] += fraction
            count[hit] += 1
    seed = origin + (ijk + offsets / count[:,None]) * dx
    v = seed.copy()
    # Keep the projected representative in the generating cell's neighbourhood
    # at acute intersections, where the gradient is discontinuous.
    delta = np.eye(3) * min(dx) * .035
    for _ in range(3):
        d = field(*v.T)
        grad = np.stack([(field(*(v+e).T)-field(*(v-e).T))/(2*e.max()) for e in delta],1)
        proposed = v - d[:,None]*grad/np.maximum((grad*grad).sum(1)[:,None],1e-7)
        v = np.clip(proposed, seed-dx*.27, seed+dx*.27)
    faces = []
    for axis in range(3):
        other = [(axis+1)%3, (axis+2)%3]
        low, high = [slice(1,-1)]*3, [slice(1,-1)]*3
        low[axis],high[axis] = slice(None,-1),slice(1,None)
        first, second = inside[tuple(low)], inside[tuple(high)]
        crossings = first != second
        grid = np.array(np.nonzero(crossings)).T
        q = []
        for du,dv in ((0,0),(1,0),(1,1),(0,1)):
            k = grid.copy()
            k[:,other[0]] += du
            k[:,other[1]] += dv
            q.append(ids[tuple(k.T)])
        f = np.stack(q,1)
        flip = ~first[crossings]
        f[flip] = f[flip,::-1]
        assert (f>=0).all()
        faces.append(f)
    faces = np.concatenate(faces)
    centres = v[faces].mean(1)
    slots = material(*centres.T) if material else np.zeros(len(faces), np.uint8)
    return v, faces, np.broadcast_to(slots,len(faces)).copy()


def rounded_profile(knots, max_r=.74, max_z=2.15):
    """Round each specified meridian corner and sample long straight stretches."""
    pts = np.asarray(knots, float)
    p = pts[:,:2]
    before = np.roll(p,1,axis=0) - p
    after = np.roll(p,-1,axis=0) - p
    db,da = np.linalg.norm(before,axis=1),np.linalg.norm(after,axis=1)
    length = np.minimum(pts[:,2], np.minimum(db,da)*.48)
    starts = p+before/db[:,None]*length[:,None]
    ends = p+after/da[:,None]*length[:,None]
    points = []
    for i,(a,b,c) in enumerate(zip(starts,p,ends)):
        if length[i] > .0001:
            for t in np.linspace(0,1,6)[:-1]:
                points.append((1-t)**2*a + 2*t*(1-t)*b + t*t*c)
        dest = starts[(i+1)%len(p)]
        n = max(1,int(np.ceil(np.max(np.abs(dest-c) / [max_r,max_z]))))
        # The segment along the revolution axis has no exposed surface.
        if dest[0]<1e-9 and c[0]<1e-9:
            n = 1
        points.extend(c+(dest-c)*t for t in np.arange(n)/n)
    return np.array(points)


def revolve(knots, material=None, segments=128, deform=None):
    meridian = rounded_profile(knots)
    th = np.arange(segments)*TAU/segments
    verts, rings, faces = [], [], []
    n = 0
    for radius,height in meridian:
        if radius<1e-9:
            verts.append([[0.,0.,height]])
            rings.append(np.array([n]))
            n += 1
        else:
            r = radius if deform is None else deform(radius,height,th)
            verts.append(np.column_stack((r*np.cos(th),r*np.sin(th),np.full(segments,height))))
            rings.append(n + np.arange(segments))
            n += segments
    for i, a in enumerate(rings):
        b = rings[(i+1)%len(rings)]
        if len(a)==len(b)==1:
            continue
        if len(a)==1:
            faces.append(np.stack([np.full(segments,a[0]),np.roll(b,-1),b],1))
        elif len(b)==1:
            faces.append(np.stack([a,np.roll(a,-1),np.full(segments,b[0])],1))
        else:
            faces.extend((np.stack([a,np.roll(a,-1),np.roll(b,-1)],1),np.stack([a,np.roll(b,-1),b],1)))
    v,f = np.concatenate(verts),np.concatenate(faces)
    x,y,z = v[f].mean(1).T
    m = material(np.hypot(x,y),z) if material else np.zeros(len(f),np.uint8)
    return v, f, np.broadcast_to(m,len(f)).copy()


def can_section():
    r = D['can_d']/2
    b = r-D['bead_depth']
    # Outside and inside follow the same bead; the two ends of this path
    # terminate on the axis to close the single draw's integral bottom.
    k = [(0,-34.91,0),(7.76,-34.91,.12),(7.95,-35,.07),(9.45,-35,.18),
         (10.04,-34.82,.24),(r,-34.28,.34),(r,29.77,.16),
         (10.37,30.32,.15),(b+.10,30.89,.21),(b,31.35,.20),(b+.04,31.64,.13),
         (10.29,32.13,.20),(r,32.62,.19),(r,33.70,.29),(10.30,34.10,.23),
         (10.01,34.36,.23),(9.63,34.43,.12),(9.38,34.41,.07),(9.34,34.30,.055),
         (9.44,34.23,.065),(9.69,34.23,.08),(9.97,34.12,.12),(10.19,33.85,.17),
         (r-D['wall'],33.50,.17),(r-D['wall'],32.60,.14),(10.04,32.16,.15),
         (b-.17,31.74,.12),(b-.20,31.33,.13),(b-.11,30.85,.14),(10.15,30.26,.15),
         (r-D['wall'],29.73,.18),(r-D['wall'],-34.20,.30),(9.94,-34.54,.18),
         (9.43,-34.70,.13),(8.06,-34.70,.08),(7.80,-34.61,.08),(0,-34.61,0)]
    def mat(rad,z):
        return ((z>33.97) | ((z< -34.85)&(rad>7.84)&(rad<8.1))).astype(int)
    return revolve(k,mat,144)


def sleeve():
    r = D['outer_d']/2
    outer=[(9.12,-34.977,.042),(9.62,-34.96,.11),(10.13,-34.75,.18),(r,-34.22,.28),
           (r,29.8,.19),(10.44,30.36,.16),(10.03,30.98,.18),(9.98,31.42,.17),
           (10.03,31.69,.12),(10.38,32.15,.14),(r,32.62,.18),(r,33.69,.22),
           (10.39,34.10,.20),(10.12,34.40,.17),(9.78,34.51,.15),(8.70,34.52,.038)]
    inner=[(8.70,34.46,.024),(9.76,34.44,.14),(10.06,34.33,.17),
           (10.31,34.07,.20),(10.425,33.68,.19),(10.425,32.64,.17),(10.30,32.18,.13),
           (9.95,31.70,.12),(9.90,31.42,.17),(9.96,30.96,.18),(10.37,30.32,.16),
           (10.425,29.77,.19),(10.425,-34.18,.24),(10.06,-34.70,.17),
           (9.60,-34.90,.11),(9.12,-34.912,.036)]
    def seam(rad,z,th):
        # A pressed overlap leaves a narrow change of curvature in the PET.
        gate = smoothstep(-34.2,-32,z)*(1-smoothstep(31.5,33.8,z))
        return rad-.016*gate*gaussian(th,2.94,.036)
    return revolve(outer+inner,segments=144,deform=seam)


def positive_cap():
    rad = 7.93
    base = D['cap_z']
    def height(x,y):
        r = np.hypot(x,y)
        a = np.arctan2(y,x)
        shoulder = 1-smoothstep(D['button_d']/2-0.23,5.86,r)
        crown = ((.065*gaussian(r,7.58,.19)
                 +.105*gaussian(r,6.27,.87)*np.exp(-8*np.sin(2*(a-.22))**2))
                 *smoothstep(4.45,5.0,r))
        return base + D['button_rise']*shoulder + crown
    def field(x,y,w):
        r = np.hypot(x,y)
        ports = periodic_arc(x,y,5.11,4,.385,.285,.22+np.pi/4)
        return sdf_box(r-rad, -ports, abs(w+.096)-.096,rounding=.043)
    def mat(x,y,z):
        r = np.hypot(x,y)
        return ((r>7.48) | ((r>4.20)&(r<4.45)&(z>34.88))).astype(int)
    v,f,_ = surface_nets(field,[(-8.13,8.14),(-8.13,8.14),(-.33,.13)],[.13,.13,.056])
    v[:,2] += height(*v[:,:2].T)
    return v,f,mat(*v[f].mean(1).T)


def ring(part):
    if part == 2:
        return revolve([(5.91,34.215,.032),(9.66,34.215,.034),(9.66,34.32,.032),
                        (5.91,34.32,.032)],segments=128)
    if part == 15:
        k=[(4.96,33.62,.04),(7.81,33.62,.045),(7.91,33.67,.035),
           (7.91,33.72,.018),(7.85,33.75,.02),(7.85,33.89,.022),
           (7.91,33.91,.016),(7.91,33.958,.02),(7.82,33.995,.034),(4.96,33.995,.04),
           (4.90,33.95,.025),(4.90,33.91,.016),(4.96,33.89,.02),(4.96,33.75,.016),
           (4.90,33.72,.016),(4.90,33.68,.018)]
        return revolve(k,lambda r,z:((z<33.716)|(z>33.918)).astype(int))
    if part == 19:
        k=[(6.61,31.84,.046),(8.36,31.84,.065),(8.53,31.96,.067),(8.53,32.202,.064),
           (8.38,32.24,.04),(8.02,32.24,.032),(7.91,32.11,.047),(6.61,32.09,.046)]
        return revolve(k)
    k=[(8.02,31.73,.13),(9.51,31.73,.10),(9.71,31.89,.12),
       (10.02,32.39,.15),(10.08,33.60,.12),(9.95,34.00,.11),(9.68,34.17,.09),
       (7.98,34.17,.06),(7.98,34.03,.044),(9.36,33.99,.08),(9.48,33.76,.08),
       (9.46,32.54,.12),(9.24,32.26,.09),(8.02,32.19,.061)]
    return revolve(k,segments=128)


def winding(index):
    # The same uninterrupted theta coordinate crosses all six tracked bands.
    # Each topological end face becomes hidden when the two bands are seated.
    pitch, turns, bore = D['display_pitch'],11,D['bore_d']/2
    width = D['roll_d']/2 - bore - turns*pitch
    lo,hi = turns*index/6,turns*(index+1)/6
    t = np.linspace(lo+(1e-4 if index else 0),hi,240)
    angle = TAU*t - .75
    H = D['roll_height']/2
    # (fraction of radial stack, recessed edge height, outgoing material).
    # Narrow bare foils peak between porous coated faces and paired separators.
    edge=[(0,-.245,1),(.035,-.12,1),(.110,-.124,1),(.155,-.215,3),
          (.187,-.038,3),(.230,-.040,3),(.266,-.185,1),(.310,-.108,1),
          (.385,-.112,1),(.415,-.205,4),(.455,-.012,4),(.498,0,4),
          (.535,-.145,0),(.560,-.077,0),(.640,-.094,0),(.677,-.189,2),
          (.710,-.047,2),(.775,-.041,2),(.808,-.154,0),(.848,-.079,0),
          (.911,-.099,0),(.933,-.175,4),(.969,-.035,4),(1,-.060,4)]
    # Clockwise around the strip. The tall sides carry narrow bare margins.
    profile=[(u,H+h,m) for u,h,m in edge]
    profile.extend([(1,H-.28,2),(1,H-1.03,0),(1,H-1.12,0),(1,16.,0),
                    (1,0.,0),(1,-16.,0),(1,-H+1.58,0),(1,-H+1.50,2),
                    (1,-H+.36,4)])
    for j in reversed(range(len(edge))):
        u,h,m=edge[j]
        profile.append((u,-H-h,edge[j-1][2] if j else 1))
    profile.extend([(0,-H+.32,3),(0,-H+.89,1),(0,-16.,1),(0,0.,1),
                    (0,16.,1),(0,H-1.32,3),(0,H-.36,1)])
    u,z,slot=np.array(profile).T
    radius=bore+t[:,None]*pitch+u*width
    # Small winding tension variation is attenuated at both envelope limits.
    fade=np.sin(np.pi*(radius-bore)/(D['roll_d']/2-bore))
    end_fade=np.sin(np.pi*(t-t[0])/(t[-1]-t[0]))[:,None]**2
    radius += .014*end_fade*fade*np.sin(3*angle[:,None]+.13*z)*np.sin(angle[:,None]+.29)
    wobble=.018*(np.sin(3*angle[:,None]+1.6*u)+.35*np.sin(8*angle[:,None]+2*u))
    zpos=D['roll_z']+z + wobble*np.sin(np.pi*t[:,None]/turns)**2
    v = np.stack((radius*np.cos(angle[:,None]),radius*np.sin(angle[:,None]),zpos),2)
    v=v.reshape(-1,3)
    n=len(u)
    a=(np.arange(len(t)-1)*n)[:,None]+np.arange(n)
    b=(np.arange(len(t)-1)*n)[:,None]+np.roll(np.arange(n),-1)
    f=np.stack((a,a+n,b+n,b),2).reshape(-1,4)
    m=np.broadcast_to(slot[None,:],a.shape).copy()
    # The outer coated tail ends with an exposed collector margin.
    if index==5:
        m[-8:,(u==1)&(slot==0)]=2
    tris=np.concatenate((f[:,[0,1,2]],f[:,[0,2,3]]))
    mats=np.tile(m.ravel(),2)
    # Triangulate the non-convex stepped cross section in strips. Fan caps
    # would bridge the foil grooves at the two cut faces.
    nt=len(edge)
    upper=np.arange(nt)
    bottom0=nt+9
    lower=bottom0+np.arange(nt)[::-1]
    cap=[]
    # Inner and outer wall subdivisions share their cap vertices through fans.
    for end,row in enumerate((0,len(t)-1)):
        base=row*n
        centre_offset=len(v)
        centre=(v[base+upper]+v[base+lower])/2
        v=np.vstack((v,centre[1:-1]))
        left_side=[base+upper[0],*range(base+n-1,base+lower[0],-1),base+lower[0]]
        right_side=[base+upper[-1],*range(base+nt,base+bottom0),base+lower[-1]]
        centre_ids=[left_side[np.argmin(abs(v[left_side,2]-D['roll_z']))],
                    *range(centre_offset,centre_offset+nt-2),
                    right_side[np.argmin(abs(v[right_side,2]-D['roll_z']))]]
        end_cap=[]
        for j in range(nt-1):
            q=(base+upper[j],base+upper[j+1],centre_ids[j+1],centre_ids[j])
            q2=(centre_ids[j],centre_ids[j+1],base+lower[j+1],base+lower[j])
            for qv in (q,q2):
                end_cap.extend([(qv[0],qv[1],qv[2]),(qv[0],qv[2],qv[3])])
        for chain in (left_side,right_side):
            w=np.argmin(np.abs(v[chain,2]-D['roll_z']))
            for path in (chain[:w+1],chain[w:]):
                if len(path)<=2:
                    continue
                a0,b0=path[0],path[-1]
                found=next(i for i,tr in enumerate(end_cap) if a0 in tr and b0 in tr)
                tri=end_cap.pop(found)
                i0=tri.index(a0)
                third=next(k for k in tri if k not in (a0,b0))
                if tri[(i0+1)%3]!=b0:
                    path=path[::-1]
                end_cap.extend((a1,b1,third) for a1,b1 in zip(path,path[1:]))
        cf=np.asarray(end_cap)
        normal=np.cross(v[cf[:,1]]-v[cf[:,0]],v[cf[:,2]]-v[cf[:,0]])
        tangent=np.array([-np.sin(angle[row]),np.cos(angle[row]),0])*(1-2*end)
        flip=(normal*tangent).sum(1)<0
        cf[flip]=cf[flip,::-1]
        cap.extend(cf)
    cf=np.asarray(cap)
    return v,np.vstack((tris,cf)),np.r_[mats,np.zeros(len(cf))]


def wound_film(tape=False):
    # Sample the thin extruded SDF in developed sheet coordinates and bend
    # it back around the can. The overlap changes radius by one film thickness.
    rad = 10.175 if tape else 10.087
    thickness = .035 if tape else .039
    width = 3.86 if tape else TAU*rad*1.018
    height = 59.45 if tape else 62.14
    def field(u,z,w):
        # The two-dimensional fillet cuts the PET tape's corners on the die.
        cut = sdf_box(abs(u)-width/2,abs(z)-height/2,rounding=.35 if tape else .16)
        return sdf_box(cut,abs(w)-thickness/2,rounding=.010)
    v,f,m=surface_nets(field,[(-width/2-.35,width/2+.35),(-height/2-.6,height/2+.6),
                              (-.052,.053)],[.24 if tape else .42,1.0,.018])
    u,z,w=v.T
    seam=-1.16
    theta=seam+u/rad if tape else seam+(u+width/2)/rad
    taut=np.sin(3*theta+.07*z)+.30*np.sin(8*theta-.10*z)
    radius=rad+w+.006*taut
    if tape:
        radius+=.003*np.sin(z*.17)
    else:
        radius+=.050*smoothstep(-.10,.90,u/rad)
    world=np.column_stack((radius*np.cos(theta),radius*np.sin(theta),D['roll_z']+z))
    return world,f,m


def punched_disc(number):
    if number in (21,22):
        z0,rad,half=(29.66,9.58,.12) if number==21 else (-33.74,9.74,.115)
        sx=5.72 if number==21 else -5.70
        def field(x,y,z):
            r=np.hypot(x,y)
            tabhole=sdf_box(abs(x-sx)-.78,abs(y+1.38)-1.34,rounding=.27)
            centre=np.hypot(x,y)-(1.62 if number==21 else 1.39)
            holes=np.minimum(centre,tabhole)
            if number==21:
                # Two oblong gas passages in the upper electrical insulator.
                holes=np.minimum(holes,arc_distance(x,y,6.25,1.86,.24,.37))
                holes=np.minimum(holes,arc_distance(x,y,6.25,-2.04,.20,.37))
            return sdf_box(r-rad,-holes,abs(z-z0)-half,rounding=.038)
        return surface_nets(field,[(-rad-.22,rad+.23),(-rad-.22,rad+.23),(z0-.22,z0+.23)],
                            [.16,.16,.069])
    if number==16:
        rad=7.96
        def field(x,y,z):
            r=np.hypot(x,y)
            top=32.052 + .294*(1-smoothstep(.70,1.93,r)) + .072*gaussian(r,6.91,.26)
            holes=periodic_arc(x,y,4.52,3,.28,.56,.78)
            sheet=sdf_box(r-rad,-holes,abs(z-(top-.135))-.135,rounding=.055)
            return sheet
        return surface_nets(field,[(-8.18,8.19),(-8.18,8.19),(31.56,32.55)],[.15,.15,.067])
    rad=8.28
    def diaphragm_surface(x,y):
        r=np.hypot(x,y)
        a=np.arctan2(y,x)
        crown=32.56+.475*smoothstep(.66,4.63,r)
        crown+=.135*gaussian(r,6.20,.35)-.08*gaussian(r,7.29,.36)
        # Discontinuous annular score leaves a short retaining bridge.
        score=gaussian(r,5.36,.105)*smoothstep(.07,.33,1-np.cos(a-.55))
        ribs=.080*gaussian(r,3.42,1.32)*np.exp(-12*np.sin(1.5*(a-.4))**2)
        return crown+ribs,score
    def field(x,y,w):
        r=np.hypot(x,y)
        return sdf_box(r-rad,abs(w+.08)-.08,rounding=.047)
    def mat(x,y,z):
        top,score=diaphragm_surface(x,y)
        return np.where((score>.54)&(z>top-.095),2,0)
    v,f,_=surface_nets(field,[(-8.48,8.49),(-8.48,8.49),(-.27,.11)],[.135,.135,.055])
    top,score=diaphragm_surface(*v[:,:2].T)
    v[:,2] += top-.065*score*smoothstep(-.16,0,v[:,2])
    return v,f,mat(*v[f].mean(1).T)


def segment_distance(x,z,p,q):
    dx,dz=q[0]-p[0],q[1]-p[1]
    along=np.clip(((x-p[0])*dx+(z-p[1])*dz)/(dx*dx+dz*dz),0,1)
    return np.hypot(x-p[0]-along*dx,z-p[1]-along*dz)


def tab(positive):
    # Curved fold from a wound collector, through its insulating disc, onto
    # the weld pad. The strip is swept in the XZ plane, with width along Y.
    if positive:
        path=np.array([(5.48,26.08),(5.48,28.23),(5.60,28.66),(5.71,29.03),
                       (5.71,30.61),(5.77,30.92),(5.86,31.20),(5.81,31.40),
                       (5.62,31.55),(5.39,31.62),(4.07,31.62)])
        bounds=[(3.85,6.15),(-2.77,-.02),(25.88,31.86)]
        half=.080
    else:
        path=np.array([(-5.72,-31.46),(-5.72,-33.68),(-5.67,-33.95),(-5.53,-34.26),
                       (-5.31,-34.47),(-5.06,-34.53),(-3.97,-34.53)])
        bounds=[(-6.0,-3.7),(-2.77,-.02),(-34.78,-31.21)]
        half=.072
    def field(x,y,z):
        centre=np.minimum.reduce([segment_distance(x,z,a,b) for a,b in zip(path,path[1:])])
        return sdf_box(centre-half,abs(y+1.39)-1.10,rounding=.040)
    return surface_nets(field,bounds,[.057,.11,.060])


def tab_tape(positive):
    cx,cz=(5.573,27.67) if positive else (-5.816,-32.94)
    def field(x,y,z):
        yy,zz=y+1.39,z-cz
        contour=sdf_box(abs(yy)-1.66,abs(zz)-(1.07 if positive else .68),rounding=.31)
        # The patch curls at the two longitudinal sides of the foil.
        plane=cx+(.054 if positive else -.054)*smoothstep(.97,1.65,abs(yy))
        plane=plane+.019*np.sin(2.7*zz)*smoothstep(1.03,1.65,abs(yy))
        return sdf_box(contour,abs(x-plane)-.033,rounding=.016)
    return surface_nets(field,[(cx-.155,cx+.156),(-3.3,.52),(cz-1.30,cz+1.31)],
                        [.027,.100,.095])


def weld(part):
    if part==18:
        cx,cy,cz,radius,h=0.,0.,32.38,.79,.13
        centres=[(0.,0.)]
    else:
        cx,cy,cz=(4.76,-1.39,31.744) if part==25 else (-4.68,-1.39,-34.605)
        radius,h=.347,.064
        centres=[(-.22,-.39),(.22,.39)]
    def features(x,y):
        shiftx,shifty=x-cx,y-cy
        rr=np.stack([np.hypot(shiftx-a,shifty-b) for a,b in centres])
        radii=rr.min(axis=0)
        a=np.arctan2(shifty,shiftx)
        edge=radius*(1+.033*np.sin(5*a)+.019*np.cos(9*a+.5))
        return radii,edge,a
    def field(x,y,w):
        r,edge,angle=features(x,y)
        return sdf_box(r-edge,abs(w)-h,rounding=h*.30)
    def crown(x,y):
        r,edge,angle=features(x,y)
        s=r/edge
        top=cz+h*(.34+.75*gaussian(s,.67,.25)+.20*gaussian(s,.25,.24))
        top+=.12*h*np.sin(s*33-.87*np.sin(3*angle))*np.exp(-s*s)
        return top
    def mat(x,y,z):
        r,edge,angle=features(x,y)
        return np.where((r/edge>.59)&(r/edge<.72)&(z>cz),1,0)
    ext=1.03
    v,f,_=surface_nets(field,[(cx-ext,cx+ext*1.01),(cy-ext,cy+ext*1.01),(-h*1.7,h*1.72)],
                       [.043,.043,h*.39])
    top=crown(*v[:,:2].T)
    v[:,2]=cz+v[:,2]+(top-cz-h)*smoothstep(-h,h,v[:,2])
    return v,f,mat(*v[f].mean(1).T)


def make(number):
    if number==1: return sleeve()
    if number==3: return can_section()
    if number==4: return positive_cap()
    if 5<=number<=10: return winding(number-5)
    if number in (2,15,19,20): return ring(number)
    if number in (11,12): return wound_film(number==12)
    if number in (16,17,21,22): return punched_disc(number)
    if number in (13,14): return tab(number==13)
    if number in (23,24): return tab_tape(number==23)
    return weld(number)


def check_mesh(v,f,m):
    assert np.isfinite(v).all() and len(f)==len(m)
    assert f.min()==0 and f.max()==len(v)-1
    assert np.unique(f).size == len(v), 'loose vertex'
    edges=np.column_stack((f.ravel(),np.roll(f,-1,axis=1).ravel())).astype(np.int64)
    canonical=edges.min(1)*len(v)+edges.max(1)
    forward=np.sort(canonical[edges[:,0]<edges[:,1]])
    reverse=np.sort(canonical[edges[:,0]>edges[:,1]])
    assert len(forward)*2==len(edges) and np.array_equal(forward,reverse), 'open or reversed edges'
    assert (forward[1:]>forward[:-1]).all(), 'nonmanifold edge'
    triangles=[f[:,[0,i,i+1]] for i in range(1,f.shape[1]-1)]
    tri=np.vstack(triangles)
    p,q,r=v[tri].transpose(1,0,2)
    area=np.cross(q-p,r-p)
    assert np.min((area*area).sum(1))>1e-23, 'degenerate triangle'
    return np.einsum('ij,ij->',p,area)/6


def verify_all():
    limits=[]
    total=0
    for p in PARTS:
        with np.load(CACHE/(p.id+'.npz'),allow_pickle=False) as d:
            v,f,m=d['verts'].astype(float),d['faces'],d['mat']
        volume=check_mesh(v,f,m)
        assert volume>0 and m.min()>=0 and m.max()<=(4 if p.material=='Laminate' else 2)
        r=np.hypot(v[:,0],v[:,1]); z=v[:,2]+p.z
        limits.append((r.max(),z.min(),z.max()));total+=len(v)
        if p.id=='P01': assert r.min()>8.6
        if p.id=='P03': assert r[z>0].min()>9.2
        if p.material=='Laminate': assert r.min()>1.19 and set(m)==set(range(5))
        print(f'{p.id} {len(v):6d} v {len(f):6d} f  r {r.min():6.3f}..{r.max():6.3f}  z {z.min():7.3f}..{z.max():7.3f}  volume {volume:9.3f}',flush=True)
    lim=np.array(limits)
    diameter=2*lim[:,0].max(); height=lim[:,2].max()-lim[:,1].min()
    assert abs(diameter-D['outer_d'])<.002 and abs(height-D['height'])<.002
    print(f'Closed envelope {diameter:.4f} x {height:.4f} mm, {total:,} vertices',flush=True)


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('ids',nargs='*',type=int)
    ap.add_argument('--check',action='store_true',help='validate every cache file')
    a=ap.parse_args()
    if a.check:
        verify_all()
        return
    CACHE.mkdir(parents=True,exist_ok=True)
    for n in a.ids or range(1,27):
        p=PARTS[n-1]
        v,f,m=make(n)
        v[:,2]-=p.z
        v=v.astype(np.float32);f=f.astype(np.int32);m=m.astype(np.uint8)
        if check_mesh(v.astype(float),f,m)<0:
            f=f[:,::-1]
        final=CACHE/(p.id+'.npz')
        temporary=CACHE/(p.id+'.tmp.npz')
        np.savez_compressed(temporary,verts=v,faces=f,mat=m)
        os.replace(temporary,final)
        print(f'{p.id} {p.name:20s} {len(v):7,d} vertices, {len(f):7,d} faces',flush=True)
    if not a.ids:
        verify_all()


if __name__=='__main__':
    main()
