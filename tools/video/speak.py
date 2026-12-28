"""Speaks texts.py with Kokoro, and writes when each sentence is spoken"""
import json,re,sys,os
from pathlib import Path
import numpy as np, soundfile as sf
from kokoro_onnx import Kokoro
from texts import *
BUILD=Path(__file__).resolve().parent/'build'; (BUILD/'wav').mkdir(parents=True,exist_ok=True)
MODEL=Path(os.environ.get('KOKORO_DIR',BUILD/'kokoro'))
k=Kokoro(str(MODEL/'kokoro-v1.0.onnx'),str(MODEL/'voices-v1.0.bin')); GAP=.28
def spoken(t): return t.replace('FNBL','Fumble').replace('PDF','P D F')
info={}
for kind,texts in (('t',TRAINING),('r',REEL)):
    for key,text in texts.items():
        parts=[p for p in re.split(r'(?<=[.!?:])\s+',text)]
        out=[];cues=[];t=0
        for i,p in enumerate(parts):
            a,r=k.create(spoken(p),voice='bf_lily',speed=1.0 if kind=='r' else .96,lang='en-gb')
            nz=np.where(np.abs(a)>.006)[0]; a=a[max(0,nz[0]-240):nz[-1]+1800]
            fade=np.linspace(1,0,600); a[-600:]*=fade
            cues.append((round(t,3),round(t+len(a)/r,3),p)); out+= [a,np.zeros(int(GAP*r))]; t+=len(a)/r+GAP
        a=np.concatenate(out[:-1]); sf.write(str(BUILD/f'wav/{kind}_{key}.wav'),a,r); info[f'{kind}_{key}']={'d':len(a)/r,'cues':cues}
json.dump(info,open(BUILD/'info.json','w'),indent=1)
for k_ in 'tr': print(k_,sum(v['d'] for n,v in info.items() if n[0]==k_))
