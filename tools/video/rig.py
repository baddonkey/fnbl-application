"""The real FNBL window with invented files, a scripted LLM and a throwaway home. No local data."""
import json, os, shutil, sys, time
from pathlib import Path
from types import SimpleNamespace as N
REPO = Path(__file__).resolve().parents[2]
BUILD = Path(__file__).resolve().parent / "build"; BUILD.mkdir(exist_ok=True)
WORK = BUILD / ("work-" + Path(sys.argv[0]).stem + "".join(sys.argv[1:2]))
SHOWN = "C:\\Demo"                       # shown instead of the real path of WORK

def reset():
    shutil.rmtree(WORK, ignore_errors=True)
    (WORK / "profile").mkdir(parents=True)
os.environ.update(USERPROFILE=str(WORK / "profile"), HOME=str(WORK / "profile"), QT_QPA_PLATFORM="offscreen",
                  QT_QPA_FONTDIR="C:/Windows/Fonts")
sys.path.insert(0, str(REPO))
from PySide6.QtCore import QEvent, QObject, QPoint, QPointF, Qt, QUrl, qInstallMessageHandler
from PySide6.QtGui import QColor, QFont, QGuiApplication, QImage, QPageSize, QPainter, QPalette, QPdfWriter
from PySide6.QtQml import QQmlProperty
from PySide6.QtQuick import QQuickItem, QQuickView
from PySide6.QtQuickControls2 import QQuickStyle
from PySide6.QtTest import QTest
assert Path.home() == WORK / "profile"
(BUILD / "controls.conf").write_text("""[Controls]
Style=Fusion

[Fusion\\Palette]
Window=#1e1e1e
WindowText=#ffffff
Base=#2d2d2d
AlternateBase=#353535
Text=#ffffff
Button=#3c3c3c
ButtonText=#ffffff
Highlight=#0078d7
HighlightedText=#ffffff
Mid=#282828
Light=#787878
Midlight=#5a5a5a
Dark=#1e1e1e
Shadow=#000000
ToolTipBase=#3c3c3c
ToolTipText=#ffffff
PlaceholderText=#8c8c8c
""")
os.environ["QT_QUICK_CONTROLS_CONF"] = str(BUILD / "controls.conf")
qInstallMessageHandler(lambda t, c, m: "destroyed" in m or "propagateSizeHints" in m or print("QT:", m))
import fnbl_backend.suggest as sg
from fnbl_backend.about import About
from fnbl_backend.backend import Backend
from fnbl_backend.content import Content, extract_content
from fnbl_backend.file_table import FileTableModel
from fnbl_backend.settings import Settings
from fnbl_backend.structure_cache import StructureCache
from fnbl_backend.target_model import TargetModel
from fnbl_backend.treemodel import TreeModel

def mask(text):
    return text.replace(str(WORK), SHOWN) if isinstance(text, str) else text
_msg = Backend._set_message
Backend._set_message = lambda self, m: _msg(self, mask(m))
_data = TargetModel.data
TargetModel.data = lambda self, *a: mask(_data(self, *a))

# file: (title, lines, name, folder, reason)
DOCS = {
    "document (3).pdf": ("Tax Assessment 2024", ["Tax Office Sampletown", "Alex Sample, 1 Example Street", "Date: 15 March 2024", "", "Taxable income            48,200.00", "Tax due                    5,130.00"],
        "20240315_Tax_Assessment_2024.pdf", "Home/Taxes/2024", "Tax assessment for the year 2024."),
    "IMG_2041.jpg": ("Car Insurance Policy", ["Example Insurance", "Policy holder: Alex Sample", "Date: 10 January 2025", "", "Vehicle: compact car", "Annual premium: 612.00"],
        "20250110_Car_Insurance_Policy.jpg", "Home/Insurance/Car", "Photo of a car insurance policy."),
    "letter_final_v2.docx": ("Application", ["Alex Sample", "2 June 2025", "", "Dear Sir or Madam,", "I would like to apply for the open position."],
        "20250602_Application_Letter.docx", "Office/Staff/Applications", "Application letter for an open position."),
    "scan_0001.pdf": ("Invoice 1001", ["Bill to: Example Ltd", "Date: 18 April 2025", "", "Consulting, 12 hours         1,440.00", "Travel expenses                 85.00", "Total                        1,525.00"],
        "20250418_Example_Ltd_Invoice_1001.pdf", "Office/Clients/Example Ltd/Invoices", "Invoice issued to Example Ltd."),
    "scan_0002.pdf": ("Service Contract", ["between Sample AG and the contractor", "Date: 5 May 2025", "", "1. Services", "2. Remuneration", "3. Term and termination"],
        "20250505_Sample_AG_Service_Contract.pdf", "Office/Clients/Sample AG/Contracts", "Signed service contract with Sample AG."),
    "scan_0003.pdf": ("Meeting Notes", ["Date: 12 May 2025", "", "Participants: A. Sample, B. Example", "1. Schedule for the summer", "2. Open questions", "3. Next meeting"],
        "20250512_Meeting_Notes.pdf", "NO_MATCH", "The notes do not say which client they belong to."),
}
FOLDER = {"Project Alpha": ("Office/Projects", "The files are drawings and notes of one project.")}
STRUCTURE = """Office/Clients/Example Ltd/Contracts Office/Clients/Example Ltd/Invoices Office/Clients/Sample AG/Contracts
Office/Clients/Sample AG/Invoices Office/Clients/Sample AG/Meetings Office/Projects Office/Staff/Applications Office/Staff/Contracts Office/Marketing
Home/Taxes/2023 Home/Taxes/2024 Home/Taxes/2025 Home/Insurance/Car Home/Insurance/Household Home/Health Home/Photos/2025"""

