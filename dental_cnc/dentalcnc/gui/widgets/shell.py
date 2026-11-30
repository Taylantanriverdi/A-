"""PrimerMill 2 kabuğu: üst şerit, sol menü, alt şerit, kart ve büyük düğme."""
from __future__ import annotations

import time

from PySide6.QtCore import QEvent, QObject, Qt, QTimer, Signal
from PySide6.QtWidgets import (QButtonGroup, QFrame, QHBoxLayout, QLabel, QPushButton,
                               QSizePolicy, QVBoxLayout, QWidget)

from ..theme import ERR, GOLD, MUTED, OFF, OK, PREP, RUN, TEXT, WARN

GUNLER = ["Pzt", "Sal", "Çar", "Per", "Cum", "Cmt", "Paz"]
AYLAR = ["Ocak", "Şubat", "Mart", "Nisan", "Mayıs", "Haziran", "Temmuz", "Ağustos", "Eylül",
         "Ekim", "Kasım", "Aralık"]


class _DeniedHub(QObject):
    """Pasif düğmeye dokunulunca nedeni yayınlar (ana pencere alt şeritte gösterir; PrimerMill 2)."""
    denied = Signal(str)


DENIED = _DeniedHub()


class _ReasonFilter(QObject):
    """Pasif (disabled) düğmeye gelen dokunuşu yakalar; olay filtresi yalnız o düğmede çalışır."""

    def eventFilter(self, obj, ev) -> bool:  # noqa: N802
        if ev.type() == QEvent.MouseButtonRelease and not obj.isEnabled():
            why = getattr(obj, "reason", "") or obj.toolTip()
            if why:
                name = getattr(obj, "base_text", "") or obj.text().split("\n")[0].strip(" ⌂↻◎⏏")
                DENIED.denied.emit(f"{name}: {why}")
        return False


_FILTER = _ReasonFilter()


class StripButton(QPushButton):
    """Bakım şeridi düğmesi: pasifken nedeni ipucunda; dokununca alt şeritte."""

    def __init__(self, text: str, parent=None):
        super().__init__(text, parent)
        self.setObjectName("StripBtn")
        self.base_text = text.strip(" ⌂↻◎⏏")
        self.reason = ""
        self.installEventFilter(_FILTER)

    def minimumSizeHint(self):  # noqa: N802 - 1024x768'de 7 dugme sigsin; metin daralir, pencere buyumez
        from PySide6.QtCore import QSize
        return QSize(48, 36)

    def set_state(self, enabled: bool, reason: str = "") -> None:
        self.reason = "" if enabled else reason
        self.setEnabled(enabled)
        self.setToolTip(self.reason)


class Card(QFrame):
    """Başlıklı panel (İŞ, TAKIM, KONUM ...)."""

    def __init__(self, title: str = "", icon: str = "", parent=None):
        super().__init__(parent)
        self.setObjectName("Card")
        self.v = QVBoxLayout(self)
        self.v.setContentsMargins(14, 8, 14, 10)
        self.v.setSpacing(6)
        self.head = QHBoxLayout()
        self.title = QLabel(f"{icon}  {title.upper()}" if icon else title.upper())
        self.title.setObjectName("CardTitle")
        self.head.addWidget(self.title)
        self.head.addStretch(1)
        if title:
            self.v.addLayout(self.head)


