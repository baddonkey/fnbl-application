from rig import *
import sys
which=sys.argv[1]; OUT=BUILD/'screenshots'; OUT.mkdir(exist_ok=True)
def save(n): ui.pause(250); ui.grab().save(str(OUT/n)); print(n,flush=True)
def select(*names):
    sel=ui.tv.property("selectionModel")
    for i,n in enumerate(names):
        x,y=ui.center(ui.cell_item(ui.row(n),0))
        QTest.mouseClick(ui.view,Qt.LeftButton,Qt.ControlModifier if i else Qt.NoModifier,QPoint(int(x),int(y))); ui.pause(60)
    ui.view.contentItem(); QTest.mouseMove(ui.view,QPoint(700,int(ui.view.height()-8))); ui.pause(700)
def suggest(*names): ui.backend.suggest([ui.row(n) for n in names]); ui.wait()
DOCS.pop('scan_0003.pdf'); FILES=list(DOCS); ALL=["Project Alpha",*FILES]
if which=='hero':
    ui=Ui((1632,696)); ui.table.setHint(ui.row('scan_0002.pdf'),'client Sample AG'); suggest(*ALL); select('scan_0001.pdf'); save('hero-shot.png')
    ui.backend.setMode('names'); ui.table.setHint(ui.row('scan_0001.pdf'),'use the invoice number'); suggest(*FILES); save('names.png')
    for n in ('Photos','To sort'): shutil.rmtree(WORK/'Inbox'/n)
    (WORK/'Inbox/untitled.pdf').unlink(); ui.backend.refresh(); ui.backend.setMode('both'); ui.pause(300)
    ui.table.setHint(ui.row('scan_0002.pdf'),'client Sample AG'); suggest(*ALL); select('scan_0001.pdf'); save('both.png')
