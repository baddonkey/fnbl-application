from rec import *
import rig
ui=Ui((1440,810),'names'); Llm.delay=.12
for n in ('To sort','Project Alpha','Photos'): shutil.rmtree(WORK/'Inbox'/n)
(WORK/'Inbox/untitled.pdf').unlink(); ui.backend.refresh(); ui.pause(300)
ui.table.setHint(0,''); r=Rec(ui,'reel'); row=ui.row
def all_rows():
    r.select([ui.table.filenameAt(0)]); r.click(ui.center(ui.cell_item(ui.table.rowCount()-1,0),.35),Qt.ShiftModifier,after=.02)
import os as _o
r.step('r_hook',card='hook'); r.step('r_meet',card='meet')
r.pos=(1040,300)
QTest.mouseClick(ui.view,Qt.LeftButton,Qt.NoModifier,QPoint(400,120)); QTest.mouseClick(ui.view,Qt.LeftButton,Qt.ShiftModifier,QPoint(400,int(ui.center(ui.cell_item(ui.table.rowCount()-1,0))[1]))); ui.pause(800)
r.step('r_names'); r.click(r.button('Suggest Selected'),after=0); r.work(); r.move((1060,470),.6)
r.finish(); r.audio=0
for n in DOCS: ui.table.set_name(row(n))
ui.backend.setMode('locations'); [ui.table.setHint(row('scan_0003.pdf'),'client Sample AG')]; ui.pause(300); r.pos=(1000,300)
r.audio=0; r.step('r_locs'); r.click(r.button('Suggest Selected'),after=0); r.work(); r.move((1060,470),.6)
r.finish(); r.audio=0
ui.backend.setMode('both'); ui.table.setHint(row('scan_0003.pdf'),'client Sample AG'); Llm.delay=0; ui.backend.suggest(list(range(ui.table.rowCount()))); ui.wait(); ui.pause(300)
r.step('r_both'); r.move((1000,300),.5)
r.step('r_safe'); r.move(r.button('Accept Selected')); r.cue(2,-.1); r.click(after=.1); r.cue(2,1.0); r.click(r.button('Undo Rename and Move'),after=.4)
r.finish(); r.audio=0; ui.pause(300); QTest.mouseClick(ui.view,Qt.LeftButton,Qt.NoModifier,QPoint(*map(round,r.gear()))); ui.pause(600); r.pos=(620,420)
r.step('r_set'); r.cue(1); r.click(ui.center(r.obj('commandBox'),.02),after=.4)
r.finish(); r.audio=0; r.click(r.button('OK')); assert bk.file_manager().on
r.step('r_menu',card='menu')
Llm.delay=.12; ui.open_files(DOCS); r.pos=(1040,300)
r.step('r_files'); r.cue(0,.3); ui.backend.suggest_all(); r.work(); r.move((1060,470),.6)
r.finish(); r.audio=0
r.step('r_local',card='local'); r.step('r_cta',card='cta'); r.save(); _o._exit(0)
