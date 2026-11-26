"""Shared geometry dimensions (mm), component identities and analytic shot clock."""
from dataclasses import dataclass
from math import floor

D = dict(outer_d=21.0, height=70.0, can_d=20.84, wall=.20, bottom=.30,
         sleeve=.08, bead_depth=.54, bead_below_top=3.6, button_d=9.0,
         button_rise=.80, roll_d=20.12, bore_d=2.4, roll_height=61.8,
         roll_z=-2.5, al_um=16, cu_um=12, positive_um=75.6, negative_um=85.2,
         separator_um=12, display_pitch=.74, cap_z=34.20)

@dataclass(frozen=True)
class Part:
    id: str
    name: str
    grp: str
    material: str
    z: float
    xv: tuple
    tbase: float
    hamp: float
    seed: int

def part(n, name, grp, mat, z, travel, heat, x=0):
    return Part(f"P{n:02d}",name,grp,mat,z,(x,0,travel),heat,.024,21700+n*73)

PARTS = [
    part(1,"Sleeve","shell","PET",-.25,94,.31),
    part(2,"Crown washer","shell","Fibre",33.95,55,.47),
    part(3,"Drawn can","shell","Steel",-.4,-91,.42),
    part(4,"Positive cap","shell","Steel",34.20,49,.64),
    *[part(5+i,f"Winding {i+1:02d}","core","Laminate",-2.5,
           (1,-1,1,-1,1,-1)[i]*(26-3*i),1-.064*i) for i in range(6)],
    part(11,"Separator wrap","core","Separator",-2.50,-31,.57),
    part(12,"Wrap tape","core","Polyimide",-2.5,-34,.54),
    part(13,"Positive tab","core","Aluminium",28.75,22,.99,11),
    part(14,"Negative tab","core","Nickel",-33.65,-25,.58,-10),
    part(15,"PTC ring","small","PTC",33.80,41,.96),
    part(16,"CID contact plate","small","Aluminium",31.92,29,.74),
    part(17,"Scored diaphragm","small","Aluminium",33.02,35,.81),
    part(18,"CID spot weld","small","Aluminium",32.40,32,.77),
    part(19,"CID spacer","small","PP",32.02,26,.66),
    part(20,"Crimp gasket","small","PP",32.84,21,.56),
    part(21,"Upper insulator","small","Fibre",29.66,16,.68),
    part(22,"Lower insulator","small","Fibre",-33.74,-19,.39),
    part(23,"Positive tab tape","small","Polyimide",27.67,17,.85,10),
    part(24,"Negative tab tape","small","Polyimide",-32.94,-20,.46,-9),
    part(25,"Positive tab weld","small","Aluminium",31.66,24,.94,7),
    part(26,"Negative tab weld","small","Nickel",-34.62,-29,.52,-7),
]
BY_ID = {p.id:p for p in PARTS}
PALETTE = [(0,"0B1640"),(.18,"1E4FD8"),(.34,"BFE6FF"),(.42,"0A0A0C"),
           (.52,"0A0A0C"),(.60,"4A2412"),(.5**.625,"542D17"),(.72,"C81E1E"),
           (.86,"FF7A1A"),(1,"FFF4E6")]
LIMIT_V = .5**.625
RUNAWAY_REF = 132
ACTS = [(0,"acquire"),(12,"separation"),(54,"inspection"),(90,"core lock"),
        (132,"reassembly"),(168,"working"),(216,"limit"),(246,"recovery"),(270,"clean")]

def act(f):
    return next(name for start,name in reversed(ACTS) if f>=start)

def smooth(a,b,f):
    u=max(0.,min(1.,(f-a)/(b-a)))
    return u*u*(3-2*u)

def lerp_keys(f,keys):
    for (a,x),(b,y) in zip(keys,keys[1:]):
        if f<=b:
            return x+(y-x)*max(0.,(f-a)/(b-a))
    return keys[-1][1]

def spread(p,f):
    # Identical poses in reverse chronological order; all channels are at rest at cuts.
    if f<12 or f>=168: return 0.
    if f<54: u=(f-12)/41
    elif f<132: return 1.
    else: u=(167-f)/35
    lag=.0 if p.id in ('P01','P03') else .08 if p.grp=='shell' else .19 if p.grp=='small' else .28
    return smooth(lag,1.,u)

def sim_seconds(f):
    return 8*max(0.,min(f,246)-168)+60*max(0.,min(270,f)-246)

def compression(f):
    return 0 if f<168 or f>=270 else (240 if f<246 else 1800)

def value(temp):
    return max(0.,min(1.,(temp-25)/70))**.625

def temperature(v):
    return 25+70*max(0.,min(1.,v))**1.6

def probe(p,f):
    if f<=168: return 25.
    knots=[(168,25),(189,36),(205,47),(215,55),(221,59.7),(222,60.4),
           (233,89.3),(234,92.2),(240,95),(245,88),(246,85)]
    if p.id=='P15':
        knots=[(168,25),(189,33),(205,44),(215,50),(221,55),(222,56),
               (233,88.2),(234,90),(240,85),(245,80),(246,78)]
        weight=1.
    else:
        weight=p.tbase
        if p.id=='P13' and f<=234:
            weight=1.
    if f<=246: return 25+(lerp_keys(f,knots)-25)*weight
    # The outside loses heat first; inner turns retain heat at the end of the scan.
    finish=252+16*weight
    u=smooth(246,finish,f)
    remaining=(1-u)*(knots[-1][1]-25)*weight+u*(1.5+6*weight)
    return 25+remaining*(1-smooth(269,287,f))

def ptc(f):
    return "TRIPPED" if 234<=f<266 else "OK"

def state(p,f):
    n=int(floor(f))
    if n<12: return 1 if p.id not in [f"P{i:02d}" for i in range(5,11)] else 0
    if 90<=n<132:
        return 2 if any(a<=n<a+4 for a in (96,108,120)) else 0
    if n<168:
        # 4-frame superblocks with a deterministic, irregular split.
        a=(p.seed+int(n//4)*2654435761)&0xffffffff
        split=1+((a^(a>>13))%3)
        return ((a>>5)+(n%4>=split))%3
    if n>=270: return 0
    if n>=246 and probe(p,n)<45: return 0
    if n<216 and n<168+(1-p.tbase)*33: return 1
    return 2
