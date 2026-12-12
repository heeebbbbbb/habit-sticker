import calendar
import datetime
import json
import math
import os
import sys
import uuid
from pathlib import Path

from PyQt6.QtCore import QPoint, QRectF, Qt, pyqtSignal
from PyQt6.QtGui import (
    QAction,
    QBrush,
    QColor,
    QFont,
    QIcon,
    QIntValidator,
    QPainter,
    QPainterPath,
    QPen,
    QPixmap,
)
from PyQt6.QtWidgets import (
    QApplication,
    QDialog,
    QFrame,
    QGraphicsDropShadowEffect,
    QGridLayout,
    QHBoxLayout,
    QInputDialog,
    QLabel,
    QLineEdit,
    QMenu,
    QMessageBox,
    QPushButton,
    QSystemTrayIcon,
    QVBoxLayout,
    QWidget,
)

DATA_PATH = Path.home() / ".habit_sticker_data.json"
APP_NAME = "HabitSticker"
MONTH_EN = [
    "", "JAN", "FEB", "MAR", "APR", "MAY", "JUN",
    "JUL", "AUG", "SEP", "OCT", "NOV", "DEC",
]

THEMES = {
    "blue": {
        "name": "经典蓝笔",
        "card_bg": "#FBFBF8",
        "border": "#DFDFD8",
        "ink": "#2A4B9B",
        "today_bg": "#EEF2FA",
        "header_bg": "#EBEDF0",
    },
    "green": {
        "name": "森林绿",
        "card_bg": "#F8FBF8",
        "border": "#D6E3D8",
        "ink": "#256F4B",
        "today_bg": "#EAF5EE",
        "header_bg": "#E7F0EA",
    },
    "red": {
        "name": "砖红手账",
        "card_bg": "#FCF9F8",
        "border": "#E6D8D5",
        "ink": "#B83B3B",
        "today_bg": "#FAEEEE",
        "header_bg": "#F2E9E8",
    },
    "amber": {
        "name": "暖黄便签",
        "card_bg": "#FDFBF2",
        "border": "#E6DFC5",
        "ink": "#B86B14",
        "today_bg": "#FBF2DC",
        "header_bg": "#F3ECD8",
    },
    "purple": {
        "name": "紫灰笔记",
        "card_bg": "#FAF9FC",
        "border": "#DFDBE8",
        "ink": "#66429C",
        "today_bg": "#F1EDF8",
        "header_bg": "#ECE9F3",
    },
}
THEME_ORDER = ["blue", "green", "red", "amber", "purple"]

MOODS = {
    1: {"label": "很棒", "color": "#269956", "bg": "#E6F7ED"},
    2: {"label": "还行", "color": "#3B82C4", "bg": "#EAF3FB"},
    3: {"label": "一般", "color": "#8492A6", "bg": "#EFF2F6"},
    4: {"label": "低落", "color": "#D9821E", "bg": "#FDF1E2"},
    5: {"label": "疲惫", "color": "#CC4444", "bg": "#FCEAEA"},
}


def set_windows_autostart(enable: bool) -> bool:
    if sys.platform != "win32":
        return False
    try:
        import winreg

        key_path = r"Software\Microsoft\Windows\CurrentVersion\Run"
        with winreg.OpenKey(
            winreg.HKEY_CURRENT_USER, key_path, 0, winreg.KEY_SET_VALUE
        ) as key:
            if enable:
                if getattr(sys, "frozen", False):
                    cmd = f'"{sys.executable}"'
                else:
                    cmd = f'"{sys.executable}" "{os.path.abspath(__file__)}"'
                winreg.SetValueEx(key, APP_NAME, 0, winreg.REG_SZ, cmd)
            else:
                try:
                    winreg.DeleteValue(key, APP_NAME)
                except FileNotFoundError:
                    pass
        return True
    except Exception:
        return False


def is_windows_autostart_enabled() -> bool:
    if sys.platform != "win32":
        return False
    try:
        import winreg

        key_path = r"Software\Microsoft\Windows\CurrentVersion\Run"
        with winreg.OpenKey(
            winreg.HKEY_CURRENT_USER, key_path, 0, winreg.KEY_READ
        ) as key:
            winreg.QueryValueEx(key, APP_NAME)
            return True
    except Exception:
        return False


