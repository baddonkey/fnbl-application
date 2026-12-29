"""Renders a recording with captions, voice and music: compose.py reel|training WIDTH HEIGHT OUTPUT [step ids or all, for still pictures]"""
import sys, json, math, os
from functools import lru_cache
import numpy as np, av, wave
from fractions import Fraction
from PIL import Image, ImageDraw, ImageFont, ImageFilter
from pathlib import Path
import music
kind,W,H,dest=sys.argv[1],int(sys.argv[2]),int(sys.argv[3]),sys.argv[4]
only=sys.argv[5:]    # step ids: write one picture per step instead of the video
FPS=30; SR=48000; REEL=kind=='reel'; TALL=H>W
HERE=Path(__file__).resolve().parent; BUILD=HERE/'build'
steps=json.load(open(BUILD/kind/'timeline.json')); SAY=json.load(open(BUILD/'info.json'))
LOGO=Image.open(HERE.parents[1]/'assets/Donkey with Futuristic File-Editing Monocle.png').convert('RGBA').crop((140,15,1191,1238))
@lru_cache(None)
def font(size,bold=True): return ImageFont.truetype('C:/Windows/Fonts/'+('seguisb.ttf' if bold else 'segoeui.ttf'),size)
@lru_cache(None)
def heavy(size): return ImageFont.truetype('C:/Windows/Fonts/segoeuib.ttf',size)
@lru_cache(None)
def logo(s): return LOGO.resize((round(s*LOGO.width/LOGO.height),s),Image.LANCZOS)
def ease(t): t=min(1,max(0,t)); return t*t*(3-2*t)
def out(t): t=min(1,max(0,t)); return 1-(1-t)**3
def make_bg(): return Image.new('RGB',(W,H),(11,13,18))
BG=make_bg()
V=(20,340,1040,1200) if TALL else (80,0,1760,990)
VX,VY,VW,VH=V
def shadowed():
    b=BG.copy(); s=Image.new('L',(W,H)); ImageDraw.Draw(s).rounded_rectangle((VX,VY+14,VX+VW,VY+VH+14),18,fill=170); s=s.filter(ImageFilter.GaussianBlur(24)); b.paste((3,6,14),(0,0),s); return b
BASE=shadowed()
MASK=Image.new('L',(VW*2,VH*2)); ImageDraw.Draw(MASK).rounded_rectangle((0,0,VW*2-1,VH*2-1),28,fill=255); MASK=MASK.resize((VW,VH),Image.LANCZOS)
@lru_cache(6)
def shot(name): return Image.open(BUILD/kind/name).convert('RGB')
def make_cursor():
    k=4; s=34; im=Image.new('RGBA',(s*k,s*k)); d=ImageDraw.Draw(im); p=[(2,2),(2,25),(7.6,20),(11.5,28.5),(15.8,26.6),(12,18.4),(19.5,18.2)]
    d.polygon([(x*k,y*k) for x,y in p],fill='white'); d.line([(x*k,y*k) for x,y in p+p[:2]],fill=(15,20,35,255),width=6,joint='curve'); return im.resize((s,s),Image.LANCZOS)
CUR=make_cursor()
def cam_of(step):
    """The whole window, always. Only the small blue square of the hint is shown larger."""
    if TALL: return (600,460,660) if step['id']=='r_set' else (1110,330,660)
    return (870,330,1000) if step['id'] in ('t_loc3','t_loc4') else (720,405,1440)
def text(im,xy,s,f,fill=(255,255,255),anchor='mm',alpha=1.0):
    if alpha<=0: return
    d=ImageDraw.Draw(im)
    if alpha>=1: d.text(xy,s,font=f,fill=fill,anchor=anchor); return
    b=d.textbbox(xy,s,font=f,anchor=anchor); b=(int(b[0])-2,int(b[1])-2,int(b[2])+3,int(b[3])+3); part=im.crop(b); q=part.copy(); ImageDraw.Draw(q).text((xy[0]-b[0],xy[1]-b[1]),s,font=f,fill=fill,anchor=anchor); im.paste(Image.blend(part,q,alpha),b[:2])
