"""PrimerMill 2 diyalogları: tehlikeli onay, HOME geri sayımı, yarım iş, yeni blok."""
from __future__ import annotations

from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import (QComboBox, QDialog, QDoubleSpinBox, QGridLayout, QHBoxLayout,
                               QLabel, QLineEdit, QPushButton, QSpinBox, QVBoxLayout)

from ..theme import ERR, GOLD, MUTED, OK, WARN


def _btn(text: str, bg: str, fg: str = "white", h: int = 54) -> QPushButton:
    b = QPushButton(text)
    b.setMinimumHeight(h)
    b.setStyleSheet(f"QPushButton{{background:{bg}; color:{fg}; border-radius:10px; font-size:13pt;"
                    f"font-weight:800; padding:6px 18px;}}")
    return b


class DangerDialog(QDialog):
    """TEHLİKELİ İŞLEM: eski/yeni değerler ve alınan yedek gösterilir; varsayılan VAZGEÇ."""

    def __init__(self, title: str, text: str, rows: list[tuple[str, str, str]], backup: str = "",
                 parent=None):
        super().__init__(parent)
        self.setWindowTitle("Tehlikeli işlem")
        self.setMinimumWidth(620)
        v = QVBoxLayout(self)
        v.setContentsMargins(0, 0, 0, 12)
        head = QLabel(f"⚠  TEHLİKELİ İŞLEM — {title}")
        head.setStyleSheet(f"background:{ERR}; color:white; font-size:15pt; font-weight:900; padding:14px 18px;")
        v.addWidget(head)
        body = QVBoxLayout()
        body.setContentsMargins(20, 8, 20, 0)
        lab = QLabel(text)
        lab.setWordWrap(True)
        body.addWidget(lab)
        g = QGridLayout()
        for c, h in enumerate(("DEĞER", "ESKİ", "YENİ")):
            x = QLabel(h)
            x.setStyleSheet(f"color:{MUTED}; font-weight:700;")
            g.addWidget(x, 0, c, Qt.AlignLeft if c == 0 else Qt.AlignRight)
        for r, (name, old, new) in enumerate(rows, 1):
            g.addWidget(QLabel(f"<b>{name}</b>"), r, 0)
            o = QLabel(old)
            n = QLabel(new)
            o.setStyleSheet("font-family:Consolas,monospace;")
            n.setStyleSheet(f"font-family:Consolas,monospace; color:{WARN if old != new else MUTED};")
            g.addWidget(o, r, 1, Qt.AlignRight)
            g.addWidget(n, r, 2, Qt.AlignRight)
        body.addLayout(g)
        if backup:
            b = QLabel(f"🖫  Yedek alındı:  {backup}")
            b.setStyleSheet(f"color:{OK}; font-weight:700;")
            b.setWordWrap(True)
            body.addWidget(b)
        v.addLayout(body)
        row = QHBoxLayout()
        row.setContentsMargins(20, 10, 20, 0)
        self.no = _btn("✕  VAZGEÇ", "#1F242D")
        self.yes = _btn("⚠  EVET, UYGULA", ERR)
        row.addWidget(self.no)
        row.addWidget(self.yes)
        v.addLayout(row)
        self.no.clicked.connect(self.reject)
        self.yes.clicked.connect(self.accept)
        self.no.setDefault(True)
        self.no.setFocus()


class CountdownDialog(QDialog):
    """Açılışta HOME öncesi geri sayım (İPTAL / ŞİMDİ BAŞLA). Süre bitince kabul edilir."""

    def __init__(self, seconds: int, text: str = "HOME (tüm eksenler)", parent=None):
        super().__init__(parent)
        self.setWindowTitle("Otomatik hazırlık")
        self.left = seconds
        v = QVBoxLayout(self)
        self.lab = QLabel()
        self.lab.setAlignment(Qt.AlignCenter)
        self.text = text
        v.addWidget(self.lab)
        row = QHBoxLayout()
        cancel = _btn("İPTAL", "#1F242D")
        now = _btn("ŞİMDİ BAŞLA", "#166534")
        row.addWidget(cancel)
        row.addWidget(now)
        v.addLayout(row)
        cancel.clicked.connect(self.reject)
        now.clicked.connect(self.accept)
        cancel.setFocus()
        self._show()
        self.t = QTimer(self)
        self.t.timeout.connect(self._tick)
        self.t.start(1000)

    def _show(self) -> None:
        self.lab.setText(f"<div style='font-size:13pt'>{self.text}</div>"
                         f"<div style='font-size:44pt; font-weight:900; color:{GOLD}'>{self.left}</div>"
                         f"<div style='color:{MUTED}'>saniye sonra başlayacak. Çalışma alanının boş olduğundan "
                         f"emin olun.</div>")

    def _tick(self) -> None:
        self.left -= 1
        if self.left <= 0:
            self.t.stop()
            self.accept()
        else:
            self._show()


