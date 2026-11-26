"""Measure the rendered assembly, colour, temporal luminance and UI constraints."""
import argparse
import json
import itertools
import subprocess
from pathlib import Path
import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont
from cell import ACTS, PARTS, probe, state, ptc, sim_seconds, compression, RUNAWAY_REF, temperature

ROOT=Path(__file__).resolve().parents[1]
B=ROOT/'board'
CHECK=(0,110,200,222,240,262)
cv2.setNumThreads(2)

def assembly():
    track=json.loads((B/'track2d.json').read_text(encoding='utf-8-sig'))
    assert [f['frame'] for f in track]==list(range(288))
    spread=[];boxes=[];error=[]
    for f,row in enumerate(track):
        rr=row['parts']
        geom=np.array([rr[p.id]['box'] for p in PARTS])
        centres=(geom[:,:2]+geom[:,2:])*.5
        spread.append(float(np.linalg.norm(centres-centres.mean(0),axis=1).mean()))
        boxes.append(np.r_[geom[:,:2].min(0),geom[:,2:].max(0)])
        for p in PARTS:
            error.append(abs(temperature(rr[p.id]['v'])-probe(p,f)))
    jumps={str(f):abs(spread[f]-spread[f-1]) for f,_ in ACTS}
    dv=np.diff(spread[132:168])
    hot=[max(probe(p,f) for p in PARTS) for f in range(288)]
    results=dict(boundary_spread_jumps_px=jumps,largest_jump_px=max(jumps.values()),
                 loop_box_edge_deltas_px=np.abs(boxes[-1]-boxes[0]).tolist(),
                 reassembly_largest_increase_px=float(max(0.,dv.max())),
                 track_max_temperature_error_C=max(error),
                 maximum_before_frame222_C=max(hot[:222]),first_over_60=next(i for i,v in enumerate(hot) if v>60),
                 peak_frame=int(np.argmax(hot)),peak_C=max(hot),reference_C=RUNAWAY_REF,
                 ptc_ring_at_234=probe(PARTS[14],234),all_recovered_at_269_C=hot[269])
    audit=[]
    for f in CHECK:
        hottest=max(PARTS,key=lambda p:probe(p,f))
        audit.append(dict(frame=f,sim_seconds=sim_seconds(f),compression=compression(f),ptc=ptc(f),cid='INTACT',
                          hottest=hottest.id,temperature=round(probe(hottest,f),2),
                          part_temperatures={p.id:round(temperature(track[f]['parts'][p.id]['v']),2) for p in PARTS}))
    (B/'readings.json').write_text(json.dumps(audit,indent=2))
    return results

def picture():
    source=ROOT/'renders/comp'; reds=[];greens=[];changes=[];last_direction=None
    # Full-frame population is used for HSV. Relative luminance is computed in linear light.
    srgb=np.arange(256,dtype=np.float32)/255
    lut=np.where(srgb<=.04045,srgb/12.92,((srgb+.055)/1.055)**2.4)
    for n in range(-30,288):
        f=n%288
        rgb=cv2.imread(str(source/f'{f:04d}.png'),cv2.IMREAD_COLOR)
        assert rgb is not None and rgb.shape==(1920,1080,3)
        if n>=0:
            hsv=cv2.cvtColor(rgb,cv2.COLOR_BGR2HSV)
            h,s,v=cv2.split(hsv);vivid=(s>127.5)&(v>89.25)
            if f<222: reds.append(int(np.count_nonzero(vivid&((h<11)|(h>169)))))
            greens.append(int(np.count_nonzero(vivid&(h>=36)&(h<=85))))
        luminance=.0722*lut[rgb[:,:,0]]+.7152*lut[rgb[:,:,1]]+.2126*lut[rgb[:,:,2]]
        if last_direction is None:
            low=luminance.copy();high=luminance.copy()
            last_direction=np.zeros(luminance.shape,dtype=np.int8)
            continue
        np.minimum(low,luminance,out=low);np.maximum(high,luminance,out=high)
        rise=(last_direction!=1)&(luminance-low>=.10)&(low<.80)
        fall=(last_direction!=-1)&(high-luminance>=.10)&(luminance<.80)
        last_direction[rise]=1;last_direction[fall]=-1
        high[rise]=luminance[rise];low[fall]=luminance[fall]
        plus=rise.mean();minus=fall.mean()
        if n>=0 and max(plus,minus)>=.25:
            changes.append((f,1 if plus>minus else -1,round(float(max(plus,minus)),4)))
    def pairs(start):
        seq=sorted(((f-start)%288,direction) for f,direction,_ in changes if (f-start)%288<=30)
        complete=0;unpaired=0
        for _,direction in seq:
            if unpaired==-direction:
                complete+=1;unpaired=0
            else:unpaired=direction
        return complete
    result=dict(prealarm_red_pixels_sum=sum(reds),prealarm_red_pixels_max=max(reds),green_pixels_max=max(greens),
                opposing_flash_pairs_max_per_30_frames=max(pairs(f) for f in range(288)),
                qualifying_luminance_changes=changes)
    alpha=[]
    for f in (0,287):
        raw=cv2.imread(str(ROOT/'renders/raw'/f'{f:04d}.png'),cv2.IMREAD_UNCHANGED)
        x,y,w,h=cv2.boundingRect((raw[:,:,3]>655).astype(np.uint8))
        alpha.append([x,y,x+w,y+h])
    result['raster_box_at_1pct_alpha']=alpha
    result['raster_box_edge_deltas_px']=np.abs(np.subtract(*alpha)).tolist()
    return result

