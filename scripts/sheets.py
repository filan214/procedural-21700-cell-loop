"""Make numbered contact sheets and 1:1 detail comparisons without resampling the crops."""
import argparse
import json
import math
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont
import numpy as np

ROOT=Path(__file__).resolve().parents[1]
font=lambda n,mono=False:ImageFont.truetype(str(ROOT/'fonts'/('FiraMono-Regular.ttf' if mono else 'SpaceGrotesk.ttf')),n)

def plate(path,light):
    with Image.open(path) as source:
        img=source.convert('RGBA')
    paper=Image.new('RGBA',img.size,(219,221,218,255) if light else (16,19,25,255))
    return Image.alpha_composite(paper,img).convert('RGB'),img.getchannel('A')

def build(source,mode,output,frames):
    tracking=ROOT/'board/track2d.json'
    track=json.loads(tracking.read_text(encoding='utf-8')) if mode!='look' and tracking.exists() else []
    if mode=='look':
        items=[(source/f'{g}_{p}.png',f'{g.upper()}   /   {p.upper()}',p=='glass')
               for g in ('assembled','exploded','core','cap') for p in ('solid','glass','field')]
        cols,tw=3,215
    else:
        ids=range(0,288,6) if not frames else [int(f) for f in frames.split(',')]
        items=[(source/f'{f:04d}.png',f'F {f:03d}',f<12 or f>=270) for f in ids]
        cols,tw=(8,146) if len(items)>12 else (len(items),200)
    th=round(tw*16/9); rows=math.ceil(len(items)/cols)
    sheet=Image.new('RGB',(cols*(tw+4)+16,61+rows*(th+32)),(26,29,35))
    draw=ImageDraw.Draw(sheet)
    draw.text((10,10),{'look':'21700    /    MATERIAL STUDY','extremes':'21700    /    EXPOSURE AND TEMPERATURE','film':'21700    /    SIX-FRAME INTERVAL'}[mode],
              fill=(230,232,233),font=font(22))
    details=[]
    for i,(path,label,light) in enumerate(items):
        image,alpha=plate(path,light)
        x=8+(i%cols)*(tw+4); y=54+(i//cols)*(th+32)
        sheet.paste(image.resize((tw,th),Image.Resampling.LANCZOS),(x,y))
        draw.text((x,y+th+4),label,font=font(13,True),fill=(223,226,230))
        if (mode=='look' and i in (1,6,7,9,10,11)) or (mode!='look' and (len(items)<=8 or label in ('F 000','F 108','F 240','F 264','F 282'))):
            bbox=alpha.getbbox() or (0,0,*image.size)
            x0,y0,x1,y1=bbox
            crop=260
            cx=(x0+x1)//2
            cy=int(y0+(y1-y0)*(.40 if mode=='look' else .45))
            if mode!='look' and track:
                frame=int(path.stem)
                if frame<12 or frame>=270:
                    # The crown contains the cap tool marks and the hook's exposed collector edges.
                    box=track[frame]['parts']['P21' if frame<12 else 'P04']['box']
                    cx=(box[0]+box[2])*image.width/2160
                    cy=(box[1]+box[3])*image.height/3840
                elif 90<=frame<132:
                    cx=.5*image.width
                    cy=890*image.height/1920
                elif 216<=frame<246:
                    box=track[frame]['parts']['P15']['box']
                    cx=(box[0]+box[2])*image.width/2160
                    cy=(box[1]+box[3])*image.height/3840
            cx,cy=round(cx),round(cy)
            left=max(0,min(image.width-crop,cx-crop//2)); top=max(0,min(image.height-crop,cy-crop//2))
            details.append((image.crop((left,top,left+crop,top+crop)),label))
    sheet.save(output,quality=94)
    cols=min(3,len(details));rows=math.ceil(len(details)/cols)
    det=Image.new('RGB',(cols*264,rows*296),(26,29,35));dd=ImageDraw.Draw(det)
    for i,(im,label) in enumerate(details):
        x=i%cols*264;y=i//cols*296;det.paste(im,(x,y));dd.text((x+3,y+265),label,font=font(14,True),fill='white')
    det.save(output.with_name(output.stem+'-detail.png'))

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('mode',choices=['look','extremes','film']);p.add_argument('source',type=Path)
    p.add_argument('output',type=Path);p.add_argument('--frames',default='')
    a=p.parse_args();build(a.source,a.mode,a.output,a.frames)