class DevamDialog(QDialog):
    """Yarım kalan iş: KALDIĞI YERDEN / TAKIM BAŞINDAN / BAŞTAN / VAZGEÇ."""

    def __init__(self, name: str, line: int, tool_point: tuple[int, int] | None, when: str = "", parent=None):
        super().__init__(parent)
        self.setWindowTitle("Yarım kalan iş")
        self.setMinimumWidth(560)
        self.choice = None
        v = QVBoxLayout(self)
        lab = QLabel(f"<div style='font-size:14pt; font-weight:800'>{name} yarım kalmış</div>"
                     f"<div style='color:{MUTED}'>Son ulaşılan satır {line:,} {('· ' + when) if when else ''}</div>"
                     .replace(",", "."))
        lab.setWordWrap(True)
        v.addWidget(lab)
        b1 = _btn(f"KALDIĞI YERDEN  (satır {line:,})".replace(",", "."), "#166534")
        b1.setToolTip("Gerekli takım takılır/ölçülür, spindle açılır, takım son konuma üstten iner.")
        v.addWidget(b1)
        b1.clicked.connect(lambda: self._pick(line))
        if tool_point:
            n, t = tool_point
            b2 = _btn(f"T{t} BAŞINDAN  (satır {n:,}, en güvenli)".replace(",", "."), "#1D4ED8")
            v.addWidget(b2)
            b2.clicked.connect(lambda: self._pick(n))
        b3 = _btn("BAŞTAN", "#1F242D")
        v.addWidget(b3)
        b3.clicked.connect(lambda: self._pick(1))
        b4 = _btn("VAZGEÇ", "#1F242D", h=44)
        v.addWidget(b4)
        b4.clicked.connect(self.reject)

    def _pick(self, line: int) -> None:
        self.choice = line
        self.accept()