def create_tray_icon() -> QIcon:
    pix = QPixmap(64, 64)
    pix.fill(Qt.GlobalColor.transparent)
    p = QPainter(pix)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    p.setBrush(QColor("#FBFBF8"))
    p.setPen(QPen(QColor("#C5C9D0"), 3))
    p.drawRoundedRect(4, 4, 56, 56, 12, 12)
    p.setBrush(Qt.BrushStyle.NoBrush)
    p.setPen(QPen(QColor("#2A4B9B"), 5.5, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
    p.drawEllipse(15, 15, 34, 34)
    p.end()
    return QIcon(pix)


def draw_mood_face(painter: QPainter, cx: float, cy: float, radius: float, mood: int):
    info = MOODS.get(mood)
    if not info:
        return
    color = QColor(info["color"])
    bg = QColor(info["bg"])

    painter.save()
    painter.setPen(QPen(color, 1.4))
    painter.setBrush(QBrush(bg))
    painter.drawEllipse(QRectF(cx - radius, cy - radius, radius * 2, radius * 2))

    # 眼睛
    eye_dx = radius * 0.36
    eye_dy = radius * 0.22
    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(QBrush(color))
    if mood == 5:
        # 疲惫：小横线眼睛
        painter.setPen(QPen(color, 1.3, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        painter.drawLine(
            int(cx - eye_dx - 1.5), int(cy - eye_dy), int(cx - eye_dx + 1.5), int(cy - eye_dy)
        )
        painter.drawLine(
            int(cx + eye_dx - 1.5), int(cy - eye_dy), int(cx + eye_dx + 1.5), int(cy - eye_dy)
        )
    else:
        r_eye = max(1.0, radius * 0.14)
        painter.drawEllipse(QRectF(cx - eye_dx - r_eye, cy - eye_dy - r_eye, r_eye * 2, r_eye * 2))
        painter.drawEllipse(QRectF(cx + eye_dx - r_eye, cy - eye_dy - r_eye, r_eye * 2, r_eye * 2))

    # 嘴巴
    painter.setBrush(Qt.BrushStyle.NoBrush)
    painter.setPen(QPen(color, 1.35, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
    if mood == 1:
        # 大笑
        rect = QRectF(cx - radius * 0.48, cy - radius * 0.28, radius * 0.96, radius * 0.85)
        painter.drawArc(rect, -20 * 16, -140 * 16)
    elif mood == 2:
        # 微笑
        rect = QRectF(cx - radius * 0.42, cy - radius * 0.18, radius * 0.84, radius * 0.65)
        painter.drawArc(rect, -28 * 16, -124 * 16)
    elif mood == 3:
        # 平静
        y_m = cy + radius * 0.30
        painter.drawLine(int(cx - radius * 0.34), int(y_m), int(cx + radius * 0.34), int(y_m))
    elif mood == 4:
        # 低落
        rect = QRectF(cx - radius * 0.40, cy + radius * 0.16, radius * 0.80, radius * 0.62)
        painter.drawArc(rect, 30 * 16, 120 * 16)
    elif mood == 5:
        # 疲惫/崩溃
        rect = QRectF(cx - radius * 0.44, cy + radius * 0.12, radius * 0.88, radius * 0.72)
        painter.drawArc(rect, 20 * 16, 140 * 16)

    painter.restore()


def draw_droplet(painter: QPainter, cx: float, top_y: float, height: float):
    painter.save()
    path = QPainterPath()
    w = height * 0.68
    bottom_y = top_y + height
    mid_y = top_y + height * 0.62
    path.moveTo(cx, top_y)
    path.cubicTo(cx + w * 0.58, mid_y - height * 0.12, cx + w * 0.56, bottom_y, cx, bottom_y)
    path.cubicTo(cx - w * 0.56, bottom_y, cx - w * 0.58, mid_y - height * 0.12, cx, top_y)
    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(QBrush(QColor("#2E86DE")))
    painter.drawPath(path)
    painter.restore()


def sleep_score_color(score: int) -> QColor:
    if score >= 85:
        return QColor("#1F7A4C")
    if score >= 70:
        return QColor("#2A4B9B")
    if score >= 55:
        return QColor("#C47600")
    return QColor("#C93B3B")


# ==================== 1. 习惯打卡格子 ====================
class HabitDayCell(QWidget):
    toggled = pyqtSignal(int)

    def __init__(
        self, day: int, year: int, month: int, checked: bool, is_today: bool, theme: dict
    ):
        super().__init__()
        self.day = day
        self.year = year
        self.month = month
        self.checked = checked
        self.is_today = is_today
        self.theme = theme
        self.hovered = False
        self.setFixedSize(38, 32)
        if self.day > 0:
            self.setCursor(Qt.CursorShape.PointingHandCursor)

    def enterEvent(self, event):
        if self.day > 0:
            self.hovered = True
            self.update()
        super().enterEvent(event)

    def leaveEvent(self, event):
        self.hovered = False
        self.update()
        super().leaveEvent(event)

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton and self.day > 0:
            self.checked = not self.checked
            self.update()
            self.toggled.emit(self.day)
            event.accept()
            return
        super().mousePressEvent(event)

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        w, h = self.width(), self.height()

        if self.is_today:
            painter.fillRect(0, 0, w, h, QColor(self.theme["today_bg"]))
        elif self.hovered:
            painter.fillRect(0, 0, w, h, QColor("#F4F5F7"))

        painter.setPen(QPen(QColor("#C5C9D0"), 1))
        painter.drawLine(w - 1, 0, w - 1, h - 1)
        painter.drawLine(0, h - 1, w - 1, h - 1)

        if self.day <= 0:
            return

        font = QFont("Microsoft YaHei UI", 10)
        font.setWeight(QFont.Weight.Bold if self.is_today else QFont.Weight.Normal)
        painter.setFont(font)
        painter.setPen(QColor("#1F2329"))
        painter.drawText(self.rect(), Qt.AlignmentFlag.AlignCenter, str(self.day))

        if self.checked:
            path = QPainterPath()
            seed = self.day * 1.73 + self.month * 2.91 + self.year * 0.13
            cx = w / 2.0 + math.sin(seed) * 0.8
            cy = h / 2.0 + math.cos(seed * 1.3) * 0.7
            rx = 12.6 + math.sin(seed * 2.1) * 0.7
            ry = 11.4 + math.cos(seed * 1.9) * 0.7

            steps = 36
            start_angle = -0.45 + (seed % 0.6)
            end_angle = start_angle + 2 * math.pi + 0.35

            for i in range(steps + 1):
                t = i / steps
                ang = start_angle + t * (end_angle - start_angle)
                wobble = (
                    1.0
                    + 0.045 * math.sin(ang * 3 + seed)
                    + 0.03 * math.cos(ang * 2 - seed)
                )
                tail_offset = 0.06 * max(0.0, t - 0.85) / 0.15
                x = cx + (rx * (wobble + tail_offset)) * math.cos(ang)
                y = cy + (ry * (wobble - tail_offset * 0.5)) * math.sin(ang)
                if i == 0:
                    path.moveTo(x, y)
                else:
                    path.lineTo(x, y)

            pen = QPen(
                QColor(self.theme["ink"]),
                2.0,
                Qt.PenStyle.SolidLine,
                Qt.PenCapStyle.RoundCap,
                Qt.PenJoinStyle.RoundJoin,
            )
            painter.setPen(pen)
            painter.drawPath(path)


# ==================== 2. 日常状态格子 + 编辑弹窗 ====================
class StatusDayCell(QWidget):
    clicked = pyqtSignal(int, QPoint)

    def __init__(self, day: int, record: dict, is_today: bool, theme: dict):
        super().__init__()
        self.day = day
        self.record = record or {}
        self.is_today = is_today
        self.theme = theme
        self.hovered = False
        self.setFixedSize(48, 48)
        if self.day > 0:
            self.setCursor(Qt.CursorShape.PointingHandCursor)

    def set_record(self, record: dict):
        self.record = record or {}
        self.update()

    def enterEvent(self, event):
        if self.day > 0:
            self.hovered = True
            self.update()
        super().enterEvent(event)

    def leaveEvent(self, event):
        self.hovered = False
        self.update()
        super().leaveEvent(event)

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton and self.day > 0:
            self.clicked.emit(self.day, event.globalPosition().toPoint())
            event.accept()
            return
        super().mousePressEvent(event)

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        w, h = self.width(), self.height()

        if self.is_today:
            painter.fillRect(0, 0, w, h, QColor(self.theme["today_bg"]))
        elif self.hovered:
            painter.fillRect(0, 0, w, h, QColor("#F4F5F7"))

        painter.setPen(QPen(QColor("#C5C9D0"), 1))
        painter.drawLine(w - 1, 0, w - 1, h - 1)
        painter.drawLine(0, h - 1, w - 1, h - 1)

        if self.day <= 0:
            return

        # 左上角：日期数字
        font = QFont("Microsoft YaHei UI", 8)
        font.setWeight(QFont.Weight.Bold if self.is_today else QFont.Weight.Normal)
        painter.setFont(font)
        painter.setPen(QColor("#2B3038") if self.is_today else QColor("#555B65"))
        painter.drawText(QRectF(4, 2, 18, 15), Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter, str(self.day))

        rest = bool(self.record.get("rest", False))
        shower = bool(self.record.get("shower", False))
        mood = self.record.get("mood")
        sleep = self.record.get("sleep")

        # 右上角：休息日标签「休」
        if rest:
            badge_rect = QRectF(w - 17, 3, 14, 13)
            painter.setPen(QPen(QColor("#E3A342"), 0.9))
            painter.setBrush(QBrush(QColor("#FDE9C9")))
            painter.drawRoundedRect(badge_rect, 3, 3)
            bfont = QFont("Microsoft YaHei UI", 7)
            bfont.setWeight(QFont.Weight.Bold)
            painter.setFont(bfont)
            painter.setPen(QColor("#A35800"))
            painter.drawText(badge_rect, Qt.AlignmentFlag.AlignCenter, "休")

        # 右上角：洗澡日水滴
        if shower:
            drop_x = (w - 23.0) if rest else (w - 9.5)
            draw_droplet(painter, drop_x, 4.0, 11.0)

        # 左下角：手绘心情表情
        if mood in MOODS:
            draw_mood_face(painter, 12.5, h - 13.5, 7.2, mood)

        # 右下角：睡眠得分
        if isinstance(sleep, int):
            sfont = QFont("Microsoft YaHei UI", 9)
            sfont.setWeight(QFont.Weight.Bold)
            painter.setFont(sfont)
            painter.setPen(sleep_score_color(sleep))
            painter.drawText(
                QRectF(21, h - 22, w - 25, 19),
                Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter,
                str(sleep),
            )


class StatusEditorDialog(QDialog):
    def __init__(self, year: int, month: int, day: int, record: dict, anchor_pos: QPoint, parent=None):
        super().__init__(parent)
        self.setWindowFlags(
            Qt.WindowType.Dialog
            | Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)

        self.result_record = dict(record or {})
        self.selected_mood = self.result_record.get("mood")
        self.mood_buttons = {}

        outer = QVBoxLayout(self)
        outer.setContentsMargins(10, 10, 10, 10)

        card = QFrame()
        card.setObjectName("EditorCard")
        card.setStyleSheet(
            """
            #EditorCard {
                background-color: #FFFFFF;
                border: 1px solid #D5D9E0;
                border-radius: 10px;
            }
            QLabel {
                color: #1F2329;
                font-family: "Microsoft YaHei UI", sans-serif;
            }
            QPushButton.ToggleBtn {
                background: #F4F5F7;
                border: 1px solid #D9DDE4;
                border-radius: 6px;
                padding: 5px 10px;
                font-size: 12px;
                color: #3B4048;
            }
            QPushButton.ToggleBtn:hover {
                background: #ECEEF2;
            }
            QPushButton.QuickBtn {
                background: #F4F5F7;
                border: 1px solid #DDE1E8;
                border-radius: 5px;
                padding: 3px 7px;
                font-size: 11px;
                color: #3B4048;
            }
            QPushButton.QuickBtn:hover {
                background: #E7ECF5;
                border-color: #9BB3E0;
            }
            QLineEdit {
                border: 1px solid #CFD5DF;
                border-radius: 6px;
                padding: 4px 8px;
                font-size: 12px;
                background: #FFFFFF;
                color: #1F2329;
            }
            """
        )
        shadow = QGraphicsDropShadowEffect(self)
        shadow.setBlurRadius(18)
        shadow.setOffset(0, 4)
        shadow.setColor(QColor(0, 0, 0, 65))
        card.setGraphicsEffect(shadow)
        outer.addWidget(card)

        layout = QVBoxLayout(card)
        layout.setContentsMargins(14, 12, 14, 12)
        layout.setSpacing(10)

        # 标题
        title = QLabel(f"{year}年{month}月{day}日 · 状态记录")
        title.setStyleSheet("font-size: 13px; font-weight: bold;")
        layout.addWidget(title)

        # 休息日 & 洗澡日
        toggle_row = QHBoxLayout()
        toggle_row.setSpacing(8)

        self.rest_btn = QPushButton("休  休息日")
        self.rest_btn.setCheckable(True)
        self.rest_btn.setChecked(bool(self.result_record.get("rest", False)))
        self.rest_btn.toggled.connect(self.refresh_toggle_styles)

        self.shower_btn = QPushButton("💧 洗澡日")
        self.shower_btn.setCheckable(True)
        self.shower_btn.setChecked(bool(self.result_record.get("shower", False)))
        self.shower_btn.toggled.connect(self.refresh_toggle_styles)

        toggle_row.addWidget(self.rest_btn)
        toggle_row.addWidget(self.shower_btn)
        layout.addLayout(toggle_row)
        self.refresh_toggle_styles()

        # 心情选择
        mood_label = QLabel("今日心情（再点一次取消）：")
        mood_label.setStyleSheet("font-size: 11px; color: #5C626B;")
        layout.addWidget(mood_label)

        mood_row = QHBoxLayout()
        mood_row.setSpacing(5)
        for m_id, info in MOODS.items():
            btn = QPushButton(info["label"])
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            btn.clicked.connect(lambda _=False, mid=m_id: self.on_mood_clicked(mid))
            self.mood_buttons[m_id] = btn
            mood_row.addWidget(btn)
        layout.addLayout(mood_row)
        self.refresh_mood_styles()

        # 睡眠得分
        sleep_label = QLabel("睡眠得分（0 ~ 100）：")
        sleep_label.setStyleSheet("font-size: 11px; color: #5C626B;")
        layout.addWidget(sleep_label)

        sleep_row = QHBoxLayout()
        sleep_row.setSpacing(6)
        self.sleep_input = QLineEdit()
        self.sleep_input.setValidator(QIntValidator(0, 100, self))
        self.sleep_input.setPlaceholderText("输入分数，留空不记")
        if isinstance(self.result_record.get("sleep"), int):
            self.sleep_input.setText(str(self.result_record["sleep"]))
        sleep_row.addWidget(self.sleep_input)

        clear_sleep_btn = QPushButton("清空")
        clear_sleep_btn.setProperty("class", "QuickBtn")
        clear_sleep_btn.setStyleSheet(
            "QPushButton { background: #F4F5F7; border: 1px solid #DDE1E8; border-radius: 5px; padding: 4px 8px; font-size: 11px; }"
            "QPushButton:hover { background: #E9ECEF; }"
        )
        clear_sleep_btn.clicked.connect(lambda: self.sleep_input.clear())
        sleep_row.addWidget(clear_sleep_btn)
        layout.addLayout(sleep_row)

        # 快捷分数按钮
        quick_row = QHBoxLayout()
        quick_row.setSpacing(5)
        for score in (60, 70, 80, 85, 90, 95):
            qbtn = QPushButton(str(score))
            qbtn.setStyleSheet(clear_sleep_btn.styleSheet())
            qbtn.clicked.connect(lambda _=False, s=score: self.sleep_input.setText(str(s)))
            quick_row.addWidget(qbtn)
        layout.addLayout(quick_row)

        # 底部确定/取消
        footer = QHBoxLayout()
        footer.addStretch()

        cancel_btn = QPushButton("取消")
        cancel_btn.setStyleSheet(
            "QPushButton { background: #F4F5F7; border: 1px solid #D9DDE4; border-radius: 6px; padding: 5px 14px; font-size: 12px; color: #4A5058; }"
            "QPushButton:hover { background: #E9ECEF; }"
        )
        cancel_btn.clicked.connect(self.reject)

        save_btn = QPushButton("保存")
        save_btn.setStyleSheet(
            "QPushButton { background: #2A4B9B; border: none; border-radius: 6px; padding: 5px 16px; font-size: 12px; font-weight: bold; color: #FFFFFF; }"
            "QPushButton:hover { background: #203C80; }"
        )
        save_btn.clicked.connect(self.on_save)

        footer.addWidget(cancel_btn)
        footer.addWidget(save_btn)
        layout.addLayout(footer)

        self.adjustSize()
        self.place_near(anchor_pos)

    def place_near(self, pos: QPoint):
        screen = QApplication.primaryScreen().availableGeometry()
        x = pos.x() + 10
        y = pos.y() + 10
        if x + self.width() > screen.right():
            x = pos.x() - self.width() - 10
        if y + self.height() > screen.bottom():
            y = screen.bottom() - self.height() - 8
        x = max(screen.left() + 6, x)
        y = max(screen.top() + 6, y)
        self.move(x, y)

    def refresh_toggle_styles(self):
        if self.rest_btn.isChecked():
            self.rest_btn.setStyleSheet(
                "QPushButton { background: #FDE9C9; border: 1.5px solid #E3A342; border-radius: 6px; padding: 5px 10px; font-size: 12px; font-weight: bold; color: #9A5300; }"
            )
        else:
            self.rest_btn.setStyleSheet(
                "QPushButton { background: #F4F5F7; border: 1px solid #D9DDE4; border-radius: 6px; padding: 5px 10px; font-size: 12px; color: #4B5058; }"
            )

        if self.shower_btn.isChecked():
            self.shower_btn.setStyleSheet(
                "QPushButton { background: #E3F0FC; border: 1.5px solid #3B82F6; border-radius: 6px; padding: 5px 10px; font-size: 12px; font-weight: bold; color: #1D5BB8; }"
            )
        else:
            self.shower_btn.setStyleSheet(
                "QPushButton { background: #F4F5F7; border: 1px solid #D9DDE4; border-radius: 6px; padding: 5px 10px; font-size: 12px; color: #4B5058; }"
            )

    def on_mood_clicked(self, m_id: int):
        self.selected_mood = None if self.selected_mood == m_id else m_id
        self.refresh_mood_styles()

    def refresh_mood_styles(self):
        for m_id, btn in self.mood_buttons.items():
            info = MOODS[m_id]
            if self.selected_mood == m_id:
                btn.setStyleSheet(
                    f"QPushButton {{ background: {info['bg']}; border: 1.5px solid {info['color']}; border-radius: 6px; padding: 5px 8px; font-size: 11px; font-weight: bold; color: {info['color']}; }}"
                )
            else:
                btn.setStyleSheet(
                    "QPushButton { background: #F4F5F7; border: 1px solid #D9DDE4; border-radius: 6px; padding: 5px 8px; font-size: 11px; color: #525862; }"
                )

    def on_save(self):
        rec = {}
        if self.rest_btn.isChecked():
            rec["rest"] = True
        if self.shower_btn.isChecked():
            rec["shower"] = True
        if self.selected_mood in MOODS:
            rec["mood"] = self.selected_mood
        txt = self.sleep_input.text().strip()
        if txt != "":
            rec["sleep"] = max(0, min(100, int(txt)))
        self.result_record = rec
        self.accept()


# ==================== 3. 贴纸公共基类 ====================
class BaseStickerWindow(QWidget):
    def __init__(self, manager, cfg: dict):
        super().__init__()
        self.manager = manager
        self.cfg = cfg
        today = datetime.date.today()
        self.view_year = today.year
        self.view_month = today.month
        self._dragging = False
        self._drag_offset = QPoint()

        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setup_base_ui()

    def theme(self) -> dict:
        return THEMES.get(self.cfg.get("theme", "blue"), THEMES["blue"])

    def month_key(self) -> str:
        return f"{self.view_year:04d}-{self.view_month:02d}"

    def setup_base_ui(self):
        outer = QVBoxLayout(self)
        outer.setContentsMargins(12, 12, 12, 12)

        self.card = QFrame()
        self.card.setObjectName("Card")
        shadow = QGraphicsDropShadowEffect(self)
        shadow.setBlurRadius(20)
        shadow.setOffset(0, 5)
        shadow.setColor(QColor(0, 0, 0, 55))
        self.card.setGraphicsEffect(shadow)
        outer.addWidget(self.card)

        self.card_layout = QVBoxLayout(self.card)
        self.card_layout.setContentsMargins(15, 13, 15, 13)
        self.card_layout.setSpacing(8)

        # 顶部栏
        top_row = QHBoxLayout()
        top_row.setSpacing(3)

        self.title_label = QLabel()
        self.title_label.setStyleSheet("font-size: 14px; font-weight: bold;")
        top_row.addWidget(self.title_label)
        top_row.addStretch()

        nav_style = (
            "QPushButton { background: transparent; border: none; color: #8C929C; font-size: 14px; padding: 0 5px; }"
            "QPushButton:hover { color: #1F2329; background: #EAECE9; border-radius: 4px; }"
        )

        prev_btn = QPushButton("‹")
        prev_btn.setStyleSheet(nav_style)
        prev_btn.setToolTip("上个月")
        prev_btn.clicked.connect(lambda: self.change_month(-1))

        next_btn = QPushButton("›")
        next_btn.setStyleSheet(nav_style)
        next_btn.setToolTip("下个月")
        next_btn.clicked.connect(lambda: self.change_month(1))

        add_btn = QPushButton("＋")
        add_btn.setStyleSheet(nav_style)
        add_btn.setToolTip("新建习惯贴纸 / 打开状态贴纸")
        add_btn.clicked.connect(self.open_add_menu)

        menu_btn = QPushButton("⋯")
        menu_btn.setStyleSheet(nav_style)
        menu_btn.setToolTip("贴纸设置菜单")
        menu_btn.clicked.connect(self.open_context_menu_from_btn)

        top_row.addWidget(prev_btn)
        top_row.addWidget(next_btn)
        top_row.addWidget(add_btn)
        top_row.addWidget(menu_btn)
        self.card_layout.addLayout(top_row)

    def apply_theme_style(self):
        t = self.theme()
        self.card.setStyleSheet(
            f"""
            #Card {{
                background-color: {t['card_bg']};
                border: 1px solid {t['border']};
                border-radius: 12px;
            }}
            QLabel {{
                color: #1F2329;
                font-family: "Microsoft YaHei UI", "Microsoft YaHei", sans-serif;
            }}
            QLineEdit {{
                background: transparent;
                border: none;
                border-bottom: 1.5px solid #4A4F59;
                color: {t['ink']};
                font-family: "Microsoft YaHei UI", "Microsoft YaHei", sans-serif;
                font-size: 14px;
                font-weight: bold;
                padding: 0 2px 2px 2px;
            }}
            """
        )

    def apply_window_mode(self, initial: bool = False):
        pos = self.pos()
        flags = Qt.WindowType.FramelessWindowHint | Qt.WindowType.Tool
        if self.cfg.get("always_on_top", True):
            flags |= Qt.WindowType.WindowStaysOnTopHint
        else:
            flags |= Qt.WindowType.WindowStaysOnBottomHint
        self.setWindowFlags(flags)
        if not initial:
            self.move(pos)
        self.show()

    def restore_position(self, default_offset: int = 0):
        pos = self.cfg.get("pos")
        screen = QApplication.primaryScreen().availableGeometry()
        self.adjustSize()
        if isinstance(pos, list) and len(pos) == 2:
            x = max(screen.left() - 10, min(pos[0], screen.right() - 80))
            y = max(screen.top() - 10, min(pos[1], screen.bottom() - 80))
            self.move(x, y)
        else:
            x = screen.right() - self.width() - 14 - default_offset
            y = screen.top() + 28 + (default_offset // 4)
            self.move(max(screen.left() + 10, x), min(screen.bottom() - self.height(), y))

    def change_month(self, delta: int):
        m = self.view_month + delta
        y = self.view_year
        if m < 1:
            m = 12
            y -= 1
        elif m > 12:
            m = 1
            y += 1
        self.view_year, self.view_month = y, m
        self.render_calendar()

    def go_today(self):
        today = datetime.date.today()
        self.view_year, self.view_month = today.year, today.month
        self.render_calendar()

    def render_calendar(self):
        raise NotImplementedError

    def open_add_menu(self):
        menu = QMenu(self)
        act_habit = QAction("＋ 新建「习惯打卡」贴纸", self)
        act_habit.triggered.connect(self.manager.create_habit_sticker)
        menu.addAction(act_habit)

        act_status = QAction("＋ 打开「日常状态」贴纸（休/洗/心情/睡眠）", self)
        act_status.triggered.connect(self.manager.open_or_create_status_sticker)
        menu.addAction(act_status)

        btn = self.sender()
        if isinstance(btn, QPushButton):
            menu.exec(btn.mapToGlobal(QPoint(0, btn.height())))

    def open_context_menu_from_btn(self):
        btn = self.sender()
        if isinstance(btn, QPushButton):
            self.show_context_menu(btn.mapToGlobal(QPoint(0, btn.height())))

    def contextMenuEvent(self, event):
        self.show_context_menu(event.globalPos())

    def add_extra_menu_actions(self, menu: QMenu):
        pass

    def show_context_menu(self, global_pos: QPoint):
        menu = QMenu(self)

        act_new_habit = QAction("＋ 新建习惯贴纸", self)
        act_new_habit.triggered.connect(self.manager.create_habit_sticker)
        menu.addAction(act_new_habit)

        act_status = QAction("打开/定位「日常状态贴纸」", self)
        act_status.triggered.connect(self.manager.open_or_create_status_sticker)
        menu.addAction(act_status)

        menu.addSeparator()

        # 配色子菜单
        theme_menu = menu.addMenu("切换贴纸配色")
        current_theme = self.cfg.get("theme", "blue")
        for key in THEME_ORDER:
            act = QAction(THEMES[key]["name"], self, checkable=True)
            act.setChecked(key == current_theme)
            act.triggered.connect(lambda _=False, k=key: self.set_theme(k))
            theme_menu.addAction(act)

        self.add_extra_menu_actions(menu)

        today_act = QAction("回到当前月份", self)
        today_act.triggered.connect(self.go_today)
        menu.addAction(today_act)

        menu.addSeparator()

        top_act = QAction("窗口悬浮置顶（取消则贴在桌面底层）", self, checkable=True)
        top_act.setChecked(self.cfg.get("always_on_top", True))
        top_act.triggered.connect(self.toggle_always_on_top)
        menu.addAction(top_act)

        lock_act = QAction("锁定贴纸位置（防误拖）", self, checkable=True)
        lock_act.setChecked(self.cfg.get("locked", False))
        lock_act.triggered.connect(self.toggle_lock)
        menu.addAction(lock_act)

        if sys.platform == "win32":
            auto_act = QAction("开机自动启动", self, checkable=True)
            auto_act.setChecked(is_windows_autostart_enabled())
            auto_act.triggered.connect(set_windows_autostart)
            menu.addAction(auto_act)

        menu.addSeparator()

        del_act = QAction("删除这张贴纸", self)
        del_act.triggered.connect(lambda: self.manager.delete_sticker(self.cfg["id"]))
        menu.addAction(del_act)

        quit_act = QAction("退出全部贴纸", self)
        quit_act.triggered.connect(self.manager.quit_all)
        menu.addAction(quit_act)

        menu.exec(global_pos)

    def set_theme(self, theme_key: str):
        self.cfg["theme"] = theme_key
        self.manager.save_data()
        self.apply_theme_style()
        self.render_calendar()

    def toggle_always_on_top(self, checked: bool):
        self.cfg["always_on_top"] = checked
        self.manager.save_data()
        self.apply_window_mode()

    def toggle_lock(self, checked: bool):
        self.cfg["locked"] = checked
        self.manager.save_data()

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton and not self.cfg.get("locked", False):
            self._dragging = True
            self._drag_offset = event.globalPosition().toPoint() - self.frameGeometry().topLeft()
            event.accept()
            return
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event):
        if self._dragging:
            target = event.globalPosition().toPoint() - self._drag_offset
            screen = (self.screen() or QApplication.primaryScreen()).availableGeometry()
            margin = 10
            snap = 24

            if abs((target.x() + margin) - screen.left()) < snap:
                target.setX(screen.left() - margin)
            elif abs((target.x() + self.width() - margin) - screen.right()) < snap:
                target.setX(screen.right() - self.width() + margin)

            if abs((target.y() + margin) - screen.top()) < snap:
                target.setY(screen.top() - margin)
            elif abs((target.y() + self.height() - margin) - screen.bottom()) < snap:
                target.setY(screen.bottom() - self.height() + margin)

            self.move(target)
            event.accept()
            return
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event):
        if self._dragging:
            self._dragging = False
            self.cfg["pos"] = [self.x(), self.y()]
            self.manager.save_data()
            event.accept()
            return
        super().mouseReleaseEvent(event)


# ==================== 4. 习惯打卡贴纸 ====================
class HabitStickerWindow(BaseStickerWindow):
    def __init__(self, manager, cfg: dict, default_offset: int = 0):
        super().__init__(manager, cfg)
        self.build_body()
        self.apply_theme_style()
        self.render_calendar()
        self.apply_window_mode(initial=True)
        self.restore_position(default_offset=default_offset)

    def build_body(self):
        habit_row = QHBoxLayout()
        habit_row.setSpacing(6)
        prefix = QLabel("HABIT / 习惯：")
        prefix.setStyleSheet("font-size: 12px; font-weight: bold;")
        self.habit_input = QLineEdit(self.cfg.get("habit", "运动 30 min"))
        self.habit_input.textChanged.connect(self.on_habit_changed)
        habit_row.addWidget(prefix)
        habit_row.addWidget(self.habit_input)
        self.card_layout.addLayout(habit_row)

        rule_label = QLabel("点击日期画圈打卡 ○   点右上角 ＋ 可多开")
        rule_label.setStyleSheet("font-size: 11px; color: #636973;")
        self.card_layout.addWidget(rule_label)

        self.grid_frame = QFrame()
        self.grid_frame.setStyleSheet(
            "QFrame { border-top: 1px solid #C5C9D0; border-left: 1px solid #C5C9D0; background: #FFFFFF; }"
        )
        self.grid_layout = QGridLayout(self.grid_frame)
        self.grid_layout.setContentsMargins(0, 0, 0, 0)
        self.grid_layout.setSpacing(0)
        self.card_layout.addWidget(self.grid_frame, alignment=Qt.AlignmentFlag.AlignCenter)

        self.stats_label = QLabel()
        self.stats_label.setStyleSheet("font-size: 12px; font-weight: bold; margin-top: 2px;")
        self.card_layout.addWidget(self.stats_label)

        self.motto_label = QLabel(self.cfg.get("motto", "KEEP GOING! 每天进步一点点"))
        self.motto_label.setStyleSheet("font-size: 11px; color: #555A64;")
        self.card_layout.addWidget(self.motto_label)

    def on_habit_changed(self, text: str):
        self.cfg["habit"] = text
        self.manager.save_data()

    def render_calendar(self):
        self.title_label.setText(
            f"{self.view_month}月 习惯打卡 · {MONTH_EN[self.view_month]} {self.view_year}"
        )
        while self.grid_layout.count():
            item = self.grid_layout.takeAt(0)
            w = item.widget()
            if w:
                w.deleteLater()

        t = self.theme()
        weekdays = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
        for col, name in enumerate(weekdays):
            lbl = QLabel(name)
            lbl.setFixedSize(38, 25)
            lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
            lbl.setStyleSheet(
                f"""
                QLabel {{
                    background-color: {t['header_bg']};
                    color: #2B2F36;
                    font-size: 11px;
                    font-weight: bold;
                    border-right: 1px solid #C5C9D0;
                    border-bottom: 1px solid #C5C9D0;
                }}
                """
            )
            self.grid_layout.addWidget(lbl, 0, col)

        records = self.cfg.setdefault("records", {})
        checked_days = set(records.get(self.month_key(), []))
        today = datetime.date.today()
        weeks = calendar.monthcalendar(self.view_year, self.view_month)

        for row_idx, week in enumerate(weeks, start=1):
            for col_idx, day in enumerate(week):
                is_today = (
                    day > 0
                    and self.view_year == today.year
                    and self.view_month == today.month
                    and day == today.day
                )
                cell = HabitDayCell(
                    day=day,
                    year=self.view_year,
                    month=self.view_month,
                    checked=(day in checked_days),
                    is_today=is_today,
                    theme=t,
                )
                cell.toggled.connect(self.on_day_toggled)
                self.grid_layout.addWidget(cell, row_idx, col_idx)

        self.update_stats()
        self.adjustSize()

    def on_day_toggled(self, day: int):
        records = self.cfg.setdefault("records", {})
        key = self.month_key()
        days = set(records.get(key, []))
        if day in days:
            days.remove(day)
        else:
            days.add(day)
        records[key] = sorted(days)
        self.manager.save_data()
        self.update_stats()

    def update_stats(self):
        count = len(self.cfg.get("records", {}).get(self.month_key(), []))
        goal = self.cfg.get("goal", 25)
        self.stats_label.setText(f"目标：{goal} 天  |  已打卡：{count} 天")

    def add_extra_menu_actions(self, menu: QMenu):
        goal_act = QAction("修改月度目标天数...", self)
        goal_act.triggered.connect(self.edit_goal)
        menu.addAction(goal_act)

        motto_act = QAction("修改底部鼓励语...", self)
        motto_act.triggered.connect(self.edit_motto)
        menu.addAction(motto_act)

    def edit_goal(self):
        val, ok = QInputDialog.getInt(
            self, "月度目标", "本月计划打卡天数：", self.cfg.get("goal", 25), 1, 31
        )
        if ok:
            self.cfg["goal"] = val
            self.manager.save_data()
            self.update_stats()

    def edit_motto(self):
        text, ok = QInputDialog.getText(
            self, "底部鼓励语", "输入想展示的话：", text=self.cfg.get("motto", "")
        )
        if ok:
            self.cfg["motto"] = text.strip()
            self.motto_label.setText(self.cfg["motto"])
            self.manager.save_data()


# ==================== 5. 日常状态贴纸（休/洗/心情/睡眠） ====================
class DailyStatusStickerWindow(BaseStickerWindow):
    def __init__(self, manager, cfg: dict, default_offset: int = 0):
        super().__init__(manager, cfg)
        self.day_cells = {}
        self.build_body()
        self.apply_theme_style()
        self.render_calendar()
        self.apply_window_mode(initial=True)
        self.restore_position(default_offset=default_offset)

    def build_body(self):
        sub_label = QLabel("点击日期记录： [休] 休息日 · 💧 洗澡日 · 心情 · 睡眠分")
        sub_label.setStyleSheet("font-size: 11px; color: #5C626B;")
        self.card_layout.addWidget(sub_label)

        self.grid_frame = QFrame()
        self.grid_frame.setStyleSheet(
            "QFrame { border-top: 1px solid #C5C9D0; border-left: 1px solid #C5C9D0; background: #FFFFFF; }"
        )
        self.grid_layout = QGridLayout(self.grid_frame)
        self.grid_layout.setContentsMargins(0, 0, 0, 0)
        self.grid_layout.setSpacing(0)
        self.card_layout.addWidget(self.grid_frame, alignment=Qt.AlignmentFlag.AlignCenter)

        self.stats_label = QLabel()
        self.stats_label.setStyleSheet("font-size: 12px; font-weight: bold; margin-top: 2px;")
        self.card_layout.addWidget(self.stats_label)

        self.mood_summary_label = QLabel()
        self.mood_summary_label.setStyleSheet("font-size: 11px; color: #555A64;")
        self.card_layout.addWidget(self.mood_summary_label)

    def render_calendar(self):
        self.title_label.setText(
            f"{self.view_month}月 日常状态 · {MONTH_EN[self.view_month]} {self.view_year}"
        )
        while self.grid_layout.count():
            item = self.grid_layout.takeAt(0)
            w = item.widget()
            if w:
                w.deleteLater()
        self.day_cells.clear()

        t = self.theme()
        weekdays = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
        for col, name in enumerate(weekdays):
            lbl = QLabel(name)
            lbl.setFixedSize(48, 25)
            lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
            lbl.setStyleSheet(
                f"""
                QLabel {{
                    background-color: {t['header_bg']};
                    color: #2B2F36;
                    font-size: 11px;
                    font-weight: bold;
                    border-right: 1px solid #C5C9D0;
                    border-bottom: 1px solid #C5C9D0;
                }}
                """
            )
            self.grid_layout.addWidget(lbl, 0, col)

        month_records = self.cfg.setdefault("records", {}).get(self.month_key(), {})
        today = datetime.date.today()
        weeks = calendar.monthcalendar(self.view_year, self.view_month)

        for row_idx, week in enumerate(weeks, start=1):
            for col_idx, day in enumerate(week):
                is_today = (
                    day > 0
                    and self.view_year == today.year
                    and self.view_month == today.month
                    and day == today.day
                )
                rec = month_records.get(str(day), {}) if day > 0 else {}
                cell = StatusDayCell(day=day, record=rec, is_today=is_today, theme=t)
                cell.clicked.connect(self.on_cell_clicked)
                self.grid_layout.addWidget(cell, row_idx, col_idx)
                if day > 0:
                    self.day_cells[day] = cell

        self.update_stats()
        self.adjustSize()

    def on_cell_clicked(self, day: int, global_pos: QPoint):
        records = self.cfg.setdefault("records", {})
        month_records = records.setdefault(self.month_key(), {})
        current = month_records.get(str(day), {})

        dlg = StatusEditorDialog(self.view_year, self.view_month, day, current, global_pos, self)
        if dlg.exec() == QDialog.DialogCode.Accepted:
            new_rec = dlg.result_record
            if new_rec:
                month_records[str(day)] = new_rec
            else:
                month_records.pop(str(day), None)
            self.manager.save_data()
            if day in self.day_cells:
                self.day_cells[day].set_record(new_rec)
            self.update_stats()

    def update_stats(self):
        month_records = self.cfg.get("records", {}).get(self.month_key(), {})
        rest_days = sum(1 for r in month_records.values() if r.get("rest"))
        shower_days = sum(1 for r in month_records.values() if r.get("shower"))
        sleeps = [r["sleep"] for r in month_records.values() if isinstance(r.get("sleep"), int)]
        avg_sleep = f"{sum(sleeps) / len(sleeps):.1f} 分" if sleeps else "--"

        self.stats_label.setText(
            f"休息：{rest_days} 天  |  洗澡：{shower_days} 天  |  均睡：{avg_sleep}"
        )

        mood_counts = {m: 0 for m in MOODS}
        for r in month_records.values():
            m = r.get("mood")
            if m in mood_counts:
                mood_counts[m] += 1
        parts = [f"{MOODS[m]['label']} {c}" for m, c in mood_counts.items() if c > 0]
        self.mood_summary_label.setText(
            "心情分布：" + (" · ".join(parts) if parts else "点击任意日期开始记录")
        )


# ==================== 6. 多贴纸总控 & 系统托盘 ====================
class StickerManager:
    def __init__(self, app: QApplication):
        self.app = app
        self.windows = {}
        self.data = self.load_data()
        self.tray = None
        self.setup_tray()
        self.spawn_all_windows()

    def default_data(self) -> dict:
        return {
            "version": 2,
            "stickers": [
                {
                    "id": str(uuid.uuid4())[:8],
                    "type": "habit",
                    "habit": "运动 30 min",
                    "goal": 25,
                    "motto": "KEEP GOING! 每天进步一点点",
                    "theme": "blue",
                    "always_on_top": True,
                    "locked": False,
                    "pos": None,
                    "records": {},
                },
                {
                    "id": str(uuid.uuid4())[:8],
                    "type": "status",
                    "theme": "amber",
                    "always_on_top": True,
                    "locked": False,
                    "pos": None,
                    "records": {},
                },
            ],
        }

    def load_data(self) -> dict:
        if DATA_PATH.exists():
            try:
                loaded = json.loads(DATA_PATH.read_text(encoding="utf-8"))
                # 已是新版多贴纸格式
                if isinstance(loaded, dict) and isinstance(loaded.get("stickers"), list):
                    if loaded["stickers"]:
                        return loaded
                # 兼容旧版单贴纸数据，自动迁移
                if isinstance(loaded, dict) and "habit" in loaded:
                    migrated = self.default_data()
                    migrated["stickers"][0].update(
                        {
                            "habit": loaded.get("habit", "运动 30 min"),
                            "goal": loaded.get("goal", 25),
                            "motto": loaded.get("motto", "KEEP GOING! 每天进步一点点"),
                            "always_on_top": loaded.get("always_on_top", True),
                            "locked": loaded.get("locked", False),
                            "pos": loaded.get("pos"),
                            "records": loaded.get("records", {}),
                        }
                    )
                    return migrated
            except Exception:
                pass
        return self.default_data()

    def save_data(self):
        try:
            DATA_PATH.write_text(
                json.dumps(self.data, ensure_ascii=False, indent=2),
                encoding="utf-8",
            )
        except Exception:
            pass

    def setup_tray(self):
        if not QSystemTrayIcon.isSystemTrayAvailable():
            return
        self.tray = QSystemTrayIcon(create_tray_icon(), self.app)
        self.tray.setToolTip("桌面打卡贴纸（左键唤出全部 / 右键管理）")

        menu = QMenu()
        act_show = QAction("显示/置前全部贴纸", menu)
        act_show.triggered.connect(self.raise_all_windows)
        menu.addAction(act_show)

        act_new = QAction("＋ 新建习惯打卡贴纸", menu)
        act_new.triggered.connect(self.create_habit_sticker)
        menu.addAction(act_new)

        act_status = QAction("打开「日常状态贴纸」", menu)
        act_status.triggered.connect(self.open_or_create_status_sticker)
        menu.addAction(act_status)

        if sys.platform == "win32":
            menu.addSeparator()
            act_auto = QAction("开机自动启动", menu, checkable=True)
            act_auto.setChecked(is_windows_autostart_enabled())
            act_auto.triggered.connect(set_windows_autostart)
            menu.addAction(act_auto)

        menu.addSeparator()
        act_quit = QAction("退出全部贴纸", menu)
        act_quit.triggered.connect(self.quit_all)
        menu.addAction(act_quit)

        self.tray.setContextMenu(menu)
        self.tray.activated.connect(self.on_tray_activated)
        self.tray.show()

    def on_tray_activated(self, reason):
        if reason in (
            QSystemTrayIcon.ActivationReason.Trigger,
            QSystemTrayIcon.ActivationReason.DoubleClick,
        ):
            self.raise_all_windows()

    def raise_all_windows(self):
        for win in self.windows.values():
            win.show()
            win.raise_()
            win.activateWindow()

    def spawn_all_windows(self):
        offset = 0
        for cfg in self.data["stickers"]:
            self.spawn_window(cfg, default_offset=offset)
            offset += 330

    def spawn_window(self, cfg: dict, default_offset: int = 0):
        sid = cfg["id"]
        if sid in self.windows:
            self.windows[sid].show()
            self.windows[sid].raise_()
            return
        if cfg.get("type") == "status":
            win = DailyStatusStickerWindow(self, cfg, default_offset=default_offset)
        else:
            win = HabitStickerWindow(self, cfg, default_offset=default_offset)
        self.windows[sid] = win

    def create_habit_sticker(self):
        used_themes = [s.get("theme") for s in self.data["stickers"] if s.get("type") == "habit"]
        next_theme = THEME_ORDER[len(used_themes) % len(THEME_ORDER)]
        for t in THEME_ORDER:
            if t not in used_themes:
                next_theme = t
                break

        cfg = {
            "id": str(uuid.uuid4())[:8],
            "type": "habit",
            "habit": f"新习惯 {len(used_themes) + 1}",
            "goal": 20,
            "motto": "KEEP GOING! 每天进步一点点",
            "theme": next_theme,
            "always_on_top": True,
            "locked": False,
            "pos": None,
            "records": {},
        }
        self.data["stickers"].append(cfg)
        self.save_data()
        self.spawn_window(cfg, default_offset=len(self.windows) * 60)

    def open_or_create_status_sticker(self):
        for cfg in self.data["stickers"]:
            if cfg.get("type") == "status":
                win = self.windows.get(cfg["id"])
                if win:
                    win.show()
                    win.raise_()
                    win.activateWindow()
                else:
                    self.spawn_window(cfg)
                return

        cfg = {
            "id": str(uuid.uuid4())[:8],
            "type": "status",
            "theme": "amber",
            "always_on_top": True,
            "locked": False,
            "pos": None,
            "records": {},
        }
        self.data["stickers"].append(cfg)
        self.save_data()
        self.spawn_window(cfg, default_offset=330)

    def delete_sticker(self, sticker_id: str):
        if len(self.data["stickers"]) <= 1:
            QMessageBox.information(
                None, "提示", "这是最后一张贴纸了；如果不想显示，请选择「退出全部贴纸」。"
            )
            return
        reply = QMessageBox.question(
            None,
            "删除贴纸",
            "确定要删除这张贴纸及其打卡记录吗？",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if reply != QMessageBox.StandardButton.Yes:
            return
        self.data["stickers"] = [s for s in self.data["stickers"] if s["id"] != sticker_id]
        self.save_data()
        win = self.windows.pop(sticker_id, None)
        if win:
            win.close()
            win.deleteLater()

    def quit_all(self):
        self.save_data()
        if self.tray:
            self.tray.hide()
        self.app.quit()


if __name__ == "__main__":
    app = QApplication(sys.argv)
    app.setQuitOnLastWindowClosed(False)
    manager = StickerManager(app)
    sys.exit(app.exec())
