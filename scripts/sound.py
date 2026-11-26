"""Synthesize a periodic stereo score. NumPy makes the audio; FFmpeg meters it."""
import csv
import json
import re
import subprocess
import wave
from pathlib import Path
import numpy as np

from cell import BY_ID, probe

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'deliver/audio'
OUT.mkdir(parents=True,exist_ok=True)
SR=48000
SPF=SR//30
N=288*SPF
tracks={k:np.zeros((N*2,2),dtype=np.float64) for k in ('mechanics','charger','data')}
cues=[]

def tone(f, seconds, name, group, hz, body, decay, amp, pan=0, reverse=False):
    motion='reversed' if reverse else 'forward'
    cues.append((f,name,f'{group} | {body}, {hz:g} Hz, {seconds:.3f} s, decay {decay:g}/s, gain {amp:g}, pan {pan:+.2f}, {motion}'))
    t=np.arange(round(seconds*SR))/SR
    rng=np.random.default_rng(21700+f*31+sum(map(ord,name)))
    noise=rng.normal(size=len(t))
    grain=np.diff(noise,prepend=0)*.30
    if body=='metal':
        sig=sum(w*np.sin(2*np.pi*(hz*k*t+12*(1-np.exp(-t*80))*.04))
                *np.exp(-k*t*8) for k,w in ((1,1),(2.71,.45),(4.62,.23),(7.92,.14)))
        sig+=grain*.35*np.exp(-t*65)
    elif body=='air':
        bands=np.fft.rfftfreq(len(t),1/SR)
        noise=np.fft.irfft(np.fft.rfft(noise)*np.exp(-.5*((bands-hz)/max(300,hz*.48))**2),n=len(t))
        sig=noise/(np.std(noise)+1e-9)*.58
    elif body=='tick':
        sig=np.sin(2*np.pi*hz*t)+.18*np.sin(2*np.pi*hz*3*t)+grain*.12
    else:
        phase=2*np.pi*(hz*t+65*(1-np.exp(-t*35))/35)
        sig=np.sin(phase)+.43*np.sin(phase*2)+.22*np.sin(phase*3)
    env=np.exp(-t*decay)*np.minimum(t/.0015,1)*np.minimum((seconds-t)/.004,1)
    sig=sig*env*amp
    if reverse: sig=sig[::-1]
    stereo=sig[:,None]*np.array([np.sqrt(1-pan),np.sqrt(1+pan)])
    for start in (f*SPF,N+f*SPF):
        m=min(len(stereo),2*N-start)
        tracks[group][start:start+m]+=stereo[:m]

tone(0,.43,'Acquisition downbeat','mechanics',84,'bass',12,.55)
tone(7,.11,'Hull return','data',1120,'tick',43,.045,.3)
for f,hz,amp,kind,pan in [(12,440,.28,'Sleeve release',-.35),(14,720,.12,'Washer lift',.13),
                         (16,148,.45,'Drawn can drop',.23),(18,930,.32,'Cap stack lifts',.42),
                         (21,1320,.14,'Cap contact floats',-.22),(25,645,.12,'Tab unfolds',.2),
                         (30,840,.09,'Separator clears',-.3),(37,1020,.07,'Winding travel',.13)]:
    tone(f,.23,kind,'mechanics',hz,'metal',20,amp,pan)
tone(12,.67,'Sleeve friction','mechanics',2900,'air',5,.17,-.28)
for f in (12,168,222):
    tone(f,.29,'Gate impact A','mechanics',118,'bass',18,.34)
    tone(f+6,.21,'Gate impact B','mechanics',295,'metal',25,.23,.17)
for f in (54,72,90,96,108,120,132,168,189,205,216,222,234,246,262):
    tone(f,.052,'Scan log tick','data',1220+(f%7)*95,'tick',80,.055,.18*np.sin(f))
for f in (96,108,120):
    tone(f,.27,'Core probe pulse','mechanics',190,'bass',14,.24)
for i,f in enumerate((137,145,150,155,159,162,165)):
    tone(f,.14,'Stack seat '+str(i+1),'mechanics',880-i*88,'metal',29,.11+i*.013,.30*(-1)**i)
tone(151,17/30,'Reverse pressure swell','mechanics',980,'air',7,.20,reverse=True)
tone(168,.32,'Crimp seated','mechanics',325,'metal',16,.32)
tone(216,.17,'Charge temperature warning','charger',720,'tick',19,.19)
for f in (222,228):
    tone(f,.16,'Over-limit alarm','charger',840,'tick',11,.19)
tone(234,.14,'PTC relay cut','mechanics',1220,'metal',64,.72)
tone(234,.20,'Relay body','mechanics',220,'bass',28,.32)
tone(246,.51,'Cooling release','mechanics',1250,'air',7,.18,.28)
tone(270,.52,'Portrait air','mechanics',2070,'air',8,.13,-.22)
tone(285,.26,'Loop return tail','data',1470,'tick',24,.021)
cues.extend([(168,'Charge coil energizes','charger | 110 Hz sine with third, fifth and seventh harmonics. Rise with the core temperature.'),
             (234,'Charge coil goes silent','charger | End the oscillator at the PTC contact opening. The relay is on the mechanics stem.')])

