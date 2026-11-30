"""Koyu, dokunmatik dostu tema (PrimerMill 2 renk sistemi)."""

# Durum renkleri: her yerde ayni anlam (PrimerMill 2 TASARIM §5)
OK = "#22C55E"        # HAZIR
RUN = "#3B82F6"       # ÇALIŞIYOR
WARN = "#F59E0B"      # DURAKLATILDI / operatör bekleniyor
ERR = "#EF4444"       # ALARM / ACİL STOP
PREP = "#A78BFA"      # HAZIRLIK: home gerekli
OFF = "#6B7280"       # PASİF
ACCENT = RUN
GOLD = "#D4AF37"      # marka, seçili menü, sihirbaz adımı
BG = "#0F1115"
PANEL = "#171A21"
PANEL2 = "#1F242D"
LINE = "#2A2F39"
TEXT = "#E7E8EA"
MUTED = "#9AA0AA"

STATE_COLORS = {
    "Idle": OK, "Run": RUN, "Jog": RUN, "Home": RUN,
    "Hold": WARN, "Door": WARN, "Check": WARN, "Sleep": MUTED,
    "Alarm": ERR, "Unknown": MUTED, "Bağlantı yok": MUTED,
}

QSS = f"""
* {{ font-family: "Segoe UI", "Noto Sans", "DejaVu Sans", sans-serif; font-size: 10.5pt; color: {TEXT}; }}
QMainWindow, QWidget#root, QDialog {{ background: {BG}; }}
QGroupBox {{ background: {PANEL}; border: 1px solid #2A2F39; border-radius: 10px; margin-top: 14px; padding: 10px 8px 8px 8px; }}
QGroupBox::title {{ subcontrol-origin: margin; left: 12px; padding: 0 6px; color: {MUTED}; font-weight: 600; }}
QTabWidget::pane {{ border: 1px solid #2A2F39; border-radius: 8px; background: {PANEL}; top: -1px; }}
QTabBar::tab {{ background: {PANEL2}; padding: 9px 16px; margin-right: 2px; border-top-left-radius: 8px; border-top-right-radius: 8px; color: {MUTED}; }}
QTabBar::tab:selected {{ background: {PANEL}; color: {TEXT}; font-weight: 600; }}
QPushButton {{ background: {PANEL2}; border: 1px solid #323946; border-radius: 8px; padding: 8px 12px; min-height: 26px; }}
QPushButton:hover {{ background: #303744; border-color: {ACCENT}; }}
QPushButton:pressed {{ background: {ACCENT}; }}
QPushButton:disabled {{ color: #5b6372; background: #1f232a; border-color: #2a2f38; }}
QPushButton:checked {{ background: {ACCENT}; border-color: {ACCENT}; }}
QPushButton[role="primary"] {{ background: #1f6fd1; border-color: #2f9bff; font-weight: 600; }}
QPushButton[role="ok"] {{ background: #1e7d47; border-color: {OK}; font-weight: 600; }}
QPushButton[role="warn"] {{ background: #8a5d12; border-color: {WARN}; font-weight: 600; }}
QPushButton[role="danger"] {{ background: #a8262a; border-color: {ERR}; font-weight: 700; }}
QPushButton[role="jog"] {{ font-size: 13pt; font-weight: 700; min-width: 54px; min-height: 40px; }}
QLineEdit, QSpinBox, QDoubleSpinBox, QComboBox, QPlainTextEdit, QTextEdit, QTableWidget {{
    background: #0B0D11; border: 1px solid #323946; border-radius: 6px; padding: 4px 6px; selection-background-color: {ACCENT}; }}
QTableWidget {{ gridline-color: #2A2F39; }}
QHeaderView::section {{ background: {PANEL2}; color: {MUTED}; border: none; padding: 5px; }}
QHeaderView {{ background: {PANEL2}; }}
QTableView {{ background: #0B0D11; }}
QComboBox QAbstractItemView {{ background: #0B0D11; }}
QProgressBar {{ background: #0B0D11; border: 1px solid #323946; border-radius: 6px; text-align: center; height: 20px; }}
QProgressBar::chunk {{ background: {ACCENT}; border-radius: 5px; }}
QSlider::groove:horizontal {{ height: 6px; background: #0B0D11; border-radius: 3px; }}
QSlider::handle:horizontal {{ background: {ACCENT}; width: 18px; margin: -7px 0; border-radius: 9px; }}
QStatusBar {{ background: {PANEL}; color: {MUTED}; }}
QLabel[role="dro"] {{ font-family: "Consolas", "DejaVu Sans Mono", monospace; font-size: 20pt; font-weight: 700; color: #7fd1ff; }}
QLabel[role="dro_small"] {{ font-family: "Consolas", "DejaVu Sans Mono", monospace; font-size: 12pt; color: {MUTED}; }}
QLabel[role="axis"] {{ font-size: 16pt; font-weight: 800; color: {TEXT}; }}
QLabel[role="muted"] {{ color: {MUTED}; }}
QLabel[role="title"] {{ font-size: 13pt; font-weight: 700; }}
QScrollArea {{ border: none; background: transparent; }}
/* --- PrimerMill 2 kabugu --- */
QWidget#TopBar, QWidget#BottomBar {{ background: #0B0D11; }}
QWidget#NavBar {{ background: #0B0D11; border-right: 1px solid {LINE}; }}
QPushButton#NavBtn {{ background: transparent; border: none; border-left: 4px solid transparent; border-radius: 0;
    padding: 6px 2px; color: {MUTED}; font-size: 9.5pt; min-height: 54px; }}
QPushButton#NavBtn:hover {{ background: {PANEL}; }}
QPushButton#NavBtn:checked {{ background: {PANEL2}; color: {TEXT}; font-weight: 700; border-left: 4px solid {GOLD}; }}
QFrame#Card {{ background: {PANEL}; border: 1px solid {LINE}; border-radius: 12px; }}
QLabel#CardTitle {{ color: {MUTED}; font-size: 9.5pt; font-weight: 700; letter-spacing: 1px; }}
QLabel#Big {{ font-family: "Consolas", "DejaVu Sans Mono", monospace; font-weight: 700; }}
QPushButton#BigBtn {{ border-radius: 10px; font-size: 15pt; font-weight: 800; min-height: 62px; padding: 4px 8px; }}
QPushButton#Chip {{ background: {PANEL}; border: 1px solid {LINE}; border-radius: 16px; padding: 4px 14px; font-weight: 700; }}
QPushButton#Estop {{ background: qradialgradient(cx:0.5, cy:0.45, radius:0.6, fx:0.45, fy:0.35, stop:0 #f87171, stop:0.6 #dc2626, stop:1 #991b1b);
    border: 5px solid #facc15; border-radius: 37px; color: white; font-weight: 900; font-size: 11pt; min-width: 74px; max-width: 74px; min-height: 74px; max-height: 74px; }}
QPushButton#Estop:pressed {{ background: #7f1d1d; }}
QPushButton#SlotCard {{ background: {PANEL}; border: 2px solid {LINE}; border-radius: 12px; min-height: 150px; padding: 6px; }}
QPushButton#SlotCard:checked {{ border: 2px solid {GOLD}; background: #2A2414; }}
QScrollArea > QWidget > QWidget {{ background: {BG}; }}
QScrollBar:vertical {{ background: transparent; width: 12px; margin: 0; }}
QScrollBar:horizontal {{ background: transparent; height: 12px; margin: 0; }}
QScrollBar::handle:vertical {{ background: #3a4250; border-radius: 4px; min-height: 32px; margin: 2px; }}
QScrollBar::handle:horizontal {{ background: #3a4250; border-radius: 4px; min-width: 32px; margin: 2px; }}
QScrollBar::handle:hover {{ background: #4b5566; }}
QScrollBar::add-line, QScrollBar::sub-line {{ width: 0; height: 0; }}
QScrollBar::add-page, QScrollBar::sub-page {{ background: none; }}
QPushButton[role="primary"]:disabled, QPushButton[role="ok"]:disabled,
QPushButton[role="warn"]:disabled, QPushButton[role="danger"]:disabled {{
    color: #5b6372; background: #1f232a; border-color: #2a2f38; }}
QCheckBox, QRadioButton {{ spacing: 8px; }}
QCheckBox::indicator, QRadioButton::indicator {{ width: 16px; height: 16px; border: 1px solid #4a5262; background: #0B0D11; }}
QCheckBox::indicator {{ border-radius: 4px; }}
QRadioButton::indicator {{ border-radius: 9px; }}
QCheckBox::indicator:checked {{ background: {ACCENT}; border-color: {ACCENT}; }}
QRadioButton::indicator:checked {{ background: qradialgradient(cx:0.5, cy:0.5, radius:0.5, fx:0.5, fy:0.5,
    stop:0 #ffffff, stop:0.32 #ffffff, stop:0.42 {ACCENT}, stop:1 {ACCENT}); border-color: {ACCENT}; }}
QTableCornerButton::section {{ background: {PANEL2}; border: none; }}
QToolTip {{ background: {PANEL2}; color: {TEXT}; border: 1px solid #323946; padding: 6px; border-radius: 6px; }}
QMenu {{ background: {PANEL}; border: 1px solid #323946; }}
QMenu::item:selected {{ background: {ACCENT}; }}
QPushButton#StripBtn {{ padding: 4px 6px; font-size: 10pt; }}
"""


# grblHAL durum adlarinin Turkce karsiliklari (yalnizca gosterim)
STATE_TR = {
    "Idle": "Hazır", "Run": "Çalışıyor", "Jog": "Jog", "Home": "Home yapılıyor",
    "Hold": "Duraklatıldı", "Door": "Kapı açık", "Check": "Kontrol modu", "Sleep": "Uyku",
    "Alarm": "ALARM", "Unknown": "Bilinmiyor", "Tool": "Takım değişimi",
}


def state_text(state: str) -> str:
    key, _, sub = state.partition(":")
    name = STATE_TR.get(key, state)
    if key == "Hold" and sub == "1":
        name = "Duruyor…"
    elif key == "Alarm" and sub:
        name = f"ALARM {sub}"
    return name


def badge_style(state: str) -> str:
    key = state.split(":")[0]
    color = STATE_COLORS.get(key, MUTED)
    return (f"background:{color}; color:#0b0d10; border-radius:8px; padding:4px 12px;"
            f"font-weight:800; font-size:12pt;")
