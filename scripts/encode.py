"""Encode the graded RGB frames, explicitly converting sRGB to tagged BT.709."""
import argparse
import json
import subprocess
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'deliver'
WORK=ROOT/'renders/encode'
WORK.mkdir(parents=True,exist_ok=True)
TAGS=['-color_primaries','bt709','-color_trc','bt709','-colorspace','bt709','-color_range','tv',
      '-bsf:v','h264_metadata=colour_primaries=1:transfer_characteristics=1:matrix_coefficients=1:video_full_range_flag=0']

def encode(name,source,target,low=False):
    # Leave chroma headroom on warm metal edges before the alarm. A 4:2:0 block
    # can otherwise reconstruct dark foil highlights as isolated saturated red.
    filt=("huesaturation=colors=r+y+m:saturation=-0.44:lightness=1:enable='between(n,12,221)',"
          'format=gbrp16le,zscale=pin=709:tin=iec61966-2-1:min=gbr:rin=full:p=709:t=709:m=gbr:r=full,'
          'format=gbrp16le,scale='+('720:1280:' if low else '')+'out_color_matrix=bt709:out_range=tv:flags=lanczos,format=yuv420p,'
          "lutyuv=u='if(lt(val,128),128+0.52*(val-128),val)':"
          "v='if(gt(val,128),128+0.58*(val-128),val)':enable='between(n,12,221)'")
    base=['ffmpeg','-nostdin','-hide_banner','-loglevel','error','-y','-framerate','30','-start_number','0',
          '-i',str(source/'%04d.png'),'-i',str(OUT/'audio/mix.wav'),'-map','0:v:0','-map','1:a:0','-frames:v','288',
          '-vf',filt,'-c:v','libx264','-preset','medium','-threads','6','-pix_fmt','yuv420p','-g','48',*TAGS]
    if name=='ig':
        rate=['-b:v','16M','-passlogfile',str(WORK/'ig')]
        subprocess.run([*base,*rate,'-pass','1','-an','-f','null','-'],check=True)
        video=[*rate,'-pass','2']
    else: video=['-b:v','2500k','-maxrate','2500k','-bufsize','5000k'] if low else ['-crf','15']
    subprocess.run([*base,*video,'-c:a','aac','-b:a','320k','-movflags','+faststart',str(target)],check=True)
    p=subprocess.run(['ffprobe','-v','error','-show_streams','-show_format','-of','json',str(target)],capture_output=True,check=True)
    (ROOT/'board'/f'probe-{name}.json').write_bytes(p.stdout)
    streams=json.loads(p.stdout)['streams'];v=next(s for s in streams if s['codec_type']=='video')
    assert all(v[k]=='bt709' for k in ('color_space','color_transfer','color_primaries'))
    assert int(v['nb_frames'])==288 and v['r_frame_rate']=='30/1' and v['color_range']=='tv'
    print(name,v['width'],v['height'],v['bit_rate'],v['duration'],flush=True)

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--only',choices=['ig','master','clean','platform'])
    for name in ([p.parse_args().only] if p.parse_args().only else ['ig','master','clean','platform']):
        src=ROOT/'renders'/('clean' if name=='clean' else 'comp')
        target=(WORK/'720p-check.mp4') if name=='platform' else OUT/f'cell21700_{name}.mp4'
        encode(name,src,target,name=='platform')
