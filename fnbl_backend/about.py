"""What the Help menu shows."""

from pathlib import Path

from PySide6.QtCore import Property, QObject, QUrl, Slot
from PySide6.QtGui import QDesktopServices

from fnbl_backend import __version__

WEBSITE = "https://github.com/baddonkey/fnbl-application"
LEGAL_DIR = Path(__file__).resolve().parent.parent / "FnblApp" / "legal"


class About(QObject):
    @Property(str, constant=True)
    def version(self) -> str:
        return __version__

    @Property(str, constant=True)
    def website(self) -> str:
        return WEBSITE

    @Property(str, constant=True)
    def manual(self) -> str:
        """The manual of exactly this version."""
        return f"{WEBSITE}/blob/v{__version__}/docs/UserManual.md"

    @Property(str, constant=True)
    def thirdParty(self) -> str:
        return (LEGAL_DIR / "ThirdParty.md").read_text("utf-8")

    @Slot(str)
    def open(self, url: str):
        QDesktopServices.openUrl(QUrl(url))

    @Slot()
    def openLicenses(self):
        QDesktopServices.openUrl(QUrl.fromLocalFile(str(LEGAL_DIR)))
