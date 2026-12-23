"""Premium dark translucent design system matching WallWhisper's visual language."""

from __future__ import annotations

PALETTE = {
    "bg": "#090B10",
    "surface": "#11151D",
    "elevated": "#1B202B",
    "border": "#262D3D",
    "primary": "#6EE7F9",
    "secondary": "#8B5CF6",
    "success": "#34D399",
    "warning": "#FBBF24",
    "error": "#F87171",
    "text": "#F8FAFC",
    "muted": "#94A3B8",
}

DARK_QSS = f"""
QWidget {{
    background-color: {PALETTE["bg"]};
    color: {PALETTE["text"]};
    font-family: "SF Pro Display", "SF Pro Text", "Inter", ".AppleSystemUIFont", "Segoe UI", sans-serif;
    font-size: 13px;
}}

QMainWindow {{
    background-color: {PALETTE["bg"]};
}}

QFrame#Sidebar {{
    background-color: {PALETTE["surface"]};
    border-right: 1px solid {PALETTE["border"]};
}}

QFrame#HeaderBar {{
    background-color: rgba(17, 21, 29, 235);
    border-bottom: 1px solid {PALETTE["border"]};
}}

QFrame#Card {{
    background-color: {PALETTE["surface"]};
    border: 1px solid {PALETTE["border"]};
    border-radius: 14px;
}}

QFrame#ElevatedCard {{
    background-color: {PALETTE["elevated"]};
    border: 1px solid {PALETTE["border"]};
    border-radius: 12px;
}}

QLabel#Title {{
    font-size: 22px;
    font-weight: 700;
    color: {PALETTE["text"]};
    background: transparent;
}}

QLabel#SectionTitle {{
    font-size: 15px;
    font-weight: 600;
    color: {PALETTE["text"]};
    background: transparent;
}}

QLabel#Muted {{
    color: {PALETTE["muted"]};
    background: transparent;
}}

QLabel#Accent {{
    color: {PALETTE["primary"]};
    font-weight: 600;
    background: transparent;
}}

QLabel#Badge {{
    background-color: {PALETTE["elevated"]};
    border: 1px solid {PALETTE["border"]};
    border-radius: 10px;
    padding: 4px 10px;
    font-size: 11px;
    font-weight: 600;
    color: {PALETTE["text"]};
}}

QPushButton {{
    background-color: {PALETTE["elevated"]};
    color: {PALETTE["text"]};
    border: 1px solid {PALETTE["border"]};
    border-radius: 9px;
    padding: 7px 14px;
    font-weight: 500;
}}

QPushButton:hover {{
    border-color: {PALETTE["primary"]};
    background-color: #212836;
}}

QPushButton:pressed {{
    background-color: #283042;
}}

QPushButton#PrimaryButton {{
    background-color: {PALETTE["primary"]};
    color: #061018;
    border: none;
    font-weight: 700;
}}

QPushButton#PrimaryButton:hover {{
    background-color: #8CF0FF;
}}

QPushButton#SecondaryButton {{
    background-color: {PALETTE["secondary"]};
    color: #FFFFFF;
    border: none;
    font-weight: 600;
}}

QPushButton#DangerButton {{
    background-color: rgba(248, 113, 113, 0.16);
    color: {PALETTE["error"]};
    border: 1px solid {PALETTE["error"]};
    font-weight: 600;
}}

QPushButton#DangerButton:hover {{
    background-color: {PALETTE["error"]};
    color: #140808;
}}

QPushButton#NavButton {{
    background-color: transparent;
    border: none;
    border-radius: 9px;
    padding: 8px 12px;
    text-align: left;
    color: {PALETTE["muted"]};
    font-weight: 500;
}}

QPushButton#NavButton:hover {{
    background-color: {PALETTE["elevated"]};
    color: {PALETTE["text"]};
}}

QPushButton#NavButton:checked {{
    background-color: rgba(110, 231, 249, 0.13);
    color: {PALETTE["primary"]};
    border-left: 3px solid {PALETTE["primary"]};
    font-weight: 600;
}}

QComboBox, QLineEdit, QSpinBox, QDoubleSpinBox, QTextEdit, QPlainTextEdit {{
    background-color: {PALETTE["bg"]};
    border: 1px solid {PALETTE["border"]};
    border-radius: 8px;
    padding: 6px 10px;
    color: {PALETTE["text"]};
}}

QComboBox:focus, QLineEdit:focus, QTextEdit:focus {{
    border-color: {PALETTE["primary"]};
}}

QSlider::groove:horizontal {{
    height: 4px;
    background: {PALETTE["border"]};
    border-radius: 2px;
}}

QSlider::handle:horizontal {{
    width: 14px;
    height: 14px;
    margin: -5px 0;
    border-radius: 7px;
    background: {PALETTE["primary"]};
}}

QScrollArea {{
    border: none;
    background: transparent;
}}

QListWidget, QTableWidget {{
    background-color: {PALETTE["bg"]};
    border: 1px solid {PALETTE["border"]};
    border-radius: 10px;
    gridline-color: {PALETTE["border"]};
}}

QHeaderView::section {{
    background-color: {PALETTE["elevated"]};
    color: {PALETTE["muted"]};
    border: none;
    padding: 6px;
    font-weight: 600;
}}

QProgressBar {{
    background-color: {PALETTE["bg"]};
    border: 1px solid {PALETTE["border"]};
    border-radius: 6px;
    text-align: center;
    height: 14px;
}}

QProgressBar::chunk {{
    background-color: {PALETTE["primary"]};
    border-radius: 5px;
}}

QCheckBox {{
    spacing: 8px;
    background: transparent;
}}

QCheckBox::indicator {{
    width: 16px;
    height: 16px;
    border-radius: 4px;
    border: 1px solid {PALETTE["border"]};
    background-color: {PALETTE["bg"]};
}}

QCheckBox::indicator:checked {{
    background-color: {PALETTE["primary"]};
    border-color: {PALETTE["primary"]};
}}
"""