def paint(device, w, title, lines):
    p = QPainter(device); s = w / 1000
    font = QFont("Arial"); font.setPixelSize(int(52 * s)); font.setBold(True); p.setFont(font)
    p.setPen(QColor("#1b2a41")); p.drawText(int(90 * s), int(170 * s), title)
    p.fillRect(int(90 * s), int(200 * s), int(820 * s), max(2, int(5 * s)), QColor("#4c7bd9"))
    font.setPixelSize(int(29 * s)); font.setBold(False); p.setFont(font); p.setPen(QColor("#333333"))
    for i, line in enumerate(lines):
        p.drawText(int(90 * s), int((290 + i * 58) * s), line)
    p.end()

def page_image(name, w=1000):
    title, lines = DOCS[name][:2]
    image = QImage(w, int(w * 1.414), QImage.Format.Format_RGB32); image.fill(Qt.GlobalColor.white)
    paint(image, w, title, lines); return image

def make_files(inbox: Path):
    for name, (title, lines, *_) in DOCS.items():
        f = inbox / name; f.parent.mkdir(parents=True, exist_ok=True)
        if f.suffix == ".pdf":
            pdf = QPdfWriter(str(f)); pdf.setPageSize(QPageSize(QPageSize.PageSizeId.A4)); paint(pdf, pdf.width(), title, lines)
        elif f.suffix == ".jpg": page_image(name).save(str(f))
        else: f.write_text("invented sample")
    (inbox / "untitled.pdf").touch()
    for path in ("Photos/lake.jpg", "Photos/harbour.jpg", "Project Alpha/drawing.txt", "Project Alpha/notes.txt", "To sort/list.txt"):
        f = inbox / path; f.parent.mkdir(parents=True, exist_ok=True); f.write_text("invented sample")
    import re
    for path in re.findall(r"(?:Office|Home)/.*?(?= Office/| Home/|\n|$)", STRUCTURE):
        (WORK / path.strip()).mkdir(parents=True, exist_ok=True)

class Llm:
    delay = 0.0; current = ""; override = {}   # override: (name, kind, hint?) set by the scripts
    def chat(self, **k):
        time.sleep(self.delay)
        prompt, name = k["messages"][-1]["content"], Llm.current
        doc = DOCS.get(name) or next((d for d in DOCS.values() if name.startswith(d[2][:-4])), None)
        if "folder" in k["format"]["properties"]:
            folder, reason = (doc[3], doc[4]) if doc else FOLDER.get(name, ("NO_MATCH", "Nothing tells what this is about."))
            if doc and doc[0] == "Meeting Notes" and "client Sample AG" in prompt:
                folder, reason = "Office/Clients/Sample AG/Meetings", "Meeting notes, and the hint names Sample AG."
            answer = {"reason": reason, "folder": folder}
        else:
            answer = {"filename": doc[2] if doc else name}
        n = len(prompt)
        return N(message=N(content=json.dumps(answer)), prompt_eval_count=1850 + n % 90, eval_count=38 + n % 9,
                 prompt_eval_duration=920_000_000, eval_duration=610_000_000, load_duration=0, total_duration=1_640_000_000)
def _extract(path):
    Llm.current = path.name
    return Content(text="\n".join(DOCS["letter_final_v2.docx"][1])) if path.suffix == ".docx" else extract_content(path)
import fnbl_backend.settings as st
st.QFontDatabase = N(SystemFont=N(FixedFont=0), systemFont=lambda _: QFont('Consolas', 10))
sg.create_client = lambda url: Llm()
sg.extract_content = _extract
import fnbl_backend.backend as bk
class FileManager:
    """Never changes the menu of the real Explorer."""
    name = "Explorer"; on = False
    def registered(self): return self.on
    def register(self): self.on = True
    def unregister(self): self.on = False