else:
    ui=Ui((1300,600)); m='manual-'
    ui.table.setHint(ui.row('scan_0002.pdf'),'client Sample AG'); suggest(*ALL); select('scan_0001.pdf'); save(m+'locations.png')
    # numbers
    im=ui.grab(); k=im.width()/ui.view.width()
    b=lambda t:ui.text(t,'Button'); H=ui.find('tableView'); top=ui.center(H,0,0)
    w=[H.property('filenameWidth'),80,H.property('textWidth')*.24,H.property('textWidth')*.48,270]; xs=[top[0]+sum(w[:i]) for i in range(5)]
    hy=top[1]-19; low=33
    def under(it): return ui.center(it)[0],low
    marks=[under(b('Open Folder')),under(ui.find('locationsButton')),under(next(i for i in ui.items() if i.objectName()=='activeTemplate' and i.isVisible())),under(b('Targets (2)')),
      under(b('Suggest Selected')),under(b('Undo Move')),(ui.center(ui.find('helpButton'))[0]-28,low),(200,88),(xs[0]+w[0]-16,hy),(xs[2]+w[2]-16,hy),(xs[3]+w[3]*.75,hy),(xs[4]+w[4]*.72,hy),(420,588)]
    x5=(ui.center(b('Suggest Selected'))[0]+ui.center(b('Move Selected'))[0])/2; marks[4]=(x5,low)
    p=QPainter(im); p.setRenderHint(QPainter.RenderHint.Antialiasing); f=QFont('Segoe UI'); f.setPixelSize(17); f.setBold(True); p.setFont(f)
    from PySide6.QtCore import QRectF
    for i,(x,y) in enumerate(marks,1):
        r=QRectF(x*k-13,y*k-13,26,26); p.setBrush(QColor('#e65100')); p.setPen(QColor('white')); p.drawEllipse(r); p.drawText(r,Qt.AlignCenter,str(i))
    p.end(); im.save(str(OUT/(m+'overview.png')))
    # hint drag
    ui.tv.property("selectionModel"); h=ui.in_cell(ui.row('scan_0002.pdf'),2,'fillHandle'); x,y=ui.center(h)
    QMetaObject=None
    x2,y2=ui.center(ui.cell_item(ui.row('IMG_2041.jpg'),2))
    QTest.mousePress(ui.view,Qt.LeftButton,Qt.NoModifier,QPoint(int(x),int(y)))
    for i in range(1,11): QTest.mouseMove(ui.view,QPoint(int(x),int(y+(y2-y)*i/10))); ui.pause(20)
    save(m+'hint-drag.png')
    QTest.mouseMove(ui.view,QPoint(int(x),int(y))); QTest.mouseRelease(ui.view,Qt.LeftButton,Qt.NoModifier,QPoint(int(x),int(y)))
    # progress
    Llm.delay=.6; ui.backend.suggest([ui.row(n) for n in FILES]); ui.pause(2000); ui.grab().save(str(OUT/(m+'progress.png'))); ui.wait(); Llm.delay=0
    # names and open names
    ui.backend.setMode('names'); ui.table.setHint(ui.row('scan_0001.pdf'),'invoice number'); suggest(*FILES,'untitled.pdf'); save(m+'names.png')
    ui.backend.setMode('locations'); ui.table.set_name(ui.row('untitled.pdf')); save(m+'open-names.png')
    # results
    for n in FILES: ui.table.set_name(ui.row(n))
    t=ui.table; t.set_suggestion(t.row_of(WORK/'Inbox/document (3).pdf'),None,'No suggestion','The file is empty or damaged',failed=True)
    t.set_suggestion(ui.row('IMG_2041.jpg'),None,'No suitable folder','The photo shows a landscape, no folder fits.')
    t.set_suggestion(ui.row('letter_final_v2.docx'),None,'Office/Staff/Applications','Already in the right place. Application letter.')
    save(m+'results.png')
    # filter by type
    suggest(*FILES); x,y=ui.center(ui.find('typeButton')); QTest.mouseClick(ui.view,Qt.LeftButton,Qt.NoModifier,QPoint(int(x),int(y))); ui.pause(200)
    t.toggleType('PDF'); ui.pause(200); QTest.mouseMove(ui.view,QPoint(700,592)); ui.pause(400); save(m+'filter.png'); QTest.keyClick(ui.view,Qt.Key_Escape); t.showAllTypes(); ui.pause(200)
    # menu of a row
    select('scan_0001.pdf','scan_0002.pdf'); x,y=ui.center(ui.cell_item(ui.row('scan_0001.pdf'),0),.6); QTest.mouseClick(ui.view,Qt.RightButton,Qt.NoModifier,QPoint(int(x),int(y))); ui.pause(300)
    i=next(i for i in ui.items() if i.objectName()=='openLocationItem' and i.isVisible()); x,y=ui.center(i); QTest.mouseMove(ui.view,QPoint(int(x),int(y))); save(m+'context-menu.png'); QTest.keyClick(ui.view,Qt.Key_Escape); ui.pause(300)
    # dialogs
    x,y=ui.center(next(i for i in ui.items() if i.property('text')=='Targets (2)' and 'Button' in i.metaObject().className())); QTest.mouseClick(ui.view,Qt.LeftButton,Qt.NoModifier,QPoint(int(x),int(y))); ui.pause(300)
    QTest.mouseMove(ui.view,QPoint(5,595)); ui.pause(400); save(m+'targets.png'); QTest.keyClick(ui.view,Qt.Key_Escape); ui.pause(300)
    hx,hy=ui.center(ui.find('helpButton')); gx=int(hx-ui.find('helpButton').width()/2-22)
    QTest.mouseClick(ui.view,Qt.LeftButton,Qt.NoModifier,QPoint(gx,int(hy))); ui.pause(300); QTest.mouseMove(ui.view,QPoint(5,595)); ui.pause(400); save(m+'settings-general.png')
    x,y=ui.center(ui.find('settingsTabs'),.5); QTest.mouseClick(ui.view,Qt.LeftButton,Qt.NoModifier,QPoint(int(x),int(y))); QTest.mouseMove(ui.view,QPoint(5,595)); ui.pause(400); save(m+'settings-names.png'); QTest.keyClick(ui.view,Qt.Key_Escape); ui.pause(300)
    # both
    for n in ('Photos','To sort'): shutil.rmtree(WORK/'Inbox'/n)
    (WORK/'Inbox/untitled.pdf').unlink(); ui.view.resize(1300,660); ui.backend.refresh(); ui.backend.setMode('both'); ui.pause(300)
    ui.table.setHint(ui.row('scan_0002.pdf'),'client Sample AG'); suggest(*ALL); select('scan_0001.pdf'); save(m+'both.png')
sys.stdout.flush(); os._exit(0)
