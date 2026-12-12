import calendar
import datetime
import json
import math
import os
import sys
from pathlib import Path

from PyQt6.QtCore import Qt, QPoint, pyqtSignal
from PyQt6.QtGui import QAction, QColor, QFont, QPainter, QPainterPath, QPen
from PyQt6.QtWidgets import (
    QApplication,
    QFrame,
    QGraphicsDropShadowEffect,
    QGridLayout,
    QHBoxLayout,
    QInputDialog,
    QLabel,
    QLineEdit,
    QMenu,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

DATA_PATH = Path.home() / ".habit_sticker_data.json"
APP_NAME = "HabitSticker"
MONTH_EN = [
    "", "JAN", "FEB", "MAR", "APR", "MAY", "JUN",
    "JUL", "AUG", "SEP", "OCT", "NOV", "DEC",
]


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


class DayCell(QWidget):
    toggled = pyqtSignal(int)

    def __init__(self, day: int, year: int, month: int, checked: bool, is_today: bool):
        super().__init__()
        self.day = day
        self.year = year
        self.month = month
        self.checked = checked
        self.is_today = is_today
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

        # 背景底色（今天 / 悬停）
        if self.is_today:
            painter.fillRect(0, 0, w, h, QColor("#EEF2FA"))
        elif self.hovered:
            painter.fillRect(0, 0, w, h, QColor("#F4F5F7"))

        # 右侧和底部细网格线
        grid_pen = QPen(QColor("#C5C9D0"), 1)
        painter.setPen(grid_pen)
        painter.drawLine(w - 1, 0, w - 1, h - 1)
        painter.drawLine(0, h - 1, w - 1, h - 1)

        if self.day <= 0:
            return

        # 日期数字
        font = QFont("Microsoft YaHei UI", 10)
        font.setWeight(QFont.Weight.Bold if self.is_today else QFont.Weight.Normal)
        painter.setFont(font)
        painter.setPen(QColor("#1F2329"))
        painter.drawText(self.rect(), Qt.AlignmentFlag.AlignCenter, str(self.day))

        # 蓝笔手绘圆圈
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
                wobble = 1.0 + 0.045 * math.sin(ang * 3 + seed) + 0.03 * math.cos(ang * 2 - seed)
                # 结尾稍微收笔错开一点，更有手写感
                tail_offset = 0.06 * max(0.0, t - 0.85) / 0.15
                x = cx + (rx * (wobble + tail_offset)) * math.cos(ang)
                y = cy + (ry * (wobble - tail_offset * 0.5)) * math.sin(ang)
                if i == 0:
                    path.moveTo(x, y)
                else:
                    path.lineTo(x, y)

            pen = QPen(
                QColor("#2A4B9B"),
                2.0,
                Qt.PenStyle.SolidLine,
                Qt.PenCapStyle.RoundCap,
                Qt.PenJoinStyle.RoundJoin,
            )
            painter.setPen(pen)
            painter.drawPath(path)


class HabitSticker(QWidget):
    def __init__(self):
        super().__init__()
        self.data = self.load_data()
        today = datetime.date.today()
        self.view_year = today.year
        self.view_month = today.month

        self._dragging = False
        self._drag_offset = QPoint()

        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.init_ui()
        self.apply_window_mode(initial=True)
        self.restore_position()
        self.render_calendar()

    def load_data(self) -> dict:
        default = {
            "habit": "运动 30 min",
            "goal": 25,
            "motto": "KEEP GOING! 每天进步一点点",
            "always_on_top": True,
            "locked": False,
            "pos": None,
            "records": {},
        }
        if DATA_PATH.exists():
            try:
                loaded = json.loads(DATA_PATH.read_text(encoding="utf-8"))
                default.update(loaded)
            except Exception:
                pass
        return default

    def save_data(self):
        try:
            DATA_PATH.write_text(
                json.dumps(self.data, ensure_ascii=False, indent=2),
                encoding="utf-8",
            )
        except Exception:
            pass

    def init_ui(self):
        outer = QVBoxLayout(self)
        outer.setContentsMargins(12, 12, 12, 12)

        self.card = QFrame()
        self.card.setObjectName("Card")
        self.card.setStyleSheet(
            """
            #Card {
                background-color: #FBFBF8;
                border: 1px solid #DFDFD8;
                border-radius: 12px;
            }
            QLabel {
                color: #1F2329;
                font-family: "Microsoft YaHei UI", "Microsoft YaHei", sans-serif;
            }
            QPushButton.NavBtn {
                background: transparent;
                border: none;
                color: #8C929C;
                font-size: 13px;
                padding: 2px 5px;
                border-radius: 4px;
            }
            QPushButton.NavBtn:hover {
                background: #ECEEEB;
                color: #1F2329;
            }
            QLineEdit {
                background: transparent;
                border: none;
                border-bottom: 1.5px solid #4A4F59;
                color: #2A4B9B;
                font-family: "Microsoft YaHei UI", "Microsoft YaHei", sans-serif;
                font-size: 14px;
                font-weight: bold;
                padding: 0 2px 2px 2px;
            }
            """
        )

        shadow = QGraphicsDropShadowEffect(self)
        shadow.setBlurRadius(20)
        shadow.setOffset(0, 5)
        shadow.setColor(QColor(0, 0, 0, 55))
        self.card.setGraphicsEffect(shadow)
        outer.addWidget(self.card)

        layout = QVBoxLayout(self.card)
        layout.setContentsMargins(16, 14, 16, 14)
        layout.setSpacing(8)

        # 顶部标题栏 + 切月/关闭按钮
        top_row = QHBoxLayout()
        top_row.setSpacing(4)

        self.title_label = QLabel()
        self.title_label.setStyleSheet("font-size: 15px; font-weight: bold;")
        top_row.addWidget(self.title_label)
        top_row.addStretch()

        prev_btn = QPushButton("‹")
        prev_btn.setProperty("class", "NavBtn")
        prev_btn.setStyleSheet(
            "QPushButton { background: transparent; border: none; color: #8C929C; font-size: 15px; padding: 0 5px; }"
            "QPushButton:hover { color: #1F2329; background: #ECEEEB; border-radius: 4px; }"
        )
        prev_btn.setToolTip("上个月")
        prev_btn.clicked.connect(lambda: self.change_month(-1))

        next_btn = QPushButton("›")
        next_btn.setStyleSheet(prev_btn.styleSheet())
        next_btn.setToolTip("下个月")
        next_btn.clicked.connect(lambda: self.change_month(1))

        close_btn = QPushButton("×")
        close_btn.setStyleSheet(prev_btn.styleSheet())
        close_btn.setToolTip("关闭（右键贴纸可打开更多设置）")
        close_btn.clicked.connect(self.close)

        top_row.addWidget(prev_btn)
        top_row.addWidget(next_btn)
        top_row.addWidget(close_btn)
        layout.addLayout(top_row)

        # 习惯输入框
        habit_row = QHBoxLayout()
        habit_row.setSpacing(6)
        habit_prefix = QLabel("HABIT / 习惯：")
        habit_prefix.setStyleSheet("font-size: 12px; font-weight: bold;")
        self.habit_input = QLineEdit(self.data["habit"])
        self.habit_input.textChanged.connect(self.on_habit_changed)
        habit_row.addWidget(habit_prefix)
        habit_row.addWidget(self.habit_input)
        layout.addLayout(habit_row)

        # 打卡规则说明
        rule_label = QLabel("打卡规则：点击日期画圈 ○   (右键设置)")
        rule_label.setStyleSheet("font-size: 11px; color: #5C626B;")
        layout.addWidget(rule_label)

        # 日历表格容器
        self.grid_frame = QFrame()
        self.grid_frame.setStyleSheet(
            "QFrame { border-top: 1px solid #C5C9D0; border-left: 1px solid #C5C9D0; background: #FFFFFF; }"
        )
        self.grid_layout = QGridLayout(self.grid_frame)
        self.grid_layout.setContentsMargins(0, 0, 0, 0)
        self.grid_layout.setSpacing(0)
        layout.addWidget(self.grid_frame, alignment=Qt.AlignmentFlag.AlignCenter)

        # 底部统计与鼓励语
        self.stats_label = QLabel()
        self.stats_label.setStyleSheet("font-size: 12px; font-weight: bold; margin-top: 2px;")
        layout.addWidget(self.stats_label)

        self.motto_label = QLabel(self.data["motto"])
        self.motto_label.setStyleSheet("font-size: 11px; color: #555A64;")
        layout.addWidget(self.motto_label)

    def month_key(self) -> str:
        return f"{self.view_year:04d}-{self.view_month:02d}"

    def on_habit_changed(self, text: str):
        self.data["habit"] = text
        self.save_data()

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

    def render_calendar(self):
        self.title_label.setText(
            f"{self.view_month}月 每日打卡 · {MONTH_EN[self.view_month]} {self.view_year}"
        )

        # 清空旧网格
        while self.grid_layout.count():
            item = self.grid_layout.takeAt(0)
            w = item.widget()
            if w:
                w.deleteLater()

        # 星期表头
        weekdays = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
        for col, name in enumerate(weekdays):
            lbl = QLabel(name)
            lbl.setFixedSize(38, 26)
            lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
            lbl.setStyleSheet(
                """
                QLabel {
                    background-color: #EBEDF0;
                    color: #2B2F36;
                    font-size: 11px;
                    font-weight: bold;
                    border-right: 1px solid #C5C9D0;
                    border-bottom: 1px solid #C5C9D0;
                }
                """
            )
            self.grid_layout.addWidget(lbl, 0, col)

        checked_days = set(self.data["records"].get(self.month_key(), []))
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
                cell = DayCell(
                    day=day,
                    year=self.view_year,
                    month=self.view_month,
                    checked=(day in checked_days),
                    is_today=is_today,
                )
                cell.toggled.connect(self.on_day_toggled)
                self.grid_layout.addWidget(cell, row_idx, col_idx)

        self.update_stats()
        self.adjustSize()

    def on_day_toggled(self, day: int):
        key = self.month_key()
        days = set(self.data["records"].get(key, []))
        if day in days:
            days.remove(day)
        else:
            days.add(day)
        self.data["records"][key] = sorted(days)
        self.save_data()
        self.update_stats()

    def update_stats(self):
        count = len(self.data["records"].get(self.month_key(), []))
        goal = self.data.get("goal", 25)
        self.stats_label.setText(f"目标：{goal} 天  |  已打卡：{count} 天")

    def apply_window_mode(self, initial: bool = False):
        pos = self.pos()
        flags = Qt.WindowType.FramelessWindowHint | Qt.WindowType.Tool
        if self.data.get("always_on_top", True):
            flags |= Qt.WindowType.WindowStaysOnTopHint
        else:
            flags |= Qt.WindowType.WindowStaysOnBottomHint
        self.setWindowFlags(flags)
        if not initial:
            self.move(pos)
        self.show()

    def restore_position(self):
        pos = self.data.get("pos")
        screen = QApplication.primaryScreen().availableGeometry()
        if isinstance(pos, list) and len(pos) == 2:
            x = max(screen.left() - 10, min(pos[0], screen.right() - 80))
            y = max(screen.top() - 10, min(pos[1], screen.bottom() - 80))
            self.move(x, y)
        else:
            # 默认贴在屏幕右上角
            self.adjustSize()
            self.move(screen.right() - self.width() - 12, screen.top() + 36)

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton and not self.data.get("locked", False):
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
            self.data["pos"] = [self.x(), self.y()]
            self.save_data()
            event.accept()
            return
        super().mouseReleaseEvent(event)

    def contextMenuEvent(self, event):
        menu = QMenu(self)

        top_act = QAction("窗口悬浮置顶（取消则贴在桌面底层）", self, checkable=True)
        top_act.setChecked(self.data.get("always_on_top", True))
        top_act.triggered.connect(self.toggle_always_on_top)
        menu.addAction(top_act)

        lock_act = QAction("锁定贴纸位置（防误拖）", self, checkable=True)
        lock_act.setChecked(self.data.get("locked", False))
        lock_act.triggered.connect(self.toggle_lock)
        menu.addAction(lock_act)

        menu.addSeparator()

        goal_act = QAction("修改月度目标天数...", self)
        goal_act.triggered.connect(self.edit_goal)
        menu.addAction(goal_act)

        motto_act = QAction("修改底部鼓励语...", self)
        motto_act.triggered.connect(self.edit_motto)
        menu.addAction(motto_act)

        today_act = QAction("回到当前月份", self)
        today_act.triggered.connect(self.go_today)
        menu.addAction(today_act)

        if sys.platform == "win32":
            menu.addSeparator()
            auto_act = QAction("开机自动启动", self, checkable=True)
            auto_act.setChecked(is_windows_autostart_enabled())
            auto_act.triggered.connect(self.toggle_autostart)
            menu.addAction(auto_act)

        menu.addSeparator()
        quit_act = QAction("退出贴纸", self)
        quit_act.triggered.connect(QApplication.quit)
        menu.addAction(quit_act)

        menu.exec(event.globalPos())

    def toggle_always_on_top(self, checked: bool):
        self.data["always_on_top"] = checked
        self.save_data()
        self.apply_window_mode()

    def toggle_lock(self, checked: bool):
        self.data["locked"] = checked
        self.save_data()

    def edit_goal(self):
        val, ok = QInputDialog.getInt(
            self, "月度目标", "本月计划打卡天数：", self.data.get("goal", 25), 1, 31
        )
        if ok:
            self.data["goal"] = val
            self.save_data()
            self.update_stats()

    def edit_motto(self):
        text, ok = QInputDialog.getText(
            self, "底部鼓励语", "输入想展示的话：", text=self.data.get("motto", "")
        )
        if ok:
            self.data["motto"] = text.strip()
            self.motto_label.setText(self.data["motto"])
            self.save_data()

    def go_today(self):
        today = datetime.date.today()
        self.view_year, self.view_month = today.year, today.month
        self.render_calendar()

    def toggle_autostart(self, checked: bool):
        set_windows_autostart(checked)


if __name__ == "__main__":
    app = QApplication(sys.argv)
    app.setQuitOnLastWindowClosed(True)
    window = HabitSticker()
    sys.exit(app.exec())