class BigButton(QPushButton):
    """Büyük işlem düğmesi; pasifken altında nedeni yazar (PrimerMill: 'çalışırken kullanılamaz')."""

    COLORS = {"ok": ("#166534", "#22C55E"), "warn": ("#B45309", "#F59E0B"), "danger": ("#DC2626", "#EF4444"),
              "primary": ("#1D4ED8", "#3B82F6"), "gold": ("#3A2F0B", GOLD), "": ("#1F242D", "#323946")}

    def __init__(self, text: str, icon: str = "", role: str = "", parent=None):
        super().__init__(parent)
        self.setObjectName("BigBtn")
        self.base_text, self.icon_txt, self.role = text, icon, role
        self.reason = ""
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        self.installEventFilter(_FILTER)
        self._apply()

    def minimumSizeHint(self):  # noqa: N802 - kucuk ekranda (1024x768) metin kirpilir, pencere buyumez
        from PySide6.QtCore import QSize
        return QSize(90, 64)

    def set_text(self, text: str) -> None:
        if text == self.base_text:
            return
        self.base_text = text
        self._apply()

    def set_state(self, enabled: bool, reason: str = "") -> None:
        reason = "" if enabled else reason
        if reason == self.reason and enabled == self.isEnabled():
            return                              # 250 ms'de bir cagrilir: gereksiz yeniden cizim yok
        self.reason = reason
        self.setEnabled(enabled)
        self.setToolTip(reason)
        self._apply()

    def _apply(self) -> None:
        t = f"{self.icon_txt}\n{self.base_text}" if self.icon_txt else self.base_text
        if self.reason:
            t += f"\n{self.reason}"
        self.setText(t)
        bg, border = self.COLORS.get(self.role, self.COLORS[""])
        fg = "#111" if self.role in ("warn",) else TEXT
        if not self.isEnabled():
            self.setStyleSheet(f"QPushButton{{background:#151820; border:1px solid #232833; color:#566070;"
                               f"font-size:10pt;}}")
        else:
            self.setStyleSheet(f"QPushButton{{background:{bg}; border:2px solid {border}; color:{fg};}}"
                               f"QPushButton:pressed{{background:{border};}}")


STATE_STYLE = {
    "ready": ("HAZIR", OK), "run": ("ÇALIŞIYOR", RUN), "hold": ("DURAKLATILDI", WARN),
    "alarm": ("ALARM", ERR), "estop": ("ACİL STOP", ERR), "prep": ("HOME GEREKLİ", PREP),
    "off": ("BAĞLI DEĞİL", OFF), "home": ("HOME YAPILIYOR", RUN), "door": ("KAPI AÇIK", WARN),
}


class TopBar(QWidget):
    estop_clicked = Signal()
    conn_clicked = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("TopBar")
        self.setAttribute(Qt.WA_StyledBackground, True)
        h = QHBoxLayout(self)
        h.setContentsMargins(16, 4, 12, 4)
        h.setSpacing(14)
        h.setAlignment(Qt.AlignVCenter)
        brand = QLabel(f"<span style='color:{GOLD}; font-size:22pt'>◆</span>"
                       f"<span style='font-size:24pt; font-weight:900; letter-spacing:4px'>&nbsp;TMOT</span><br>"
                       f"<span style='color:{GOLD}; font-size:8pt; font-weight:800'>&nbsp;&nbsp;&nbsp;&nbsp;"
                       f"&nbsp;&nbsp;5 EKSEN DENTAL FREZE</span>")
        brand.setTextFormat(Qt.RichText)
        h.addWidget(brand)
        self.pill = QLabel()
        self.pill.setMinimumWidth(210)
        self.pill.setFixedHeight(56)
        h.addWidget(self.pill)
        self.conn = QPushButton("● Bağlı değil")
        self.conn.setObjectName("Chip")
        self.conn.setFixedHeight(36)
        self.conn.clicked.connect(self.conn_clicked.emit)
        h.addWidget(self.conn)
        self.demo = QLabel("DEMO")
        self.demo.setStyleSheet(f"color:{WARN}; border:2px solid {WARN}; border-radius:14px; padding:3px 12px;"
                                "font-weight:800;")
        self.demo.setFixedHeight(32)
        self.demo.setVisible(False)
        h.addWidget(self.demo)
        h.addStretch(1)
        self.clock = QLabel()
        self.clock.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        h.addWidget(self.clock)
        self.estop = QPushButton("ACİL\nSTOP")
        self.estop.setObjectName("Estop")
        self.estop.setToolTip("ACİL STOP (klavye: Esc). Basılınca iş kesilir, hareketler kilitlenir.")
        self.estop.clicked.connect(self.estop_clicked.emit)
        h.addWidget(self.estop)
        self.set_state("off")
        self._tick()
        self.timer = QTimer(self)
        self.timer.timeout.connect(self._tick)
        self.timer.start(1000)

    def _tick(self) -> None:
        t = time.localtime()
        self.clock.setText(f"<span style='font-family:Consolas,monospace; font-size:21pt; font-weight:700'>"
                           f"{t.tm_hour:02d}:{t.tm_min:02d}</span><br><span style='color:{MUTED}; font-size:9pt'>"
                           f"{t.tm_mday} {AYLAR[t.tm_mon - 1]} {GUNLER[t.tm_wday]}</span>")

    def set_state(self, key: str, detail: str = "") -> None:
        text, color = STATE_STYLE.get(key, STATE_STYLE["off"])
        if detail:
            text = f"{text}  ·  {detail}"
        dot = "#0B0D11" if key in ("ready", "hold", "prep") else "white"
        fg = "#0B0D11" if key in ("ready", "hold", "prep") else "white"
        self.pill.setText(f"<span style='color:{dot}; font-size:16pt'>●</span>&nbsp;&nbsp;"
                          f"<span style='font-size:17pt; font-weight:900; color:{fg}'>{text}</span>")
        self.pill.setStyleSheet(f"background:{color}; border-radius:27px; padding:4px 22px;")
        self.state_key = key

    def set_connection(self, desc: str) -> None:
        if desc:
            self.conn.setText(f"● {desc}")
            self.conn.setStyleSheet(f"QPushButton{{color:{TEXT};}}")
        else:
            self.conn.setText("● Bağlı değil  ·  BAĞLAN")
            self.conn.setStyleSheet(f"QPushButton{{color:{ERR};}}")
        self.demo.setVisible("demo" in desc.lower())


