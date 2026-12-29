from rec import *
Llm.delay=.75
ui=Ui((1440,810),'locations',targets=False)
shutil.rmtree(WORK/'Inbox/To sort'); shutil.rmtree(WORK/'Inbox/Project Alpha'); (WORK/'Inbox/untitled.pdf').unlink()
(WORK/'Documents').mkdir(); ui.backend.open_folder(WORK/'Documents'); ui.pause(400)
r=Rec(ui,'training'); row=lambda n:ui.row(n)
def expect(start):
    """A click may miss when the computer is busy. Better no video than a wrong one."""
    ui.wait(); print(ui.backend.message,flush=True)
    if not ui.backend.message.startswith(start): print('Expected:',start,'- record again',flush=True); os._exit(1)
r.step('t_intro',card='title')
r.step('t_ready1',chapter=1); r.at(.72); r.click(r.gear())
r.step('t_ready2',cam=(720,250,900)); ui.pause(200); r.at(.05); r.move((640,205)); r.at(.28); r.move((640,262))
r.step('t_ready3'); r.click(r.button('Cancel')); r.click(r.button('Open Folder'),real=False); r.at(.42); ui.backend.open_folder(WORK/'Inbox'); ui.pause(300); r.run(.3)
r.step('t_win1',chapter=2); r.highlight(6,40,276,220,.3); r.move((150,130))
r.step('t_win2'); r.highlight(292,42,1140,700,.3); r.cue(0,2.0); r.move(ui.cell_item(row('scan_0001.pdf'),2)); r.move(ui.cell_item(row('scan_0001.pdf'),3)); r.move(ui.center(ui.cell_item(row('scan_0001.pdf'),4)),.6)
b1,b2=r.obj('namesButton'),r.obj('bothButton'); x0=ui.center(b1,0,0)[0]; x1=ui.center(b2,1,0)[0]
r.step('t_win3',cam=(450,253,900)); r.highlight(x0-4,1,x1-x0+8,31,.3); r.at(.5); r.move(b1); r.at(.66); r.move(r.obj('locationsButton')); r.at(.8); r.move(b2)
r.step('t_name1',chapter=3); r.cue(1); r.click(r.obj('namesButton')); r.at(.66); r.click(ui.in_cell(row('scan_0001.pdf'),4,text='Suggest'),after=0)
r.step('t_name2',cam=(990,300,900)); r.work()
f=lambda: ui.in_cell(row('scan_0001.pdf'),3,'nameField')
r.step('t_name3',cam=(990,300,900)); r.click(ui.center(f(),.93)); r.key(Qt.Key_End)
for _ in range(4): r.key(Qt.Key_Left)
r.type('_paid'); r.cue(1,1.0); r.click(ui.in_cell(row('scan_0001.pdf'),4,text='Rename'),after=.5)
rest=[n for n in DOCS if n!='scan_0001.pdf']
r.step('t_name4'); r.select(rest); r.cue(1); r.click(r.button('Suggest Selected'),after=0); r.work()
r.step('t_name5'); r.move((1000,400)); r.at(.3); r.click(r.button('Rename Selected'),after=.5); r.move((760,640))
r.step('t_target1',chapter=4); r.cue(2); r.click(r.obj('locationsButton')); r.click(r.button('Targets (0)'))
r.step('t_target2'); r.click(r.button('Add Target ...'),real=False); r.at(.3)
ui.targets.add(QUrl.fromLocalFile(str(WORK/'Office'))); r.run(.5); r.work(); r.at(.72); ui.targets.add(QUrl.fromLocalFile(str(WORK/'Home'))); r.run(.4); r.work()
fields=[i for i in ui.items() if i.isVisible() and i.property('placeholderText') and 'What belongs' in i.property('placeholderText')]
fields.sort(key=lambda i:ui.center(i)[1])
r.step('t_target3',cam=(690,330,900)); r.click(fields[0]); r.type('clients, projects and staff'); r.click(fields[1]); r.type('taxes, insurance, health'); r.key(Qt.Key_Tab)
r.step('t_target4',cam=(690,330,900)); r.move(r.obj('levelsBox'))
new=lambda k: next(ui.table.filenameAt(i) for i in range(ui.table.rowCount()) if ui.table.filenameAt(i).startswith(DOCS[k][2][:-4]))
r.step('t_loc1',chapter=5); r.click(r.button('Close')); names=[ui.table.filenameAt(i) for i in range(ui.table.rowCount()) if ui.table.filenameAt(i)!='Photos']; r.select([names[0]])
QTest.mouseClick; r.click(ui.center(ui.cell_item(row(names[-1]),0),.35),Qt.ShiftModifier); r.click(r.button('Suggest Selected'),after=0); r.work()
r.step('t_loc2',cam=(990,300,900)); r.move((900,120+60)); r.move((900,440),1.6)
n3=new('scan_0003.pdf')
r.step('t_loc3',cam=(870,330,1000)); r.move(ui.center(ui.cell_item(row(n3),3),.3)); r.cue(1); r.click(ui.in_cell(row(n3),2,'hintField')); r.type('client Sample AG'); r.cue(2,.5); r.key(Qt.Key_Return); r.work()
up=row(n3)-1
r.step('t_loc4',cam=(870,330,1000)); r.cue(1); h=ui.in_cell(row(n3),2,'fillHandle'); r.move(h); x,y=r.pos; QTest.mousePress(ui.view,Qt.LeftButton,Qt.NoModifier,QPoint(int(x),int(y))); y2=ui.center(ui.cell_item(up,2))[1]
r.move((x,y2),1.0); r.hold(.5); QTest.mouseRelease(ui.view,Qt.LeftButton,Qt.NoModifier,QPoint(int(x),int(y2))); ui.pause(60); r.snap()
r.step('t_loc5',cam=(990,300,900)); r.at(.25); c=ui.cell_item(row(n3),4); cx,cy=ui.center(c,1,.5); r.move((cx-24,cy)); ui.pause(200); r.snap(); r.highlight(cx-42,cy-20,36,40,3.2)
r.step('t_loc6'); r.click(r.button('Move Selected'),after=.6); r.move((700,560)); expect('6 moved')
r.step('t_loc7'); r.cue(1); r.click(r.button('Undo Move'),after=.6); r.cue(2)
r.click(r.button('Undo Rename'),after=.4); r.click(r.button('Undo Rename'),after=.4); print(ui.backend.message,[ui.table.filenameAt(i) for i in range(ui.table.rowCount())],flush=True)
r.step('t_filter1',chapter=6,cam=(740,253,900)); r.click(r.obj('filterField')); r.type('scan'); 
r.step('t_filter2',cam=(740,253,900)); r.click(r.obj('clearFilter')); r.click(r.obj('typeButton')); r.at(.3)
box=lambda t:next(i for i in ui.items() if i.objectName()=='typeBox' and i.isVisible() and i.property('text').startswith(t))
r.click(ui.center(box('PDF'),.25)); r.at(.75); r.click(r.obj('allTypes'))
r.step('t_menu1'); x,y=ui.center(ui.cell_item(row('scan_0002.pdf'),0),.35); r.move((x,y))
for i in range(1,5): r.snap(1,i)
QTest.mouseClick(ui.view,Qt.RightButton,Qt.NoModifier,QPoint(int(x),int(y)))
for i in range(5,13): ui.pause(33); r.snap(1,i)
item=lambda t:next(i for i in ui.items() if i.objectName()==t and i.isVisible())
r.move(item('openLocationItem')); r.at(.42); r.move(item('deleteItem')); r.hold(.8); r.finish(); r.audio=0
QTest.keyClick(ui.view,Qt.Key_Escape); ui.pause(200)
r.step('t_menu2'); r.at(.45); r.click(r.obj('refreshButton'))
r.step('t_both1',chapter=7); r.at(.6); r.click(r.obj('bothButton')); 
r.step('t_both2'); ui.pause(400); r.select(['document (3).pdf']); r.click(ui.center(ui.cell_item(row('scan_0003.pdf'),0),.35),Qt.ShiftModifier); ui.table.setHint(row('scan_0003.pdf'),'client Sample AG'); Llm.delay=.3
r.click(r.button('Suggest Selected'),after=0); r.work()
r.step('t_both3'); r.move((900,300),1); r.at(.35); r.click(r.button('Accept Selected'),after=.6); expect('6 accepted')
r.step('t_set1',chapter=8); r.cue(1); r.click(r.gear()); tabs=r.obj('settingsTabs'); r.click(ui.center(tabs,.5)); r.move(r.button('Add Copy'))
r.step('t_set2',cam=(720,400,1000)); r.click(ui.center(r.obj('settingsTabs'),.17)); r.move(r.obj('blacklistField'))
r.step('t_set3'); r.at(.3); r.move(ui.center(r.obj('commandBox'),.02)); r.cue(1); r.click(); r.at(.8); r.click(r.button('OK')); assert bk.file_manager().on
r.step('t_set4',card='menu'); make_files(WORK/'Inbox')
ui.open_files(DOCS); ui.backend.suggest_all(); Llm.delay=.5
r.pos=(1040,560); r.step('t_set5'); r.work(); r.cue(1); r.move(r.button('Rename Selected'))
r.step('t_outro',card='outro'); r.save(); os._exit(0)
