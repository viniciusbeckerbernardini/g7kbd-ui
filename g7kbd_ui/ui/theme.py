# SPDX-License-Identifier: AGPL-3.0-or-later
"""KDE Plasma / Hardware Dark theme stylesheet, color tokens, and crisp vector SVG icons."""

from __future__ import annotations

from PyQt6.QtCore import QByteArray, Qt
from PyQt6.QtGui import QColor, QIcon, QPainter, QPalette, QPixmap
from PyQt6.QtSvg import QSvgRenderer
from PyQt6.QtWidgets import QApplication

# Color tokens inspired by KDE Breeze Dark + modern hardware configurators
BG_WINDOW = "#11141B"
BG_SIDEBAR = "#151922"
BG_CARD = "#1A202C"
BG_CARD_ALT = "#202736"
BG_INPUT = "#131821"
BORDER_SUBTLE = "#2B3446"
BORDER_FOCUS = "#3DAEE9"
ACCENT_PRIMARY = "#3DAEE9"
ACCENT_HOVER = "#56BDF2"
ACCENT_MUTED = "#1E3A4C"
TEXT_PRIMARY = "#ECF1F8"
TEXT_SECONDARY = "#9AA6B8"
TEXT_MUTED = "#6D7A8E"
STATUS_OK = "#2ECC71"
STATUS_WARN = "#F39C12"
STATUS_ERR = "#E74C3C"

