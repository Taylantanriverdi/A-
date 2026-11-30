"""İş öncesi kontrol listesi: işe başlamadan makine, takım ve operatör kontrolleri."""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QCheckBox, QDialog, QHBoxLayout, QLabel, QPushButton,
                               QVBoxLayout)

OK, WARN, BLOCK = "ok", "warn", "block"
ICON = {OK: ("✔", "#2ecc71"), WARN: ("⚠", "#f5a623"), BLOCK: ("✖", "#ff4d4f")}

OPERATOR_CHECKS = [
    "Disk (blank) tutucuya takıldı ve sıkıldı",
    "Kompresör açık, hava basıncı var",
    "Çalışma alanı boş, kapak kapalı",
]


def preflight_items(ctl, report, start_line: int = 1) -> list[tuple[str, str]]:
    """(seviye, metin) listesi. BLOCK varsa iş başlatılamaz."""
    items: list[tuple[str, str]] = []
    st = ctl.status.state
    if not ctl.is_connected:
        items.append((BLOCK, "Kart bağlı değil"))
    elif st.startswith("Alarm"):
        items.append((BLOCK, "Makine ALARM durumunda: Üretim › RESET, gerekirse HOME"))
    elif st != "Idle":
        items.append((WARN, f"Makine durumu '{st}' (Hazır değil)"))
    else:
        items.append((OK, "Makine hazır"))

    if ctl.homed:
        items.append((OK, "HOME yapıldı"))
    else:
        # PrimerMill 2 gibi: HOME olmadan konum bilinmez; is (ozellikle kaldigi yerden devam) baslatilmaz
        items.append((BLOCK, "HOME yapılmadı: konum bilinmiyor. Üretim › HOME yapın"))

    if report is None:
        items.append((BLOCK, "Dosya analiz edilmedi"))
        return items
    if report.ok:
        items.append((OK, "Analiz: UYGUN (limit, G-code, takım akışı)"))
    else:
        n = len(report.errors) + len(report.limit_violations) + len(report.unsupported)
        items.append((WARN, f"Analizde {n} sorun var (rapora bakın)"))

    if ctl.state.tc_pending:
        items.append((BLOCK, f"Takım değişimi yarım kaldı ({ctl.state.tc_pending}): mildeki takımı kontrol edip "
                             "Takımlar › Magazin › 'Mildeki takımı elle ayarla' ile kaydedin"))
    sr = getattr(ctl, "job_stock", None)
    if sr is not None and sr.crash_lines:
        items.append((WARN, "ÇARPIŞMA RİSKİ: G0 ile diskte kalan malzemeye dalış, satır "
                            + ", ".join(str(x) for x in sr.crash_lines[:6])))
    tool = ctl.state.tool
    if start_line <= 1:
        if tool == 0:
            items.append((OK, "Milde takım yok (T0), program boş milde başlar"))
        else:
            items.append((BLOCK, f"Milde T{tool} var: program boş milde başlamalı "
                                 "(Takımlar → Pens aç / T0 yap veya T0 M6)"))

    needed = sorted({b for _, _, b in report.tool_changes if b > 0})
    auto = not ctl.cfg.manual_tool_change
    for n in needed:
        info = ctl.state.tool_info(n)
        name = f" ({info['name']})" if info["name"] else ""
        if auto and not info["present"]:
            items.append((BLOCK, f"T{n}{name} magazinde değil (Takımlar → Magazin tablosu)"))
            continue
        need_min = report.tool_cut_s.get(n, 0.0) / 60.0
        left = ctl.state.tool_left_min(n)
        if left <= 0:
            items.append((WARN, f"T{n}{name}: frez ömrü dolmuş (kalan {left:.0f} dk)"))
        elif need_min * 1.1 > left:
            items.append((WARN, f"T{n}{name}: bu iş ~{need_min:.0f} dk, kalan ömür {left:.0f} dk"))
        else:
            items.append((OK, f"T{n}{name}: kalan ömür {left:.0f} dk (bu iş ~{need_min:.0f} dk)"))
    if not auto and needed:
        items.append((OK, f"Manuel değişim: {', '.join(f'T{n}' for n in needed)} elle takılacak"))
    return items


class PreflightDialog(QDialog):
    def __init__(self, title: str, items: list[tuple[str, str]], parent=None):
        super().__init__(parent)
        self.setWindowTitle("İş öncesi kontrol")
        self.setMinimumWidth(560)
        v = QVBoxLayout(self)
        head = QLabel(title)
        head.setStyleSheet("font-size:14pt; font-weight:800;")
        head.setWordWrap(True)
        v.addWidget(head)
        blocked = False
        for level, text in items:
            ic, color = ICON[level]
            row = QLabel(f"<span style='color:{color}; font-size:13pt; font-weight:900'>{ic}</span>"
                         f"&nbsp;&nbsp;{text}")
            row.setTextFormat(Qt.RichText)
            row.setWordWrap(True)
            v.addWidget(row)
            blocked |= level == BLOCK
        v.addSpacing(8)
        sub = QLabel("Operatör kontrolü:")
        sub.setProperty("role", "muted")
        v.addWidget(sub)
        self.checks = [QCheckBox(t) for t in OPERATOR_CHECKS]
        for c in self.checks:
            v.addWidget(c)
            c.toggled.connect(self._update)
        self.blocked = blocked
        btns = QHBoxLayout()
        btns.addStretch(1)
        self.cancel = QPushButton("Vazgeç")
        self.start = QPushButton("BAŞLAT")
        self.start.setProperty("role", "ok")
        self.start.setMinimumHeight(44)
        self.start.setMinimumWidth(160)
        btns.addWidget(self.cancel)
        btns.addWidget(self.start)
        v.addLayout(btns)
        self.note = QLabel("Kırmızı (✖) madde varsa iş başlatılamaz." if blocked else "")
        self.note.setStyleSheet("color:#ff4d4f;")
        v.addWidget(self.note)
        self.cancel.clicked.connect(self.reject)
        self.start.clicked.connect(self.accept)
        self._update()

    def _update(self) -> None:
        self.start.setEnabled(not self.blocked and all(c.isChecked() for c in self.checks))