def wrap(s,f,width):
    lines=['']; 
    for w in s.split():
        t=(lines[-1]+' '+w).strip()
        if f.getlength(t)<=width: lines[-1]=t
        else: lines.append(w)
    if len(lines)==2 and ' ' in s:   # balance
        words=s.split(); best=min(range(1,len(words)),key=lambda i:max(f.getlength(' '.join(words[:i])),f.getlength(' '.join(words[i:])))); lines=[' '.join(words[:best]),' '.join(words[best:])]
    return lines
@lru_cache(None)
def pill_image(s,size,color,ink,tick):
    f=font(size); w=int(f.getlength(s)+size*1.6+(size*1.1 if tick else 0)); h=int(size*1.9); im=Image.new('RGBA',(w*2,h*2)); d=ImageDraw.Draw(im); d.rounded_rectangle((1,1,w*2-2,h*2-2),h*.55,fill=color)
    im=im.resize((w,h),Image.LANCZOS); d=ImageDraw.Draw(im); x=size*.8
    if tick: d.line([(x,h*.52),(x+size*.28,h*.68),(x+size*.75,h*.32)],fill=ink,width=max(3,size//8),joint='curve'); x+=size*1.1
    d.text((x,h/2),s,font=f,fill=ink,anchor='lm'); return im
def put(im,over,cx,cy,alpha=1.0,scale=1.0):
    if alpha<=0: return
    if scale!=1: over=over.resize((max(1,int(over.width*scale)),max(1,int(over.height*scale))),Image.BICUBIC)
    m=over.getchannel('A'); m=m if alpha>=1 else m.point(lambda v:int(v*alpha)); im.paste(over.convert('RGB'),(int(cx-over.width/2),int(cy-over.height/2)),m)
def pill(im,s,cx,cy,size,color=(38,110,220,255),ink=(255,255,255),alpha=1.0,scale=1.0,tick=False): put(im,pill_image(s,size,color,ink,tick),cx,cy,alpha,scale)
DARK=(38,46,66,255)

def window(step,frame,cam,t):
    name,cx,cy,click,_=frame; im=BASE.copy(); s=shot(name); k=s.width/1440
    x,y,w=cam; h=w*VH/VW; 
    if h>810: h=810; w=h*VW/VH
    x0=min(max(0,x-w/2),1440-w); y0=min(max(0,y-h/2),810-h); z=VW/w
    v=s.resize((VW,VH),Image.LANCZOS if w*k>VW*1.3 else Image.BICUBIC,box=(x0*k,y0*k,(x0+w)*k,(y0+h)*k))
    d=ImageDraw.Draw(v,'RGBA')
    for hx,hy,hw,hh,a,b in step['hl']:
        al=ease((t-a)/.35); 
        if al>0:
            for g in range(4,0,-1): d.rounded_rectangle(((hx-x0)*z-g*2,(hy-y0)*z-g*2,(hx+hw-x0)*z+g*2,(hy+hh-y0)*z+g*2),12,outline=(255,150,50,int(38*al)),width=3)
            d.rounded_rectangle(((hx-x0)*z,(hy-y0)*z,(hx+hw-x0)*z,(hy+hh-y0)*z),10,outline=(255,150,50,int(255*al)),width=4)
    px,py=(cx-x0)*z,(cy-y0)*z
    if click: q=click/12; rr=10+34*q; d.ellipse((px-rr,py-rr,px+rr,py+rr),outline=(255,190,80,int(255*(1-q))),width=5)
    v.paste(CUR,(int(px)-2,int(py)-2),CUR); im.paste(v,(VX,VY),MASK); return im
def caption(im,step,t):
    if step['id'] not in SAY: return
    for k,(a,b,s) in enumerate(SAY[step['id']]['cues']):
        if step['id']=='r_hook' and k==1: continue    # already the big text
        if a-.05<=t<b+.24:
            n=50 if TALL else 38
            while not TALL and font(n).getlength(s)>W-80: n-=1
            f=font(n); lines=wrap(s,f,960) if TALL else [s]
            for i,l in enumerate(lines): text(im,(W/2,(1835 if TALL else 1032)+(i-(len(lines)-1)/2)*66),l,f)
def messy(im,t):
    names=['scan_0001.pdf','document (3).pdf','letter_final_v2.docx','IMG_2041.jpg','untitled.pdf','scan_0002.pdf','New file (7).pdf','final_FINAL.docx','scan_0003.pdf']
    spots=[(.2,.16),(.74,.13),(.38,.31),(.79,.36),(.17,.47),(.55,.62),(.83,.63),(.24,.76),(.62,.85)]
    if TALL: spots=[(.3,.12),(.68,.18),(.34,.26),(.72,.33),(.28,.40),(.68,.62),(.3,.70),(.7,.77),(.36,.85)]
    for i,(n,(x,y)) in enumerate(zip(names,spots)):
        a=out((t-.12*i)/.35); dx=math.sin(t*.9+i*1.7)*10; dy=math.cos(t*.8+i)*9
        pill(im,n,x*W+dx,y*H+dy+40*(1-a),40 if not TALL else 38,DARK,(214,222,238),a)
BLUE=(144,202,249)
@lru_cache(None)
def backdrop():
    im=Image.open(BUILD/'reel'/next(s for s in json.load(open(BUILD/'reel/timeline.json')) if s['id']=='r_both')['frames'][-1][0]).convert('RGB'); w,h=im.size
    if TALL: cw=h*W/H; im=im.crop((int(w*.62-cw/2),0,int(w*.62+cw/2),h))
    im=im.resize((int(W*1.12),int(H*1.12)),Image.LANCZOS).filter(ImageFilter.GaussianBlur(3 if not TALL else 4)); a=np.asarray(im).astype(float)
    g=a.mean(2,keepdims=True); a=(g*.45+a*.55)*np.array([.24,.25,.30])
    y,x=np.mgrid[-1:1:a.shape[0]*1j,-1:1:a.shape[1]*1j]; a*=(.45+.55*np.clip(np.sqrt((x/.9)**2+(y/1.1)**2),0,1))[...,None]; a=a*.9+np.array([11,13,18])*.6
    return Image.fromarray(np.clip(a,0,255).astype('uint8'))
def dim(im,t):
    b=backdrop(); z=1.06; w,h=W*z,H*z; w=min(w,b.width); h=min(h,b.height); x,y=(b.width-w)/2,(b.height-h)/2
    im.paste(b.resize((W,H),Image.BILINEAR,box=(x,y,x+w,y+h))); ImageDraw.Draw(im).rectangle((0,1740 if TALL else 990,W,H),fill=(11,13,18))
def poster(im,t,sub,url=None,small=(),pop=True):
    """The logo over a dimmed picture of the window, like the DonkeyLens video"""
    dim(im,t)
    q=out(t/.5) if pop else 1; f=lambda n,b=True: font(n,b)
    L=dict(logo=(700,520),name=(1000,190),sub=(1150,68),url=(1255,54),small=(1385,33,50)) if TALL else dict(logo=(470,275),name=(595,138),sub=(708,50),url=(786,42),small=(862,27,38))
    put(im,logo(L['logo'][0]),W/2,L['logo'][1],q); text(im,(W/2,L['name'][0]),'FNBL',heavy(L['name'][1]),alpha=ease((t-.2)/.35) if pop else 1)
    text(im,(W/2,L['sub'][0]),sub[0],f(L['sub'][1]),BLUE,alpha=ease((t-sub[1])/.4))
    if url is not None: text(im,(W/2,L['url'][0]),'github.com/baddonkey/fnbl-application',f(L['url'][1]),alpha=ease((t-url)/.4))
    for i,(l,at) in enumerate(small): text(im,(W/2,L['small'][0]+i*L['small'][2]),l,f(L['small'][1],False),(205,210,220),alpha=ease((t-at)/.4))
def menu(im,step,t):
    """A drawing of a file manager, not a picture of a certain one"""
    a,b,_=SAY[step['id']]['cues'][0 if REEL else 1]; chosen=a+(b-a)*.25; opened=a+(b-a)*.7; names=['IMG_2041.jpg','document (3).pdf','letter_final_v2.docx','scan_0001.pdf','scan_0002.pdf','scan_0003.pdf']
    x,y,w,n,h=(60,420,960,40,150) if TALL else (400,110,1120,34,122); d=ImageDraw.Draw(im); d.rounded_rectangle((x,y,x+w,y+h*6+90),24,fill=(24,28,38),outline=(70,82,110),width=2); d.text((x+w/2,y+46),'Your file manager',font=font(n),fill=(170,196,240),anchor='mm')
    for i,s in enumerate(names):
        top=y+80+i*h; on=t>chosen+i*.09
        if on: d.rounded_rectangle((x+14,top+4,x+w-14,top+h-4),10,fill=(0,96,176))
        d.rounded_rectangle((x+44,top+h/2-26,x+82,top+h/2+26),5,fill=(214,222,238)); d.text((x+112,top+h/2),s,font=font(n,False),fill='white',anchor='lm')
    q=ease((t-opened)/.25)
    if q>0:
        p=im.copy(); d=ImageDraw.Draw(p); mx,my,mw,mh=(290,770,750,96) if TALL else (800,400,680,80); d.rounded_rectangle((mx,my,mx+mw,my+mh*4+24),16,fill=(48,54,70),outline=(110,124,156),width=2)
        for i,s in enumerate(('Open','Copy','Delete','FNBL: File Needs a Better Name')):
            top=my+12+i*mh
            if i==3 and t>opened+.6: d.rounded_rectangle((mx+10,top,mx+mw-10,top+mh),10,fill=(38,110,220))
            d.text((mx+36,top+mh/2),s,font=font(n,i==3),fill='white',anchor='lm')
        im.paste(Image.blend(im,p,q))
def card(step,t,d):
    im=BG.copy(); c=step['card']; dim(im,t); plain=im.copy() if c=='hook' else None; S=W/1920 if not TALL else 1; mid=W/2; f=lambda s,b=True: font(int(s),b)
    if c=='title':
        poster(im,t,('Files Need Better Locations',1.6),small=(('Getting started',2.4),('All files, people and companies in this video are invented. The suggestions are examples.',3))); caption(im,step,t)
    elif c=='outro':
        poster(im,t,('Windows  ·  macOS  ·  Linux',.4),.8,(('Early alpha: keep a backup, and try it with copies first',1.5),('User manual: Help menu  ·  Free and open source, MIT licence',5.6)),pop=False); caption(im,step,t)
    elif c=='hook':
        messy(im,t); a=out((t-SAY['r_hook']['cues'][1][0])/.3)
        if a>0:
            im=Image.blend(im,plain,.85*a); text(im,(mid,H/2),'Good luck finding it.',f(112 if not TALL else 92),alpha=a)
    elif c=='menu':
        menu(im,step,t)
        if not REEL: caption(im,step,t)
    elif c=='meet':
        poster(im,t,('Files Need Better Locations',1.3))
    elif c=='local':
        for i,l in enumerate(['The AI runs on your side.'] if not TALL else ['The AI runs','on your side.']): text(im,(mid,(150 if not TALL else 330)+i*120),l,f(88 if not TALL else 104),alpha=ease(t/.35))
        a=out((t-.3)/.5); d2=ImageDraw.Draw(im,'RGBA'); box=(260,290,1660,850) if not TALL else (70,620,1010,1560)
        d2.rounded_rectangle(box,40,fill=(255,255,255,int(16*a)),outline=(120,160,235,int(230*a)),width=4); text(im,(mid,box[1]+58),'Your computer or network',f(42),(170,196,240),alpha=a)
        pts=[(520,590),(960,590),(1400,590)] if not TALL else [(540,850),(540,1130),(540,1410)]
        for i in (0,1):
            b=ease((t-.9-.3*i)/.3); (x1,y1),(x2,y2)=pts[i],pts[i+1]
            if b>0:
                for q in range(7):
                    u=((q/7+t*.35)%1); x=x1+(x2-x1)*(.0+u); y=y1+(y2-y1)*u; r=7; ImageDraw.Draw(im,'RGBA').ellipse((x-r,y-r,x+r,y+r),fill=(255,176,90,int(220*b)))
        for i,s in enumerate(('Your documents','FNBL','Ollama')): pill(im,s,*pts[i],46,(38,110,220,255) if i==1 else (50,62,92,255),alpha=out((t-.5-.25*i)/.3),scale=.85+.15*out((t-.5-.25*i)/.3))
    elif c=='cta':
        poster(im,t,('Windows  ·  macOS  ·  Linux',.6),1.5,(('Free and open source, MIT licence',1.7),('Early alpha: keep a backup. Demo with invented files, sped up.',2.2)))
    return im
def reel_over(im):
    if TALL: put(im,logo(250),W/2-130,185); text(im,(W/2+10,195),'FNBL',heavy(110),anchor='lm')

# lengths
TAIL=.45 if REEL else .5
for s in steps:
    s['say']=SAY[s['id']]['d'] if s['id'] in SAY else 0
    if s['card']: s['len']=int((s['say']+TAIL+(2.0 if s['card'] in('outro','cta') else .25))*FPS)
    else: s['len']=max(sum(f[4] for f in s['frames']),int((s['say']+TAIL)*FPS))
ch=None
for s in steps: ch=s['chapter'] or ch; s['chapter_now']=ch
t0=0
for s in steps: s['at']=t0; t0+=s['len']
TOTAL=t0
def frames(step):
    for f in step['frames']:
        for _ in range(f[4]): yield f
def render(step,i,frame,cam,prev_chapter):
    t=i/FPS; d=step['len']/FPS
    bar=lambda im: ImageDraw.Draw(im).rectangle((0,H-6,int(W*(step['at']+i)/TOTAL),H),fill=(64,132,240))
    if step['card']:
        im=card(step,t,d)
        if REEL: caption(im,step,t)
        bar(im); return im
    im=window(step,frame,cam,t)
    if REEL: reel_over(im)
    caption(im,step,t)
    bar(im)
    return im
def cams():
    pass
def wav(id):
    w=wave.open(str(BUILD/f'wav/{id}.wav')); x=np.frombuffer(w.readframes(w.getnframes()),'<i2').astype(float)/32768; n=len(x); X=np.fft.rfft(x); y=np.fft.irfft(np.concatenate([X,np.zeros(n//2*2+1)]),n*2)*2 if n%2==0 else np.fft.irfft(np.concatenate([np.fft.rfft(x[:-1]),np.zeros(n-1)]),(n-1)*2)*2
    return y
def sound():
    n=int(TOTAL/FPS*SR)+1; voice=np.zeros(n)
    for s in steps:
        if s['say']: x=wav(s['id']); i=int((s['at']/FPS+(.12 if REEL else .05))*SR); voice[i:i+len(x)]+=x[:n-i]
    act=np.abs(voice)>.02; rms=np.sqrt((voice[act]**2).mean()); voice*=10**(-17/20)/rms; voice=np.tanh(voice*.95)/1.0; voice=np.clip(voice,-.93,.93)
    env=np.convolve(act.astype(float)[::480],np.ones(40)/40,'same'); env=np.interp(np.arange(n),np.arange(len(env))*480,np.minimum(1,env*3))
    m=np.zeros((2,n))
    if REEL: x=music.make(n/SR); m[:,:x.shape[1]]=x*.30
    else:
        a=steps[0]['len']/FPS+5; x=music.make(a,False); m[:,:x.shape[1]]+=x*.22; b=steps[-1]['len']/FPS+1; x=music.make(b,False); i=n-x.shape[1]; x[:,:SR]*=np.linspace(0,1,SR); m[:,i:]+=x*.22
    y=m*(1-.62*env)+voice; return np.clip(y,-.97,.97).astype('float32')
def srt():
    st=lambda t:f'{int(t//3600):02}:{int(t//60)%60:02}:{int(t)%60:02},{int(t*1000)%1000:03}'
    out=[];k=0
    for s in steps:
        for a,b,x in SAY.get(s['id'],{'cues':[]})['cues']: k+=1; o=s['at']/FPS+(.12 if REEL else .05); out.append(f'{k}\n{st(o+a)} --> {st(o+b)}\n{x}\n')
    open(dest.replace('.mp4','.srt'),'w',encoding='utf-8').write('\n'.join(out))
print(kind,W,H,TOTAL/FPS,'s',flush=True)
if only:
    prev=None
    for s in steps:
        if 'all' in only or s['id'] in only:
            i=int(s['len']*float(os.environ.get('AT','.8'))); fl=list(frames(s)); fr=fl[min(i,len(fl)-1)] if fl else None
            render(s,i,fr,cam_of(s) if fl else None,s['chapter_now']).save(f"{dest}_{s['id']}.png")
    sys.exit()
con=av.open(dest,'w',options={'movflags':'+faststart'}); vs=con.add_stream('libx264',rate=FPS); vs.width,vs.height,vs.pix_fmt=W,H,'yuv420p'; vs.options={'crf':'19','preset':'medium','tune':'animation'}; vs.time_base=Fraction(1,FPS)
vs.codec_context.color_range=1; vs.codec_context.colorspace=1; vs.codec_context.color_primaries=1; vs.codec_context.color_trc=1
aus=con.add_stream('aac',rate=SR,layout='stereo'); aus.bit_rate=192000
snd=sound(); ap=0; pts=0; cam=None; last=None; prev=None; pch=None; lastkey=None
for s in steps:
    fl=list(frames(s)); goal=cam_of(s) if fl else None; start=cam or goal
    if REEL: start=goal
    before=last; fade=8 if (REEL or s['card'] or (prev and prev['card']) or s['chapter_now']!=pch) else 0
    for i in range(s['len']):
        fr=None
        if fl:
            fr=fl[min(i,len(fl)-1)]; e=ease(i/FPS/.9); cam=tuple(p+(q-p)*e for p,q in zip(start,goal))
            if REEL: cam=goal
        im=render(s,i,fr,cam,pch); last=im
        if before is not None and i<fade: im=Image.blend(before,im,ease((i+1)/(fade+1)))
        vf=av.VideoFrame.from_ndarray(np.asarray(im),format='rgb24').reformat(format='yuv420p',dst_colorspace='ITU709'); vf.pts=pts; vf.time_base=Fraction(1,FPS); pts+=1
        for p in vs.encode(vf): con.mux(p)
        while ap+1024<=snd.shape[1] and ap/SR<=pts/FPS:
            a=av.AudioFrame.from_ndarray(np.ascontiguousarray(snd[:,ap:ap+1024]),format='fltp',layout='stereo'); a.sample_rate=SR; a.pts=ap; a.time_base=Fraction(1,SR); ap+=1024
            for p in aus.encode(a): con.mux(p)
    if fl: cam=goal
    else: cam=None
    prev=s; pch=s['chapter_now']; print(s['id'],pts,flush=True)
for st_ in (vs,aus):
    for p in st_.encode(None): con.mux(p)
con.close(); print('done',os.path.getsize(dest)/1e6,'MB')