APP_STYLESHEET = f"""
QMainWindow, QDialog {{
    background-color: {BG_WINDOW};
    color: {TEXT_PRIMARY};
}}

QWidget {{
    color: {TEXT_PRIMARY};
    font-size: 13px;
}}

QFrame#Sidebar {{
    background-color: {BG_SIDEBAR};
    border-right: 1px solid {BORDER_SUBTLE};
}}

QFrame#Card {{
    background-color: {BG_CARD};
    border: 1px solid {BORDER_SUBTLE};
    border-radius: 12px;
}}

QFrame#SubCard {{
    background-color: {BG_CARD_ALT};
    border: 1px solid {BORDER_SUBTLE};
    border-radius: 10px;
}}

QFrame#BannerConnected {{
    background-color: #142B22;
    border: 1px solid #256346;
    border-radius: 10px;
}}

QFrame#BannerWarning {{
    background-color: #2E2312;
    border: 1px solid #8A611C;
    border-radius: 10px;
}}

QFrame#BannerError {{
    background-color: #2E1619;
    border: 1px solid #8C2D35;
    border-radius: 10px;
}}

QLabel#PageTitle {{
    font-size: 20px;
    font-weight: 700;
    color: {TEXT_PRIMARY};
}}

QLabel#PageSubtitle {{
    font-size: 13px;
    color: {TEXT_SECONDARY};
}}

QLabel#CardTitle {{
    font-size: 14px;
    font-weight: 600;
    color: {TEXT_PRIMARY};
}}

QLabel#MutedLabel {{
    color: {TEXT_SECONDARY};
    font-size: 12px;
}}

QLabel#MetricValue {{
    font-size: 16px;
    font-weight: 700;
    color: {TEXT_PRIMARY};
}}

QLabel#CodePill {{
    background-color: {BG_INPUT};
    border: 1px solid {BORDER_SUBTLE};
    border-radius: 6px;
    padding: 5px 9px;
    font-family: "JetBrains Mono", "Fira Code", "DejaVu Sans Mono", monospace;
    font-size: 12px;
    color: #7FD4FF;
}}

QPushButton {{
    background-color: {BG_CARD_ALT};
    border: 1px solid {BORDER_SUBTLE};
    border-radius: 8px;
    padding: 7px 16px;
    color: {TEXT_PRIMARY};
    font-weight: 600;
}}

QPushButton:hover {{
    background-color: #283246;
    border-color: #3E4C66;
}}

QPushButton:pressed {{
    background-color: #1B2230;
}}

QPushButton:disabled {{
    background-color: #161B24;
    color: {TEXT_MUTED};
    border-color: #222936;
}}

QPushButton#PrimaryButton {{
    background-color: {ACCENT_PRIMARY};
    border: 1px solid {ACCENT_PRIMARY};
    color: #081018;
    font-weight: 600;
}}

QPushButton#PrimaryButton:hover {{
    background-color: {ACCENT_HOVER};
    border-color: {ACCENT_HOVER};
}}

QPushButton#PrimaryButton:disabled {{
    background-color: #224457;
    border-color: #224457;
    color: #6B8A9C;
}}

QPushButton#DangerButton {{
    background-color: #3A1B20;
    border: 1px solid #8A303B;
    color: #FFB8C0;
    font-weight: 600;
}}

QPushButton#DangerButton:hover {{
    background-color: #52232B;
    border-color: #B83E4D;
}}

QPushButton#NavButton {{
    background-color: transparent;
    border: 1px solid transparent;
    border-radius: 9px;
    padding: 9px 12px;
    text-align: left;
    color: {TEXT_SECONDARY};
    font-weight: 600;
}}

QPushButton#NavButton:hover {{
    background-color: #1E2533;
    color: {TEXT_PRIMARY};
}}

QPushButton#NavButton:checked {{
    background-color: {ACCENT_MUTED};
    border: 1px solid #2D6B8E;
    color: #7FD4FF;
    font-weight: 600;
}}

QPushButton#ZonePill {{
    background-color: {BG_INPUT};
    border: 1px solid {BORDER_SUBTLE};
    border-radius: 7px;
    padding: 6px 14px;
    font-size: 12px;
    color: {TEXT_SECONDARY};
    font-weight: 600;
}}

QPushButton#ZonePill:hover {{
    border-color: #465675;
    color: {TEXT_PRIMARY};
}}

QPushButton#ZonePill:checked {{
    background-color: {ACCENT_MUTED};
    border: 1px solid {ACCENT_PRIMARY};
    color: #8BE0FF;
    font-weight: 600;
}}

QLineEdit, QSpinBox, QComboBox, QPlainTextEdit, QTextEdit {{
    background-color: {BG_INPUT};
    border: 1px solid {BORDER_SUBTLE};
    border-radius: 7px;
    padding: 6px 9px;
    color: {TEXT_PRIMARY};
    selection-background-color: {ACCENT_PRIMARY};
    selection-color: #081018;
}}

QLineEdit:focus, QSpinBox:focus, QComboBox:focus, QPlainTextEdit:focus {{
    border-color: {BORDER_FOCUS};
}}

QComboBox::drop-down {{
    border: none;
    width: 24px;
}}

QComboBox QAbstractItemView {{
    background-color: {BG_CARD};
    border: 1px solid {BORDER_SUBTLE};
    selection-background-color: {ACCENT_MUTED};
    selection-color: {TEXT_PRIMARY};
}}

QSlider::groove:horizontal {{
    height: 6px;
    background: #252E3F;
    border-radius: 3px;
}}

QSlider::sub-page:horizontal {{
    background: {ACCENT_PRIMARY};
    border-radius: 3px;
}}

QSlider::handle:horizontal {{
    background: #ECF1F8;
    border: 2px solid {ACCENT_PRIMARY};
    width: 14px;
    height: 14px;
    margin: -5px 0;
    border-radius: 8px;
}}

QSlider::handle:horizontal:hover {{
    background: #FFFFFF;
    border-color: {ACCENT_HOVER};
}}

QCheckBox {{
    spacing: 8px;
    color: {TEXT_PRIMARY};
}}

QCheckBox::indicator {{
    width: 17px;
    height: 17px;
    border-radius: 4px;
    border: 1px solid #3B475E;
    background: {BG_INPUT};
}}

QCheckBox::indicator:checked {{
    background-color: {ACCENT_PRIMARY};
    border-color: {ACCENT_PRIMARY};
}}

QScrollArea {{
    border: none;
    background: transparent;
}}

QScrollBar:vertical {{
    background: transparent;
    width: 9px;
    margin: 2px;
}}

QScrollBar::handle:vertical {{
    background: #2C364A;
    border-radius: 4px;
    min-height: 24px;
}}

QScrollBar::handle:vertical:hover {{
    background: #3D4B66;
}}

QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{
    height: 0px;
}}

QProgressBar {{
    background-color: {BG_INPUT};
    border: 1px solid {BORDER_SUBTLE};
    border-radius: 6px;
    text-align: center;
    height: 16px;
    font-size: 11px;
}}

QProgressBar::chunk {{
    background-color: {ACCENT_PRIMARY};
    border-radius: 5px;
}}

QTabWidget::pane {{
    border: 1px solid {BORDER_SUBTLE};
    border-radius: 10px;
    background: {BG_CARD};
}}

QTabBar::tab {{
    background: {BG_SIDEBAR};
    border: 1px solid {BORDER_SUBTLE};
    padding: 7px 14px;
    margin-right: 4px;
    border-top-left-radius: 7px;
    border-top-right-radius: 7px;
    color: {TEXT_SECONDARY};
}}

QTabBar::tab:selected {{
    background: {BG_CARD};
    color: #7FD4FF;
    border-bottom-color: {BG_CARD};
    font-weight: 600;
}}
"""


