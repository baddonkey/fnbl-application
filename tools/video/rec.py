"""Records the window frame by frame: pictures, cursor, camera and highlights go into a timeline."""
from rig import *
import hashlib, math
FPS=30; SAY=json.load(open(BUILD/'info.json'))
class Rec:
    def __init__(self, ui, out):
        self.ui=ui; self.out=BUILD/out; shutil.rmtree(self.out,ignore_errors=True); self.out.mkdir()
        self.steps=[]; self.seen={}; self.pos=(760,560); self.last=None; self.click_left=0
    def step(self, id, cam=None, hl=None, chapter=None, card=None):
        """cam: (x, y, width) of the visible part in window coordinates, None for all of it"""
        self.finish(); self.cur=dict(id=id,cam=cam,hl=[],chapter=chapter,card=card,frames=[]); self.steps.append(self.cur); self.audio=SAY[id]['d'] if id in SAY else 0
        if card is None: self.snap()
        return self
    def finish(self):
        if self.steps and self.steps[-1]['card'] is None:
            need=int((self.audio+.45)*FPS)-self.n(); self.hold(max(need,6)/FPS)
    def n(self): return sum(f[4] for f in self.steps[-1]['frames'])
    def snap(self, count=1, click=0):
        im=self.ui.grab(); key=hashlib.md5(im.constBits()).hexdigest()
        if key not in self.seen:
            name=f'{len(self.seen):05}.jpg'; im.save(str(self.out/name),'JPG',97); self.seen[key]=name
        self.last=self.seen[key]; self.cur['frames'].append([self.last,round(self.pos[0],1),round(self.pos[1],1),click,count])
    def hold(self, s):
        n=int(s*FPS)
        if n>0: self.snap(n)
    def at(self, fraction):
        """Wait until this part of the narration was spoken."""
        n=int(self.audio*fraction*FPS)-self.n()
        if n>0: self.snap(n)
    def cue(self, i, plus=0):
        n=int((SAY[self.cur['id']]['cues'][i][0]+plus)*FPS)-self.n()
        if n>0: self.snap(n)
    def run(self, s):
        for _ in range(int(s*FPS)): self.ui.pause(33); self.snap()
    def move(self, target, s=None):
        x0,y0=self.pos; x,y=target if isinstance(target,tuple) else self.ui.center(target)
        s=s or min(.9,.35+math.hypot(x-x0,y-y0)/1500); n=max(2,int(s*FPS))
        for i in range(1,n+1):
            t=i/n; e=t*t*(3-2*t); self.pos=(x0+(x-x0)*e,y0+(y-y0)*e)
            QTest.mouseMove(self.ui.view,QPoint(round(self.pos[0]),round(self.pos[1]))); self.ui.pause(12); self.snap()
    def click(self, target=None, mod=Qt.NoModifier, real=True, after=.25):
        if target is not None: self.move(target)
        for i in range(1,5): self.snap(1,i)
        if real: QTest.mouseClick(self.ui.view,Qt.LeftButton,mod,QPoint(round(self.pos[0]),round(self.pos[1])))
        for i in range(5,13): self.ui.pause(33); self.snap(1,i)
        self.run(after)
    def type(self, text):
        for c in text: QTest.keyClick(self.ui.view,c); self.ui.pause(15); self.snap(2)
    def key(self, key, mod=Qt.NoModifier): QTest.keyClick(self.ui.view,key,mod); self.ui.pause(20); self.snap(2)
    def work(self):
        """Until the worker is done"""
        while self.ui.backend.running: self.run(.034)
        self.run(.3)
    def highlight(self, x, y, w, h, start=0, end=None):
        self.cur['hl'].append([x,y,w,h,start,end])
    def save(self):
        self.finish(); json.dump(self.steps,open(self.out/'timeline.json','w')); print(self.out.name,len(self.seen),'pictures',sum(f[4] for s in self.steps for f in s['frames'])/FPS,'s',flush=True)
    # places
    def button(self, text): return next(i for i in self.ui.items() if i.isVisible() and i.property('text')==text and 'Button' in i.metaObject().className())
    def obj(self, name): return next(i for i in self.ui.items() if i.objectName()==name and i.isVisible())
    def gear(self): h=self.obj('helpButton'); x,y=self.ui.center(h,0,.5); return (x-22,y)
    def select(self, names):
        for i,n in enumerate(names): self.click((self.ui.center(self.ui.cell_item(self.ui.row(n),0),.35)), Qt.ControlModifier if i else Qt.NoModifier, after=.02)