t=np.arange((234-168)*SPF)/SR
frame=168+t*30
temp=np.interp(frame,np.arange(168,235),[probe(BY_ID['P05'],f) for f in range(168,235)])
pitch=110*2**(2*np.clip((temp-25)/30,0,1)+.38*np.clip((temp-55)/40,0,1))
phase=2*np.pi*np.cumsum(pitch)/SR
coil=sum(a*np.sin(k*phase) for k,a in ((1,.87),(3,.22),(5,.105),(7,.038)))
coil*=.29*np.minimum(t/.032,1)*(.50+.50*(temp-25)/70)*(.96+.04*np.sin(2*np.pi*25*t))
# Sub-millisecond contact opening removes a digital discontinuity while preserving the hard cut.
coil[-24:]*=np.linspace(1,0,24)
for offset in (0,N):
    tracks['charger'][offset+168*SPF:offset+234*SPF]+=coil[:,None]
for key in tracks:
    a=tracks[key][N:].copy()
    mid=a.mean(axis=1); side=(a[:,0]-a[:,1])*.5
    freq=np.fft.rfftfreq(N,1/SR)
    side=np.fft.irfft(np.fft.rfft(side)*np.clip((freq-200)/100,0,1),n=N)
    tracks[key]=np.column_stack((mid+side,mid-side))
main_rms=np.linalg.norm(tracks['mechanics']+tracks['charger'])
tracks['data']*=main_rms*10**(-18/20)/np.linalg.norm(tracks['data'])
mix=sum(tracks.values())

def measure(signal):
    p=subprocess.run(['ffmpeg','-hide_banner','-nostats','-f','f32le','-ar',str(SR),'-ac',str(signal.shape[1]),
                      '-i','pipe:0','-af','loudnorm=I=-14:TP=-1.5:LRA=7:print_format=json',
                      '-f','null','-'],input=signal.astype('<f4').tobytes(),capture_output=True,check=True)
    data=json.loads(re.findall(r'\{[^{}]+\}',p.stderr.decode(errors='replace'))[-1])
    return float(data['input_i']),float(data['input_tp'])

def wav(name,signal):
    samples=np.rint(np.clip(signal,-1,1)*8388607).astype('<i4')
    packed=samples.view(np.uint8).reshape(-1,4)[:,:3].tobytes()
    with wave.open(str(OUT/(name+'.wav')),'wb') as out:
        out.setparams((2,3,SR,0,'NONE','not compressed'));out.writeframes(packed)

initial_i,_=measure(mix)
makeup=10**((-14-initial_i)/20)
ceiling=10**(-1.54/20)
for attempt in range(12):
    peak=np.max(np.abs(mix*makeup),axis=1)
    # Look ahead 4 ms and release over 40 ms. A shared envelope preserves stereo position.
    stride=48
    blocks=peak.reshape(-1,stride).max(axis=1)
    future=np.maximum.reduce([np.roll(blocks,-n) for n in range(5)])
    control=np.minimum(1,ceiling/np.maximum(future,1e-10))
    controls=np.tile(control,2)
    for j in range(1,len(controls)):
        controls[j]=min(controls[j],controls[j-1]+(1-controls[j-1])*.025)
    g=np.interp(np.arange(N),np.arange(0,N+stride,stride),np.r_[controls[len(control):],controls[len(control)]])*makeup
    mastered=mix*g[:,None]
    measured_i,measured_tp=measure(mastered)
    if abs(measured_i+14)<=.05 and abs(measured_tp+1.5)<=.06: break
    makeup*=10**((-14-measured_i)/20)
    ceiling*=10**((-1.51-measured_tp)/20)
for key,a in tracks.items(): wav(key,a*g[:,None])
wav('mix',mastered)
mono_i,mono_tp=measure(mastered.mean(axis=1,keepdims=True))
with (ROOT/'deliver/cues.csv').open('w',newline='',encoding='utf-8') as file:
    writer=csv.writer(file);writer.writerow(['time','frame','bar.beat','event','what'])
    for f,event,layer in sorted(cues):
        beat=1+(f%48)//12
        pos=f'{1+f//48}.{beat}'+(f'+{f%12}/12' if f%12 else '')
        writer.writerow([f'{f/30:.6f}',f,pos,event,layer])
stats=dict(rate=SR,samples=N,integrated_LUFS=measured_i,true_peak_dBTP=measured_tp,
           mono_LUFS=mono_i,mono_dBTP=mono_tp,stereo_correlation=float(np.corrcoef(mastered.T)[0,1]),
           data_dB_relative_to_main=20*float(np.log10(np.linalg.norm(tracks['data']*g[:,None])/np.linalg.norm((tracks['mechanics']+tracks['charger'])*g[:,None]))))
(ROOT/'board/audio.json').write_text(json.dumps(stats,indent=2))
print(json.dumps(stats,indent=2))