SVG_PATHS: dict[str, str] = {
    "dashboard": '<rect x="3" y="3" width="7" height="7" rx="1.5"/><rect x="14" y="3" width="7" height="7" rx="1.5"/><rect x="3" y="14" width="7" height="7" rx="1.5"/><rect x="14" y="14" width="7" height="7" rx="1.5"/>',
    "keyboard": '<rect x="2" y="5" width="20" height="14" rx="2.5"/><line x1="6" y1="9" x2="8" y2="9"/><line x1="11" y1="9" x2="13" y2="9"/><line x1="16" y1="9" x2="18" y2="9"/><line x1="6" y1="12" x2="18" y2="12"/><line x1="8" y1="15" x2="16" y2="15"/>',
    "chain": '<path d="M10 13a5 5 0 0 0 7.54.54l3-3a5 5 0 0 0-7.07-7.07l-1.72 1.71"/><path d="M14 11a5 5 0 0 0-7.54-.54l-3 3a5 5 0 0 0 7.07 7.07l1.71-1.71"/>',
    "brightness": '<circle cx="12" cy="12" r="4"/><line x1="12" y1="2" x2="12" y2="4"/><line x1="12" y1="20" x2="12" y2="22"/><line x1="4.93" y1="4.93" x2="6.34" y2="6.34"/><line x1="17.66" y1="17.66" x2="19.07" y2="19.07"/><line x1="2" y1="12" x2="4" y2="12"/><line x1="20" y1="12" x2="22" y2="12"/><line x1="4.93" y1="19.07" x2="6.34" y2="17.66"/><line x1="17.66" y1="6.34" x2="19.07" y2="4.93"/>',
    "presets": '<path d="M19 21l-7-5-7 5V5a2 2 0 0 1 2-2h10a2 2 0 0 1 2 2z"/>',
    "persistence": '<path d="M19 21H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h11l5 5v11a2 2 0 0 1-2 2z"/><polyline points="17 21 17 13 7 13 7 21"/><polyline points="7 3 7 8 15 8"/>',
    "services": '<circle cx="12" cy="12" r="3"/><path d="M19.4 15a1.65 1.65 0 0 0 .33 1.82l.06.06a2 2 0 0 1-2.83 2.83l-.06-.06a1.65 1.65 0 0 0-1.82-.33 1.65 1.65 0 0 0-1 1.51V21a2 2 0 0 1-4 0v-.09A1.65 1.65 0 0 0 9 19.4a1.65 1.65 0 0 0-1.82.33l-.06.06a2 2 0 0 1-2.83-2.83l.06-.06a1.65 1.65 0 0 0 .33-1.82 1.65 1.65 0 0 0-1.51-1H3a2 2 0 0 1 0-4h.09A1.65 1.65 0 0 0 4.6 9a1.65 1.65 0 0 0-.33-1.82l-.06-.06a2 2 0 0 1 2.83-2.83l.06.06a1.65 1.65 0 0 0 1.82.33H9a1.65 1.65 0 0 0 1-1.51V3a2 2 0 0 1 4 0v.09a1.65 1.65 0 0 0 1 1.51 1.65 1.65 0 0 0 1.82-.33l.06-.06a2 2 0 0 1 2.83 2.83l-.06.06a1.65 1.65 0 0 0-.33 1.82V9a1.65 1.65 0 0 0 1.51 1H21a2 2 0 0 1 0 4h-.09a1.65 1.65 0 0 0-1.51 1z"/>',
    "diagnostics": '<polyline points="4 17 10 11 4 5"/><line x1="12" y1="19" x2="20" y2="19"/>',
    "power": '<path d="M18.36 6.64a9 9 0 1 1-12.73 0"/><line x1="12" y1="2" x2="12" y2="12"/>',
    "refresh": '<polyline points="23 4 23 10 17 10"/><path d="M20.49 15a9 9 0 1 1-2.12-9.36L23 10"/>',
    "bolt": '<polygon points="13 2 3 14 12 14 11 22 21 10 12 10 13 2"/>',
}


def make_svg_icon(name: str, color: str = "#9AA6B8", size: int = 20) -> QIcon:
    inner = SVG_PATHS.get(name, SVG_PATHS["keyboard"])
    svg = (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{size}" height="{size}" '
        f'viewBox="0 0 24 24" fill="none" stroke="{color}" stroke-width="2" '
        f'stroke-linecap="round" stroke-linejoin="round">{inner}</svg>'
    )
    renderer = QSvgRenderer(QByteArray(svg.encode("utf-8")))
    pixmap = QPixmap(size, size)
    pixmap.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pixmap)
    renderer.render(painter)
    painter.end()
    return QIcon(pixmap)


def apply_dark_hardware_theme(app: QApplication) -> None:
    app.setStyle("Fusion")
    pal = QPalette()
    pal.setColor(QPalette.ColorRole.Window, QColor(BG_WINDOW))
    pal.setColor(QPalette.ColorRole.WindowText, QColor(TEXT_PRIMARY))
    pal.setColor(QPalette.ColorRole.Base, QColor(BG_INPUT))
    pal.setColor(QPalette.ColorRole.AlternateBase, QColor(BG_CARD))
    pal.setColor(QPalette.ColorRole.Text, QColor(TEXT_PRIMARY))
    pal.setColor(QPalette.ColorRole.Button, QColor(BG_CARD_ALT))
    pal.setColor(QPalette.ColorRole.ButtonText, QColor(TEXT_PRIMARY))
    pal.setColor(QPalette.ColorRole.Highlight, QColor(ACCENT_PRIMARY))
    pal.setColor(QPalette.ColorRole.HighlightedText, QColor("#081018"))
    app.setPalette(pal)
    app.setStyleSheet(APP_STYLESHEET)