class NavBar(QWidget):
    page_selected = Signal(int)
    power_clicked = Signal()
    ITEMS = [("▶", "Üretim"), ("⇄", "Takımlar"), ("⌖", "Kalibrasyon"), ("⚙", "Ayarlar"),
             ("✚", "Bakım"), ("☰", "Kayıtlar")]

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("NavBar")
        self.setAttribute(Qt.WA_StyledBackground, True)
        self.setFixedWidth(96)
        v = QVBoxLayout(self)
        v.setContentsMargins(0, 8, 0, 8)
        v.setSpacing(4)
        self.group = QButtonGroup(self)
        self.buttons = []
        for i, (ic, name) in enumerate(self.ITEMS):
            b = QPushButton(f"{ic}\n{name}")
            b.setObjectName("NavBtn")
            b.setCheckable(True)
            b.setStyleSheet("QPushButton#NavBtn{font-size:9.5pt;}")
            self.group.addButton(b, i)
            v.addWidget(b)
            self.buttons.append(b)
        v.addStretch(1)
        self.power = StripButton("⏻\nKapat")
        self.power.setObjectName("NavBtn")
        self.power.base_text = "Kapat"
        self.power.setStyleSheet("QPushButton#NavBtn{font-size:9.5pt;}")
        self.power.clicked.connect(self.power_clicked.emit)
        v.addWidget(self.power)
        self.buttons[0].setChecked(True)
        self.group.idClicked.connect(self.page_selected.emit)

    def select(self, i: int) -> None:
        self.buttons[i].setChecked(True)


class BottomBar(QWidget):
    logs_clicked = Signal()
    release_clicked = Signal()
    ICON = {"info": ("ⓘ", MUTED), "ok": ("✓", OK), "warn": ("⚠", WARN), "error": ("✖", ERR)}

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("BottomBar")
        self.setAttribute(Qt.WA_StyledBackground, True)
        h = QHBoxLayout(self)
        h.setContentsMargins(16, 2, 12, 2)
        self.msg = QLabel("")
        self.msg.setTextFormat(Qt.RichText)
        h.addWidget(self.msg, 1)
        self.release = QPushButton("KİLİDİ KALDIR")
        self.release.setStyleSheet(f"QPushButton{{background:{ERR}; color:white; font-weight:800; border-radius:8px;"
                                   "padding:6px 16px;}")
        self.release.setVisible(False)
        self.release.clicked.connect(self.release_clicked.emit)
        h.addWidget(self.release)
        logs = QPushButton("Kayıtlar ›")
        logs.setFlat(True)
        logs.setStyleSheet(f"QPushButton{{color:{MUTED}; border:none; background:transparent;}}")
        logs.clicked.connect(self.logs_clicked.emit)
        h.addWidget(logs)

    def show_message(self, level: str, text: str) -> None:
        ic, color = self.ICON.get(level, self.ICON["info"])
        import html
        self.msg.setText(f"<span style='color:{color}; font-size:13pt'>{ic}</span>&nbsp;&nbsp;"
                         f"<span style='color:{MUTED}'>{time.strftime('%H:%M')}</span>&nbsp;&nbsp;"
                         f"<span style='font-size:11.5pt'>{html.escape(text)}</span>")
        self.last = (level, text)
