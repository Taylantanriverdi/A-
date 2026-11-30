"""Koyu, dokunmatik dostu tema."""

ACCENT = "#2f9bff"
OK = "#2ecc71"
WARN = "#f5a623"
ERR = "#ff4d4f"
BG = "#15181d"
PANEL = "#1e2229"
PANEL2 = "#262b34"
TEXT = "#e6e9ef"
MUTED = "#8a93a3"

STATE_COLORS = {
    "Idle": OK, "Run": ACCENT, "Jog": ACCENT, "Home": ACCENT,
    "Hold": WARN, "Door": WARN, "Check": WARN, "Sleep": MUTED,
    "Alarm": ERR, "Unknown": MUTED, "Bağlantı yok": MUTED,
}

QSS = f"""
* {{ font-family: "Segoe UI", "Noto Sans", "DejaVu Sans", sans-serif; font-size: 10.5pt; color: {TEXT}; }}
QMainWindow, QWidget#root, QDialog {{ background: {BG}; }}
QGroupBox {{ background: {PANEL}; border: 1px solid #2c323c; border-radius: 10px; margin-top: 14px; padding: 10px 8px 8px 8px; }}
QGroupBox::title {{ subcontrol-origin: margin; left: 12px; padding: 0 6px; color: {MUTED}; font-weight: 600; }}
QTabWidget::pane {{ border: 1px solid #2c323c; border-radius: 8px; background: {PANEL}; top: -1px; }}
QTabBar::tab {{ background: {PANEL2}; padding: 9px 16px; margin-right: 2px; border-top-left-radius: 8px; border-top-right-radius: 8px; color: {MUTED}; }}
QTabBar::tab:selected {{ background: {PANEL}; color: {TEXT}; font-weight: 600; }}
QPushButton {{ background: {PANEL2}; border: 1px solid #353c48; border-radius: 8px; padding: 8px 12px; min-height: 26px; }}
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
    background: #11141a; border: 1px solid #353c48; border-radius: 6px; padding: 4px 6px; selection-background-color: {ACCENT}; }}
QTableWidget {{ gridline-color: #2c323c; }}
QHeaderView::section {{ background: {PANEL2}; color: {MUTED}; border: none; padding: 5px; }}
QHeaderView {{ background: {PANEL2}; }}
QTableView {{ background: #11141a; }}
QComboBox QAbstractItemView {{ background: #11141a; }}
QProgressBar {{ background: #11141a; border: 1px solid #353c48; border-radius: 6px; text-align: center; height: 20px; }}
QProgressBar::chunk {{ background: {ACCENT}; border-radius: 5px; }}
QSlider::groove:horizontal {{ height: 6px; background: #11141a; border-radius: 3px; }}
QSlider::handle:horizontal {{ background: {ACCENT}; width: 18px; margin: -7px 0; border-radius: 9px; }}
QStatusBar {{ background: {PANEL}; color: {MUTED}; }}
QLabel[role="dro"] {{ font-family: "Consolas", "DejaVu Sans Mono", monospace; font-size: 20pt; font-weight: 700; color: #7fd1ff; }}
QLabel[role="dro_small"] {{ font-family: "Consolas", "DejaVu Sans Mono", monospace; font-size: 12pt; color: {MUTED}; }}
QLabel[role="axis"] {{ font-size: 16pt; font-weight: 800; color: {TEXT}; }}
QLabel[role="muted"] {{ color: {MUTED}; }}
QLabel[role="title"] {{ font-size: 13pt; font-weight: 700; }}
QScrollArea {{ border: none; background: transparent; }}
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
QCheckBox::indicator, QRadioButton::indicator {{ width: 16px; height: 16px; border: 1px solid #4a5262; background: #11141a; }}
QCheckBox::indicator {{ border-radius: 4px; }}
QRadioButton::indicator {{ border-radius: 9px; }}
QCheckBox::indicator:checked {{ background: {ACCENT}; border-color: {ACCENT}; }}
QRadioButton::indicator:checked {{ background: qradialgradient(cx:0.5, cy:0.5, radius:0.5, fx:0.5, fy:0.5,
    stop:0 #ffffff, stop:0.32 #ffffff, stop:0.42 {ACCENT}, stop:1 {ACCENT}); border-color: {ACCENT}; }}
QTableCornerButton::section {{ background: {PANEL2}; border: none; }}
QToolTip {{ background: {PANEL2}; color: {TEXT}; border: 1px solid #353c48; padding: 6px; border-radius: 6px; }}
QMenu {{ background: {PANEL}; border: 1px solid #353c48; }}
QMenu::item:selected {{ background: {ACCENT}; }}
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
