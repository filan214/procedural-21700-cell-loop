"""Render resumable Cycles sequences with one Blender process per stage."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import struct
import subprocess
import sys
import time
from PIL import Image

ROOT=Path(__file__).resolve().parents[1]
BLENDER=shutil.which('blender') or str(Path(os.environ.get('ProgramFiles','C:/Program Files'))/'Blender Foundation/Blender 5.2/blender.exe')
STILLS={0:'hook',114:'winding',240:'limit',262:'recovery',280:'clean'}
SOURCE=('geometry.py','scene.py','shaders.py','camera.py','cell.py')

def valid(path,width,height):
    if not path.is_file() or path.stat().st_size<40:return False
    with path.open('rb') as stream:
        header=stream.read(29)
        stream.seek(-12,2)
        end=stream.read(12)
    return (header[:8]==b'\x89PNG\r\n\x1a\n' and len(header)==29 and
            struct.unpack('>II',header[16:24])==(width,height) and header[24:26]==b'\x10\x06'
            and end[4:8]==b'IEND')

def run_blender(stage,ids,size,save=False):
    out=ROOT/'renders'/stage
    out.mkdir(parents=True,exist_ok=True)
    digest=hashlib.sha256()
    for path in [*(ROOT/'scripts'/s for s in SOURCE),*sorted((ROOT/'renders/cache').glob('P*.npz'))]:
        digest.update(path.read_bytes())
    sig=digest.hexdigest()
    manifest=out/'source.sha256'
    can_resume=manifest.exists() and manifest.read_text().strip()==sig
    if not can_resume and any(out.glob('*.png')):
        raise ValueError(f'Existing {stage} frames differ from the source fingerprint. Move the old set before restarting.')
    manifest.write_text(sig)
    width,height=1080*size//100,1920*size//100
    todo=[f for f in ids if not valid(out/f'{f:04d}.png',width,height)]
    if not todo and not (save and not (ROOT/'deliver/21700.blend').exists()): return
    args=[BLENDER,'-b','--factory-startup','--python-exit-code','1','-P','scripts/scene.py','--',
          '--size',str(size),'--quality','final','--output',str(out)]
    if todo:args+=['--frames',','.join(map(str,todo))]
    if save:args+=['--save','--track','--track2d']
    with (ROOT/'board'/f'{stage}-render.log').open('a',encoding='utf-8') as log:
        result=subprocess.run(args,cwd=ROOT,stdout=log,stderr=subprocess.STDOUT)
    result.check_returncode()
    missing=[f for f in ids if not valid(out/f'{f:04d}.png',width,height)]
    if missing:raise RuntimeError(f'Invalid output for frames {missing}')

def stills():
    from vision import compose
    out=ROOT/'deliver/stills'
    out.mkdir(exist_ok=True)
    for f,name in STILLS.items():
        im=compose(ROOT/'renders/still-raw'/f'{f:04d}.png',f)
        assert im.size==(2160,3840)
        im.save(out/f'{f:04d}_{name}.png',compress_level=4)
    # Centre crop on Instagram retains y=240..1680 from the 9:16 canvas.
    cover=compose(ROOT/'renders/still-raw/0000.png',0,clean=True)
    cover.resize((1080,1920),Image.Resampling.LANCZOS).save(ROOT/'deliver/cover.png',compress_level=5)

def composite_stream():
    from vision import _frame_pair, load_track
    comp,clean=ROOT/'renders/comp',ROOT/'renders/clean'
    comp.mkdir(exist_ok=True);clean.mkdir(exist_ok=True)
    boxes=ROOT/'board/hud-boxes.json'
    records={}
    frames=set(range(288))
    track=load_track()
    last_progress=time.monotonic()
    while frames:
        available=[f for f in sorted(frames) if valid(ROOT/'renders/raw'/f'{f:04d}.png',1080,1920)]
        if not available:
            if time.monotonic()-last_progress>1800:
                raise TimeoutError('No complete new render for thirty minutes')
            time.sleep(5)
            continue
        for f in available:
            name=f'{f:04d}.png'
            film,plain,labels=_frame_pair(ROOT/'renders/raw'/name,f,track,None)
            for dest,img in ((comp,film),(clean,plain)):
                tmp=dest/(name+'.tmp')
                img.save(tmp,format='PNG',compress_level=2)
                os.replace(tmp,dest/name)
            records[str(f)]=labels
            frames.remove(f)
        tmp=boxes.with_suffix('.tmp')
        tmp.write_text(json.dumps(records,separators=(',',':')),encoding='utf-8')
        os.replace(tmp,boxes)
        last_progress=time.monotonic()
    print('288 composited frames and clean plates verified.',flush=True)

def finish(composited=False):
    py=sys.executable
    def script(path,*args):
        subprocess.run([py,str(ROOT/'scripts'/path),*args],cwd=ROOT,check=True)
    if not composited:
        script('vision.py','--source','renders/raw','--output','renders/comp','--clean-output','renders/clean')
    script('sheets.py','film','renders/comp','board/final-sheet.jpg')
    if not composited:stills()
    script('encode.py')
    script('quality.py')

def after_raw():
    # A render finishes its PNG before Blender flushes the scene completion message.
    # Start the next GPU job only once both the raw batch and the CPU plates are complete.
    raw=ROOT/'renders/raw'
    previous=-1;latest=time.monotonic()
    while True:
        count=len(list(raw.glob('*.png')))
        if count!=previous:
            previous=count;latest=time.monotonic()
        if count==288 and len(list((ROOT/'renders/comp').glob('*.png')))==288:
            log=(ROOT/'board/raw-render.log').read_text(encoding='utf-8',errors='replace')
            if 'Scene finished.' in log and len(json.loads((ROOT/'board/hud-boxes.json').read_text()))==288:
                break
        if time.monotonic()-latest>1800:raise TimeoutError('The main render has stopped advancing.')
        time.sleep(10)
    subprocess.run([sys.executable,'scripts/sheets.py','film','renders/comp','board/final-sheet.jpg'],cwd=ROOT,check=True)
    # Encoding uses libx264 on the CPU. The native stills have exclusive access to Cycles.
    with (ROOT/'board/encode-quality.log').open('w',encoding='utf-8') as log:
        post=subprocess.Popen([sys.executable,'scripts/production.py','encode'],cwd=ROOT,stdout=log,stderr=subprocess.STDOUT)
        try:
            run_blender('still-raw',list(STILLS),200)
            stills()
        finally:
            code=post.wait()
        if code:raise RuntimeError(f'Encode/QA process exited with {code}')
    subprocess.run([sys.executable,'scripts/report.py'],cwd=ROOT,check=True)

if __name__=='__main__':
    ap=argparse.ArgumentParser();ap.add_argument('stage',choices=('raw','still-raw','after-raw','stream','encode','stills','finish'));args=ap.parse_args()
    if args.stage=='raw':
        first=[0,110,200,240,262,280,287]
        run_blender('raw',first+[f for f in range(288) if f not in first],100,True)
    elif args.stage=='still-raw':run_blender('still-raw',list(STILLS),200)
    elif args.stage=='stream':composite_stream()
    elif args.stage=='encode':finish(composited=True)
    elif args.stage=='stills':stills()
    elif args.stage=='after-raw':after_raw()
    else:finish()