_manager = FileManager()
bk.file_manager = lambda: _manager

def palette():
    p = QPalette(); C = QPalette.ColorRole
    for role, c in {C.Window: "#1e1e1e", C.WindowText: "#ffffff", C.Base: "#2d2d2d", C.AlternateBase: "#353535", C.Text: "#ffffff",
                    C.Button: "#3c3c3c", C.ButtonText: "#ffffff", C.Highlight: "#0078d7", C.HighlightedText: "#ffffff",
                    C.Mid: "#282828", C.Light: "#787878", C.Midlight: "#5a5a5a", C.Dark: "#1e1e1e", C.Shadow: "#000000",
                    C.ToolTipBase: "#3c3c3c", C.ToolTipText: "#ffffff", C.PlaceholderText: "#8c8c8c", C.Accent: "#0078d7"}.items():
        p.setColor(role, QColor(c))
    for role in (C.Text, C.ButtonText, C.WindowText): p.setColor(QPalette.ColorGroup.Disabled, role, QColor("#7d7d7d"))
    return p

class Ui:
    def __init__(self, size, mode="locations", targets=True):
        reset()
        QQuickStyle.setStyle("Fusion")
        self.app = QGuiApplication.instance() or QGuiApplication([])
        font = QFont("Segoe UI"); font.setPixelSize(13); font.setHintingPreference(QFont.HintingPreference.PreferNoHinting); self.app.setFont(font); self.app.styleHints().setColorScheme(Qt.ColorScheme.Dark); self.app.setPalette(palette())
        make_files(WORK / "Inbox")
        self.settings = s = Settings(WORK / "profile/settings.json")
        s.setMode(mode)
        self.tree, self.table = TreeModel(), FileTableModel(mode)
        self.targets = TargetModel(s, StructureCache(WORK / "profile/structures"))
        self.backend = Backend(self.tree, self.table, self.targets, s)
        self.about = About()
        self.view = v = QQuickView(); v.setResizeMode(QQuickView.ResizeMode.SizeRootObjectToView)
        v.engine().addImportPath(str(REPO))
        for n, o in dict(treeModel=self.tree, tableModel=self.table, targetModel=self.targets, settings=s, backend=self.backend, about=self.about).items():
            v.engine().rootContext().setContextProperty(n, o)
        v.loadFromModule("FnblApp", "Main"); v.resize(*size); v.show()
        for role in ("text", "buttonText", "windowText"):
            QQmlProperty(v.rootObject(), f"palette.disabled.{role}").write(QColor("#787878"))
        if targets:
            for name, text in (("Office", "clients, projects and staff"), ("Home", "private: taxes, insurance, health")):
                self.targets.add(QUrl.fromLocalFile(str(WORK / name))); self.wait()
                self.targets.edit(self.targets.rowCount() - 1, name, text)
        self.backend.open_folder(WORK / "Inbox"); self.pause(400)
        self.tv = self.find("tableView")
    def open_files(self, names):
        """As started from the file manager"""
        self.backend.setMode("names"); self.backend.open_files([WORK / "Inbox" / n for n in names]); self.pause(300)
    def pause(self, ms):
        end = time.monotonic() + ms / 1000
        while time.monotonic() < end:  # qWait alone starves the worker thread
            self.app.processEvents(); time.sleep(.002)
    def wait(self):
        self.pause(30)
        while self.backend.running: self.pause(10)
        self.pause(60)
    def row(self, name):
        return next(r for r in range(self.table.rowCount()) if self.table.filenameAt(r) == name)
    def items(self, item=None):
        item = item or self.view.contentItem()
        for child in item.childItems():
            yield child; yield from self.items(child)
    def find(self, object_name): return next(i for i in self.items() if i.objectName() == object_name)
    def text(self, text, kind="", under=None):
        """The visible item with this text."""
        for i in self.items(under):
            if i.isVisible() and i.property("text") == text and i.width() > 0 and kind in i.metaObject().className(): return i
        raise LookupError(text)
    def center(self, item, dx=.5, dy=.5):
        p = item.mapToScene(QPointF(item.width() * dx, item.height() * dy)); return p.x(), p.y()
    def cell(self, row, column): return self.tv.childAt, row, column
    def cell_item(self, row, column):
        return next(i for i in self.items(self.tv) if i.property("row") == row and i.property("column") == column and i.property("filename") is not None and i.isVisible())
    def in_cell(self, row, column, object_name=None, text=None):
        for i in self.items(self.cell_item(row, column)):
            if i.isVisible() and ((object_name and i.objectName() == object_name) or (text and i.property("text") == text and "Button" in i.metaObject().className())): return i
        raise LookupError((object_name, text))
    def grab(self): return self.view.grabWindow()
