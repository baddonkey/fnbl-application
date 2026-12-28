"""Size, length and loudness of a video, and 16 of its pictures on one sheet"""
import av,sys,numpy as np
from PIL import Image
f=sys.argv[1]; c=av.open(f); v=c.streams.video[0]; a=c.streams.audio[0]
x=np.concatenate([fr.to_ndarray().mean(0) for fr in c.decode(a)]); r=a.rate; s=x[:len(x)//r*r].reshape(-1,r); rms=np.sqrt((s**2).mean(1))
print(f,v.width,v.height,v.codec_context.name,float(v.average_rate),'video',float(v.duration*v.time_base),'audio',len(x)/r,'peak',abs(x).max().round(3),'rms med',np.median(rms).round(3),'silent s',int((rms<.002).sum()),'clipped',int((abs(x)>=.999).sum()))
D=float(v.duration*v.time_base); n=16; w,h=(480,270) if v.width>v.height else (240,427); cols=4 if w==480 else 8
im=Image.new('RGB',(w*cols,h*(n//cols)))
for i in range(n):
    t=D*(i+.45)/n; c.seek(int(t*1e6))
    for fr in c.decode(video=0):
        if fr.time>=t: break
    im.paste(fr.to_image().resize((w,h)),(i%cols*w,i//cols*h))
im.save(f[:-4]+'-check.png')