class BlokDialog(QDialog):
    """Yeni blok: diske isim/numara kazıma (PrimerMill 2 'YENİ BLOK')."""

    def __init__(self, default_name: str, has_job: bool, side: str = "9", thickness: float = 18.0, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Yeni blok")
        self.setMinimumWidth(560)
        self.action = None
        v = QVBoxLayout(self)
        v.addWidget(QLabel("<div style='font-size:14pt; font-weight:800'>Yeni blok takıldı</div>"
                           f"<div style='color:{MUTED}'>İsim/numara diskin kenarına, yay üzerine kazınır "
                           "(PrimerMill ile aynı yazı ve referans çizgisi).</div>"))
        g = QGridLayout()
        self.name = QLineEdit(default_name)
        self.name.setMaxLength(10)
        self.thick = QDoubleSpinBox()
        self.thick.setRange(10, 30)
        self.thick.setDecimals(1)
        self.thick.setValue(thickness)
        self.thick.setSuffix(" mm")
        self.depth = QDoubleSpinBox()
        self.depth.setRange(0.05, 0.5)
        self.depth.setSingleStep(0.05)
        self.depth.setValue(0.2)
        self.depth.setSuffix(" mm")
        self.side = QComboBox()
        self.side.addItem("Saat 9", "9")
        self.side.addItem("Saat 3", "3")
        self.side.setCurrentIndex(0 if side == "9" else 1)
        self.tool = QSpinBox()
        self.tool.setRange(1, 6)
        self.tool.setValue(2)
        self.tool.setPrefix("T")
        for r, (lab, w) in enumerate((("İsim (en çok 10)", self.name), ("Disk kalınlığı", self.thick),
                                      ("Kazıma derinliği", self.depth), ("Konum", self.side),
                                      ("Takım", self.tool))):
            g.addWidget(QLabel(lab), r, 0)
            g.addWidget(w, r, 1)
        v.addLayout(g)
        b1 = _btn("KAZI VE İŞE BAŞLA", "#166534")
        b1.setEnabled(has_job)
        if not has_job:
            b1.setToolTip("Önce bir iş seçin")
        b2 = _btn("SADECE İSMİ KAZI", "#1D4ED8")
        b3 = _btn("VAZGEÇ", "#1F242D", h=44)
        for b in (b1, b2, b3):
            v.addWidget(b)
        b1.clicked.connect(lambda: self._act("birlesik"))
        b2.clicked.connect(lambda: self._act("sadece"))
        b3.clicked.connect(self.reject)

    def _act(self, a: str) -> None:
        self.action = a
        self.accept()

    def values(self) -> dict:
        from ...blok import metni_temizle
        return {"metin": metni_temizle(self.name.text()), "kalinlik": self.thick.value(),
                "derin": self.depth.value(), "konum": self.side.currentData(), "takim": self.tool.value()}


class ToolPickDialog(QDialog):
    """TAKIM (PrimerMill 2 Diyalog.TakimSec): T1–T6 ve BOŞALT (T0). choice: 0–6, None = vazgeç."""

    def __init__(self, current: int, names: dict, absent: set, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Takım değiştir")
        self.setMinimumWidth(620)
        self.choice = None
        v = QVBoxLayout(self)
        head = QLabel(f"İş milinde: {'T' + str(current) if current else 'boş'}  ·  hangi takım alınsın?")
        head.setStyleSheet("font-size:14pt; font-weight:800;")
        v.addWidget(head)
        g = QGridLayout()
        g.setSpacing(10)
        self.buttons = {}
        for i, t in enumerate(range(1, 7)):
            name = names.get(t, "")
            sub = "İŞ MİLİNDE" if t == current else "MAGAZİNDE YOK" if t in absent else (name or "hazır")
            b = QPushButton(f"T{t}\n{sub}")
            b.setMinimumHeight(78)
            b.setEnabled(t != current and t not in absent)
            b.setStyleSheet(f"QPushButton{{font-size:13pt; font-weight:800; border:2px solid {GOLD}; border-radius:10px;}}"
                            "QPushButton:disabled{border:1px solid #2a2f38; color:#5b6372;}")
            b.clicked.connect(lambda _=False, n=t: self._pick(n))
            g.addWidget(b, i // 3, i % 3)
            self.buttons[t] = b
        v.addLayout(g)
        self.empty = _btn("BOŞALT (T0)  ·  frezi yuvasına bırak", "#3a2f0b", GOLD)
        self.empty.setEnabled(current != 0)
        self.empty.clicked.connect(lambda: self._pick(0))
        v.addWidget(self.empty)
        row = QHBoxLayout()
        self.page = QPushButton("TAKIMLAR SAYFASI ›")
        self.page.setMinimumHeight(48)
        self.page.clicked.connect(lambda: self.done(2))
        row.addWidget(self.page)
        row.addStretch(1)
        cancel = _btn("VAZGEÇ", "#2a2f38")
        cancel.setDefault(True)
        cancel.clicked.connect(self.reject)
        row.addWidget(cancel)
        v.addLayout(row)

    def _pick(self, n: int) -> None:
        self.choice = n
        self.accept()


class JobPickDialog(QDialog):
    """İŞ SEÇ (PrimerMill 2 Diyalog.ListeSec): iş klasörlerindeki .nc dosyaları, en yeni üstte;
    GÖZAT… Windows dosya seçicisini açar. path: seçilen dosya; browse: GÖZAT'a basıldı."""

    EXT = (".nc", ".cnc", ".tap", ".gcode", ".ngc")

    def __init__(self, folders: list, parent=None, limit: int = 200, recent: list | None = None):
        super().__init__(parent)
        from pathlib import Path
        from PySide6.QtWidgets import QListWidget, QListWidgetItem
        import time as _t
        self.setWindowTitle("İş seç")
        self.resize(720, 560)
        self.path = None
        self.browse = False
        v = QVBoxLayout(self)
        head = QLabel("İş seçin (son açılanlar üstte)")
        head.setStyleSheet("font-size:14pt; font-weight:800;")
        v.addWidget(head)
        files, seen = [], set()
        for d in folders:
            try:
                for f in Path(d).iterdir():
                    if f.suffix.lower() in self.EXT and f.is_file() and f.resolve() not in seen:
                        seen.add(f.resolve())
                        files.append(f)
            except OSError:
                continue
        files.sort(key=lambda f: f.stat().st_mtime, reverse=True)
        # son acilan isler (en son acilan en ustte), sonra klasorlerdeki digerleri (en yeni dosya ustte)
        rec = []
        for r in recent or []:
            try:
                rp = Path(r["path"])
                if rp.is_file() and rp.resolve() not in {x.resolve() for x, _ in rec}:
                    rec.append((rp, r.get("time", "")))
            except (OSError, KeyError, TypeError):
                continue
        rec_set = {x.resolve() for x, _ in rec}
        rest = [f for f in files if f.resolve() not in rec_set]
        self.files = ([x for x, _ in rec] + rest)[:limit]
        opened = {x.resolve(): t for x, t in rec}
        self.list = QListWidget()
        self.list.setStyleSheet(
            "QListWidget{font-size:12.5pt; background:#0F1217; color:#E7E8EA; border:1px solid #2A2F39;"
            "border-radius:8px; outline:0;}"
            "QListWidget::item{padding:10px 8px; border-bottom:1px solid #1E222B; color:#E7E8EA;}"
            "QListWidget::item:selected{background:#3B82F6; color:white;}"
            "QListWidget::item:hover:!selected{background:#1A1F28;}")
        for f in self.files:
            st = f.stat()
            when = _t.strftime("%d.%m.%Y %H:%M", _t.localtime(st.st_mtime))
            mark = f"⟲ son açılan {opened[f.resolve()]}  ·  " if f.resolve() in opened else ""
            it = QListWidgetItem(f"{f.name}\n    {mark}{when}  ·  {st.st_size / 1e6:.1f} MB  ·  {f.parent}")
            self.list.addItem(it)
        if not self.files:
            self.list.addItem("İş klasörlerinde .nc dosyası yok: GÖZAT… ile seçin")
            self.list.setEnabled(False)
        else:
            self.list.setCurrentRow(0)
        self.list.itemDoubleClicked.connect(lambda _it: self._ok())
        v.addWidget(self.list, 1)
        row = QHBoxLayout()
        br = QPushButton("GÖZAT…")
        br.setMinimumHeight(52)
        br.clicked.connect(self._browse)
        row.addWidget(br)
        row.addStretch(1)
        cancel = _btn("VAZGEÇ", "#2a2f38")
        cancel.clicked.connect(self.reject)
        self.ok = _btn("SEÇ", "#166534")
        self.ok.setEnabled(bool(self.files))
        self.ok.clicked.connect(self._ok)
        row.addWidget(cancel)
        row.addWidget(self.ok)
        v.addLayout(row)

    def _ok(self) -> None:
        i = self.list.currentRow()
        if 0 <= i < len(self.files):
            self.path = self.files[i]
            self.accept()

    def _browse(self) -> None:
        self.browse = True
        self.accept()


class ToolLeftDialog(QDialog):
    """İş başlarken milde frez kaldı: otomatik yerine bırak / pensi aç (operatör alır) / vazgeç.
    choice: 'drop' | 'open' | None."""

    def __init__(self, tool: int, uncertain: bool, manual: bool, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Milde frez var")
        self.setMinimumWidth(600)
        self.choice = None
        v = QVBoxLayout(self)
        head = QLabel(f"⚠  İş mili boş değil{'' if uncertain else f': T{tool} takılı'}")
        head.setStyleSheet(f"background:{WARN}; color:#111; font-size:15pt; font-weight:900; padding:12px 16px;")
        v.addWidget(head)
        txt = ("Önceki takım değişimi yarım kaldı; mildeki frez bilinmiyor.\n"
               "Güvenli yol: pensi açıp frezi elle alın." if uncertain else
               "Program boş milde başlamalı. Frez nasıl bırakılsın?")
        t = QLabel(txt)
        t.setWordWrap(True)
        t.setStyleSheet("font-size:12pt; padding:8px 4px;")
        v.addWidget(t)
        self.b_drop = _btn(f"FREZİ YERİNE BIRAK  ·  T{tool} → {tool}. yuva" + ("  (manuel adımlarla)" if manual else
                                                                                "  (otomatik)"), "#166534")
        self.b_drop.setVisible(not uncertain and tool > 0)
        self.b_drop.clicked.connect(lambda: self._pick("drop"))
        v.addWidget(self.b_drop)
        self.b_open = _btn("PENSİ AÇ, FREZİ BEN ALAYIM", "#3a2f0b", GOLD)
        self.b_open.clicked.connect(lambda: self._pick("open"))
        v.addWidget(self.b_open)
        cancel = _btn("VAZGEÇ", "#2a2f38", h=44)
        cancel.setDefault(True)
        cancel.clicked.connect(self.reject)
        v.addWidget(cancel)
        note = QLabel("Seçimden sonra iş kendiliğinden başlar.")
        note.setStyleSheet(f"color:{MUTED};")
        v.addWidget(note)

    def _pick(self, c: str) -> None:
        self.choice = c
        self.accept()
