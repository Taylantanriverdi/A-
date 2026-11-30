"""DentalMill uygulamasini baslatir."""
from __future__ import annotations

import argparse
import sys

from PySide6.QtGui import QIcon, QPixmap, QPainter, QColor, QFont
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication

from ..config import MachineConfig
from .main_window import MainWindow
from .theme import QSS


def make_icon() -> QIcon:
    pm = QPixmap(64, 64)
    pm.fill(Qt.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.Antialiasing)
    p.setBrush(QColor("#1f6fd1"))
    p.setPen(Qt.NoPen)
    p.drawRoundedRect(2, 2, 60, 60, 14, 14)
    p.setPen(QColor("white"))
    f = QFont()
    f.setPointSize(26)
    f.setBold(True)
    p.setFont(f)
    p.drawText(pm.rect(), Qt.AlignCenter, "DM")
    p.end()
    return QIcon(pm)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="dentalmill")
    ap.add_argument("--config", help="machine.json yolu")
    ap.add_argument("--demo", action="store_true", help="sahte kartla otomatik baglan")
    ap.add_argument("file", nargs="?", help="acilacak hyperDENT .nc dosyasi")
    args, qt_args = ap.parse_known_args(argv)
    app = QApplication.instance() or QApplication([sys.argv[0], *qt_args])
    app.setApplicationName("DentalMill")
    app.setOrganizationName("DentalMill")
    app.setStyle("Fusion")
    app.setStyleSheet(QSS)
    app.setWindowIcon(make_icon())
    win = MainWindow(MachineConfig.load(args.config))
    win.show()
    if args.demo:
        win.ctl.connect_board("fake")
    if args.file:
        win.job.load_file(args.file)
    return app.exec()