def overlays():
    from PIL import ImageChops
    font=ImageFont.truetype(str(ROOT/'fonts/FiraMono-Regular.ttf'),20)
    board=Image.new('RGB',(360*3,660*2),(22,25,28))
    compressed=Image.new('RGB',(720*3,444*2),(20,22,25))
    cap=cv2.VideoCapture(str(ROOT/'renders/encode/720p-check.mp4'))
    for i,f in enumerate(CHECK):
        with Image.open(ROOT/'renders/comp'/f'{f:04d}.png') as src:
            img=src.convert('RGBA')
        zone=Image.new('RGBA',img.size);d=ImageDraw.Draw(zone)
        for bounds in [(0,0,1079,249),(0,1501,1079,1919),(931,1000,1079,1500)]:
            d.rectangle(bounds,fill=(234,101,160,52),outline=(236,109,170,185),width=3)
        thumb=Image.alpha_composite(img,zone).convert('RGB').resize((360,640),Image.Resampling.LANCZOS)
        x=i%3*360;y=i//3*660;board.paste(thumb,(x,y));ImageDraw.Draw(board).text((x+5,y+638),f'F {f:03d}',font=font,fill='white')
        cap.set(cv2.CAP_PROP_POS_FRAMES,f);ok,arr=cap.read();assert ok and arr.shape[:2]==(1280,720)
        comp=Image.fromarray(cv2.cvtColor(arr,cv2.COLOR_BGR2RGB))
        x=i%3*720;y=i//3*444
        compressed.paste(comp.crop((0,158,720,350)),(x,y))
        compressed.paste(comp.crop((0,798,720,1028)),(x,y+192))
        ImageDraw.Draw(compressed).text((x+5,y+418),f'F {f:03d}',font=font,fill='white')
    cap.release();board.save(B/'safe-band.jpg',quality=95);compressed.save(B/'720p-type.png')

def labels():
    placements=json.loads((B/'hud-boxes.json').read_text(encoding='utf-8'))
    assert {int(k) for k in placements}==set(range(288))
    overlap=[]; unsafe=[]; mismatch=[]; readback=[]
    total=0
    for f in range(288):
        items=placements[str(f)]
        total+=len(items)
        for item in items:
            l,t,r,b=item['box']
            if l<0 or r>1080 or t<250 or b>1500 or (r>930 and b>1000):
                unsafe.append([f,item['name']])
        for a,b in itertools.combinations(items,2):
            u,v=a['box'],b['box']
            if min(u[2],v[2])>max(u[0],v[0]) and min(u[3],v[3])>max(u[1],v[1]):
                overlap.append([f,a['name'],b['name']])
        if f<6 or f>=270:
            if items:mismatch.append([f,'Graphics in clean portrait'])
            if f==0:readback.append('Frame zero. Glass acquisition. No numbers on screen. The thermal clock is held at ambient.')
            continue
        lookup={item['name']:item['text'] for item in items}
        pid=lookup['probe identity'].split()[0]
        p=next(p for p in PARTS if p.id==pid)
        sec=int(sim_seconds(f))
        expected={'probe reading':f'{probe(p,f):.1f} °C','device states':f'PTC {ptc(f)}   /   CID INTACT',
                  'simulated time':f'{sec//60:02d}:{sec%60:02d}  /  '+(f'{compression(f)}×' if compression(f) else 'HOLD')}
        for k,v in expected.items():
            if lookup[k]!=v:mismatch.append([f,k,v,lookup[k]])
        if f in CHECK:
            readback.append(f"Frame {f}. "+'. '.join(item['text'] for item in items)+'.')
    (B/'readback.txt').write_text('\n\n'.join(readback),encoding='utf-8')
    return dict(placed_labels=total,unsafe=unsafe,overlaps=overlap,telemetry_mismatches=mismatch)

