"""Write the component schedule and draw the pre-model diagnostic timing board."""
from pathlib import Path
from math import cos, sin, pi, radians
import json
from PIL import Image, ImageDraw, ImageFont
import numpy as np
from cell import *

ROOT=Path(__file__).resolve().parents[1]
B=ROOT/"board"
B.mkdir(exist_ok=True)
def font(size,mono=False):
    return ImageFont.truetype(str(ROOT/"fonts"/("FiraMono-Regular.ttf" if mono else "SpaceGrotesk.ttf")),size)

intro = """# 21700 • object study

An unmarked 21 × 70 mm energy cell with a wound NMC positive electrode, graphite-rich negative electrode, a hollow mandrel bore and a resettable cap PTC. Each ID denotes a tracked component or a group of turns. Six telescoping bands reveal one continuous wound laminate. The split, the motion of the welds and the sliding crimp are exploded-view conventions.

## Evidence and model choices

| Quantity | Value used in the picture | Basis |
|---|---|---|
| Ambient and charge interval | 25 °C ambient, 0–45 °C rated charging | The M50A energy-cell sheet gives 0–45 °C for charge and −30–60 °C for discharge. The warm scan from 25 to 45 occupies part of that charge range. [Manufacturer sheet](https://www.molicel.com/wp-content/uploads/INR21700M50A_1.4_Product-Data-Sheet-of-INR-21700-M50A-80097.pdf) |
| Alarm at 60 °C | A diagnostic alarm at the upper discharge rating | The charge-temperature violation begins at 45 °C. The earlier charge warning and the later over-limit plate have distinct meanings. |
| Abusive charge | A nominal 3C scenario, hidden from the HUD | The reference 5 Ah cell has a 0.5C standard charge. A separate high-energy 21700 study reports 0.3C standard and 0.7C rapid for its M50T. A 3C fault is six times the first reference's standard charge and about 4.3 times the second reference's rapid charge. The temperature history is prescribed. The sources give no validated 3C thermal trajectory for this composite cell. [Comparative charge study, table 4](https://www.mdpi.com/2313-0105/9/2/83) |
| PTC switch | 90 °C at the ring at frame 234 | A cylindrical closure patent specifies a polymer PTC transition between 80 and 100 °C. The film chooses a point within this design range. PTC resistance rises steeply, limiting current. The simulated charger then latches off, providing the zero-current cooling interval. [Cap assembly](https://patents.google.com/patent/CN102694135A/en) |
| CID and vent | Intact throughout | The tab attaches to the current-collector plate below the diaphragm. A spot weld joins the contact to the movable diaphragm. Pressure can break this link before a higher-pressure vent opens. The metal pair forms a single interrupt assembly. The scenario assumes pressure below activation. [Experimental protection study](https://www.mdpi.com/1996-1073/17/19/4785) |
| Hot spot | Core probe peaks at 95 °C, frame 240 | An illustrative post-cut probe lag includes residual heat from ongoing local reactions or redistribution from hotter unresolved material. A passive body cannot increase its global maximum through conduction alone. The peak is the highest displayed probe reading. Cooling establishes thermal recovery only. |
| Thermal runaway reference | 132 °C, labelled as an ARC study reference | Shelke et al. predicted onset between 131 and 132 °C for their 21700 using a model validated against thermal-abuse experiments. Chemistry, state of charge, heating protocol and onset definition affect this reference. [Warwick study](https://wrap.warwick.ac.uk/id/eprint/166297/) |
| Geometry | Generic 21.00 mm × 70.00 mm envelope | Chen et al. measured this envelope for an energy cell. The M50A sheet gives maximum dimensions of 21.7 mm and 70.2 mm. Internal construction here combines measured laminate dimensions with explicitly assumed closure dimensions. [Teardown](https://doi.org/10.1149/1945-7111/ab9050) |

### Scale and time

`T(v) = 25 + 70 v^1.6` °C. The inverse gives 0.64841978 at 60 °C. The extra brown stop there holds the cold side of the boundary. Temperatures describe local probes on parts. A field pass can show colder regions of the same part. Iridescent highlights and copper are graded below the pre-alarm red test.

| Frames | Beat | Simulated time |
|---|---|---|
| 0–167 | Ambient survey, separation, core acquisition and reverse seating | Thermal clock held at 00:00 |
| 168–215 | Simulated charging, positive tab and core lead | 240×, from 00:00 to 06:16 |
| 216–245 | Warning, 60 °C crossed at 222, PTC at 234, core peak at 240 | 240×, crossing at 07:12, trip at 08:48, peak at 09:36 |
| 246–287 | Heat leaves the surface and negative end first. Charger stays latched off. The final portrait closes the optical loop. | At 246 the clock reads 10:24. Cooling is compressed 1800× through 270, reaching 34:24. The clean portrait hides the clock. |

The recovery period includes heat loss to ambient. The PTC returns to its low-resistance state in the simulated tail, with charger power still off. The clock and stylized field describe a scenario, separate from the experimentally sourced component ratings.

### Dimensions

The Python dictionary `D` is the authoritative drawing table. Local axes use millimetres with positive z toward the button and z = 0 at mid-height. Fine geometry can be enlarged for visibility.

| Drawing constant | Value | Basis |
|---|---:|---|
"""
def write_notes():
    values=[]
    for k,v in D.items():
        basis="Chen et al., measured layer or envelope" if k in {"height","outer_d","al_um","cu_um","positive_um","negative_um","separator_um"} else "Illustrator's closure or winding dimension"
        values.append(f"| {k} | {v} {'µm' if k.endswith('_um') else 'mm'} | {basis} |")
    schedule=["","### Tracked component schedule","","The winding pitch is exaggerated to reveal the bare collector margin, granular coating and separator edge. The actual double-sided stack repeats at roughly 0.374 mm per turn. The six bands share one spiral phase. The SEI and absorbed electrolyte remain within the anode and porous laminate. Each weld ID represents a tracked weld region.","","| ID | Component | Group | Primary material | Centre z, mm | Explode Δx / Δy / Δz, mm | Heat weight |","|---|---|---|---|---:|---|---:|"]
    for p in PARTS: schedule.append(f"| {p.id} | {p.name} | {p.grp} | {p.material} | {p.z} | {' / '.join(map(str,p.xv))} | {p.tbase:.2f} |")
    (B/'OBJECT.md').write_text(intro+'\n'.join(values+schedule)+'\n',encoding='utf-8')

