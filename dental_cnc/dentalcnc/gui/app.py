"""DentalMill uygulamasini baslatir."""
from __future__ import annotations

import argparse
import sys

from PySide6.QtGui import QIcon, QPixmap, QPainter, QColor, QFont
from PySide6.QtCore import Qt
from PySide6.QtNetwork import QLocalServer, QLocalSocket
from PySide6.QtWidgets import QApplication, QMessageBox

INSTANCE_KEY = "DentalMill-tek-pencere"

from ..config import MachineConfig
from .main_window import MainWindow
from .theme import QSS


def make_icon() -> QIcon:
    from pathlib import Path
    png = Path(__file__).with_name("icon.png")          # TMOT simgesi
    if png.exists():
        return QIcon(str(png))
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
    ap.add_argument("file", nargs="?", help="açılacak hyperDENT .nc dosyası")
    args, qt_args = ap.parse_known_args(argv)
    app = QApplication.instance() or QApplication([sys.argv[0], *qt_args])
    app.setApplicationName("DentalMill")
    app.setOrganizationName("DentalMill")    # ayar anahtari: degistirilirse kayitli ayarlar kaybolur
    app.setApplicationDisplayName("TMOT")
    app.setStyle("Fusion")
    app.setStyleSheet(QSS)
    app.setWindowIcon(make_icon())
    # tek program: ikinci DentalMill ayni karti/portu kullanir ve 3B sayfa yanlis programi gosterir
    sock = QLocalSocket()
    sock.connectToServer(INSTANCE_KEY)
    if sock.waitForConnected(500):
        sock.write(b"goster")
        sock.waitForBytesWritten(500)
        sock.disconnectFromServer()
        QMessageBox.information(None, "TMOT", "TMOT zaten açık; açık olan pencere öne getirildi.\n"
                                "Görünmüyorsa görev çubuğundan veya Görev Yöneticisi'nden kapatıp yeniden açın.")
        return 0
    QLocalServer.removeServer(INSTANCE_KEY)          # cokmus programdan kalan isim
    guard = QLocalServer()
    guard.listen(INSTANCE_KEY)
    win = MainWindow(MachineConfig.load(args.config))

    def _raise():
        c = guard.nextPendingConnection()
        if c is not None:
            c.close()
        win.showNormal()
        win.raise_()
        win.activateWindow()
        win.open_live_sim()
    guard.newConnection.connect(_raise)
    win._instance_guard = guard
    win.show()
    if args.demo:
        win.ctl.connect_board("fake")
    if args.file:
        win.job.load_file(args.file)
    return app.exec()