def compression_check():
    cap=cv2.VideoCapture(str(ROOT/'renders/encode/720p-check.mp4'))
    boxes=json.loads((B/'hud-boxes.json').read_text(encoding='utf-8'))
    e=np.arange(256,dtype=np.float32)/255.
    lin=np.where(e<=.04045,e/12.92,((e+.055)/1.055)**2.4)
    rec709=(255*np.where(lin<.018,4.5*lin,1.099*np.power(lin,.45)-.099)).astype(np.uint8)
    measurements=[]
    for f in range(288):
        ok,pic=cap.read();assert ok
        original=cv2.imread(str(ROOT/'renders/comp'/f'{f:04d}.png'))
        ref=cv2.cvtColor(cv2.resize(rec709[original],(720,1280),interpolation=cv2.INTER_AREA),cv2.COLOR_BGR2GRAY)
        target=cv2.cvtColor(pic,cv2.COLOR_BGR2GRAY)
        for row in boxes[str(f)]:
            x,y,r,b=np.rint(np.array(row['box'])*2/3).astype(int)
            sl=np.s_[max(0,y-1):b+2,max(0,x-1):r+2]
            a=ref[sl].astype(np.float32);v=target[sl].astype(np.float32)
            # Local high-pass reduces the contribution of the object's broad lighting gradients.
            a-=cv2.GaussianBlur(a,(0,0),1.7);v-=cv2.GaussianBlur(v,(0,0),1.7)
            corr=float((a*v).sum()/max(1e-9,np.sqrt((a*a).sum()*(v*v).sum())))
            measurements.append((round(corr,4),f,row['name'],row['text']))
    cap.release();measurements.sort()
    scores=[m[0] for m in measurements]
    return dict(label_regions=len(scores),median_detail_correlation=float(np.median(scores)),
                fifth_percentile_detail_correlation=float(np.percentile(scores,5)),lowest=measurements[:8])

def decoded_file(path):
    # Measure the release after YUV 4:2:0 chroma reconstruction and the return to sRGB.
    proc=subprocess.Popen(['ffmpeg','-v','error','-i',str(path),
                           '-an','-vf','zscale=pin=709:tin=709:min=709:rin=limited:p=709:t=iec61966-2-1:m=gbr:r=full,format=gbrp,format=rgb24',
                           '-pix_fmt','rgb24','-f','rawvideo','pipe:1'],stdout=subprocess.PIPE)
    reds=[];greens=[];count=0
    while True:
        data=proc.stdout.read(1080*1920*3)
        if not data:break
        image=np.frombuffer(data,np.uint8).reshape(1920,1080,3)
        h,s,v=cv2.split(cv2.cvtColor(image,cv2.COLOR_RGB2HSV))
        vivid=(s>127)&(v>89)
        red=int(np.count_nonzero(vivid&((h<11)|(h>169))))
        green=int(np.count_nonzero(vivid&(h>=36)&(h<=85)))
        if count<222 and red:reds.append((count,red))
        if green:greens.append((count,green))
        count+=1
    assert proc.wait()==0 and count==288
    return dict(checked_frames=count,prealarm_red_pixels=sum(n for _,n in reds),
                frames_with_red=reds,green_pixels=sum(n for _,n in greens),frames_with_green=greens)

def decoded_colour():
    return {name:decoded_file(ROOT/'deliver'/f'cell21700_{name}.mp4')
            for name in ('ig','master','clean')}

if __name__=='__main__':
    stages=[('assembly',assembly),('picture',picture),('labels',labels),('compression',compression_check),
            ('decoded-colour',decoded_colour),('overlays',overlays)]
    ap=argparse.ArgumentParser();ap.add_argument('--only',choices=[s for s,_ in stages]);a=ap.parse_args()
    for stage,fn in stages:
        if a.only and a.only!=stage:continue
        result=fn()
        if result is not None:
            (B/f'quality-{stage}.json').write_text(json.dumps(result,indent=2));print(json.dumps(result,indent=2))