def draw_frame(f):
    w,h=540,537
    light=f<12 or f>=270
    bg=(229,229,222) if light else (18,22,29)
    ink=(28,34,41) if light else (203,213,226)
    im=Image.new("RGB",(w,h),bg)
    d=ImageDraw.Draw(im)
    d.text((20,16),f"{f:03d}",font=font(24,True),fill=ink)
    d.text((520,18),act(f).upper(),font=font(18),anchor="ra",fill=ink)
    angle=radians(-27)
    def xy(x,z):
        return (270+x*cos(angle)+z*sin(angle),268+x*sin(angle)-z*cos(angle))
    zoom=1.52 if 12<=f<168 else 4.
    if act(f)=="core lock":
        points=[]
        for t in np.linspace(0,pi*2*15,2600):
            rr=13+148*t/(pi*2*15)
            points.append((270+rr*cos(t),260+.75*rr*sin(t)))
        d.line(points,fill=(183,205,217),width=3)
    else:
        for p in PARTS:
            s=spread(p,f)
            z=(p.z+p.xv[2]*s)*zoom
            rad=10 if p.id in ("P01","P03","P11") else (int(p.id[1:])-4)*1.4+1.2 if p.material=="Laminate" else 7.5
            rad*=zoom
            height=61*zoom if p.id in ("P01","P03","P11","P12") or p.material=="Laminate" else 1.1*zoom
            val=value(probe(p,f))
            col=tuple(bytes.fromhex(min(PALETTE,key=lambda v:abs(v[0]-val))[1])) if f>=168 and f<270 else ink
            if f>=168 and f<270 and val<.2: col=(72,103,167)
            if not light and p.grp=="shell" and f<168: col=(102,134,161)
            corners=[xy(x,zz) for x,zz in [(-rad,z-height/2),(rad,z-height/2),(rad,z+height/2),(-rad,z+height/2),(-rad,z-height/2)]]
            d.line(corners,fill=col,width=2)
    lead=max(PARTS,key=lambda p:probe(p,f))
    d.text((20,490),f"{lead.id}   {probe(lead,f):04.1f} °C",font=font(20,True),fill=ink)
    d.text((520,490),ptc(f),font=font(20,True),fill=ink,anchor="ra")
    return im

if __name__=="__main__":
    write_notes()
    sheet=Image.new("RGB",(8*190,6*189+62),(36,40,47))
    ImageDraw.Draw(sheet).text((12,12),"21700   /   TIMING STUDY     •     SIX-FRAME INTERVAL",font=font(26),fill="white")
    for n,f in enumerate(range(0,288,6)):
        tile=draw_frame(f)
        sheet.paste(tile.resize((188,187),Image.Resampling.LANCZOS),((n%8)*190,(n//8)*189+62))
    sheet.save(B/'study-sheet.jpg',quality=95)
    panel=Image.new("RGB",(1080,537)); panel.paste(draw_frame(234)); panel.paste(draw_frame(240),(540,0))
    panel.save(B/'study-detail.png')
