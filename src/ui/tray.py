"""系统托盘图标和右键菜单"""

from __future__ import annotations

from typing import TYPE_CHECKING

from PyQt6.QtGui import QAction, QIcon, QPixmap, QPainter, QColor, QFont
from PyQt6.QtWidgets import QMenu, QSystemTrayIcon

from src.utils.logger import log

if TYPE_CHECKING:
    from src.app import ForAIApp


def _create_default_icon() -> QIcon:
    """创建默认托盘图标（蓝色圆形带 F 字母）"""
    size = 64
    pixmap = QPixmap(size, size)
    pixmap.fill(QColor(0, 0, 0, 0))

    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)

    # 蓝色圆形背景
    painter.setBrush(QColor(59, 130, 246))
    painter.setPen(QColor(59, 130, 246))
    painter.drawEllipse(2, 2, size - 4, size - 4)

    # 白色 F 字母
    painter.setPen(QColor(255, 255, 255))
    font = QFont("Arial", 32, QFont.Weight.Bold)
    painter.setFont(font)
    painter.drawText(pixmap.rect(), 0x0084, "F")  # AlignCenter

    painter.end()
    return QIcon(pixmap)


def _create_recording_icon() -> QIcon:
    """创建录音状态图标（红色圆形带麦克风符号）"""
    size = 64
    pixmap = QPixmap(size, size)
    pixmap.fill(QColor(0, 0, 0, 0))

    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)

    # 红色圆形背景
    painter.setBrush(QColor(239, 68, 68))
    painter.setPen(QColor(239, 68, 68))
    painter.drawEllipse(2, 2, size - 4, size - 4)

    # 白色麦克风符号
    painter.setPen(QColor(255, 255, 255))
    font = QFont("Segoe UI Symbol", 28)
    painter.setFont(font)
    painter.drawText(pixmap.rect(), 0x0084, "🎤")

    painter.end()
    return QIcon(pixmap)


class SystemTray(QSystemTrayIcon):
    """系统托盘图标"""

    def __init__(self, app: ForAIApp) -> None:
        super().__init__()
        self._app = app
        self._icon_normal = _create_default_icon()
        self._icon_recording = _create_recording_icon()

        self.setIcon(self._icon_normal)
        self.setToolTip("ForAI - AI 输入助手")

        self._build_menu()
        log.info("系统托盘已初始化")

    def _build_menu(self) -> None:
        """构建右键菜单"""
        menu = QMenu()

        # 语音录入
        self._action_voice = QAction("语音录入 (Ctrl+Shift+Space)")
        self._action_voice.triggered.connect(self._on_voice_toggle)
        menu.addAction(self._action_voice)

        menu.addSeparator()

        # AI 润色
        action_ai = QAction("AI 润色 (Alt+Q) - 选中文本后触发")
        action_ai.setEnabled(True)
        menu.addAction(action_ai)

        # 快速翻译
        action_translate = QAction("快速翻译 (Alt+T) - 选中文本后触发")
        action_translate.setEnabled(True)
        menu.addAction(action_translate)

        menu.addSeparator()

        # 设置
        self._action_settings = QAction("设置...")
        self._action_settings.triggered.connect(self._on_settings)
        menu.addAction(self._action_settings)

        menu.addSeparator()

        # 退出
        action_quit = QAction("退出")
        action_quit.triggered.connect(self._on_quit)
        menu.addAction(action_quit)

        self.setContextMenu(menu)

    def set_recording(self, is_recording: bool) -> None:
        """切换录音状态图标"""
        if is_recording:
            self.setIcon(self._icon_recording)
            self.setToolTip("ForAI - 正在录音...")
        else:
            self.setIcon(self._icon_normal)
            self.setToolTip("ForAI - AI 输入助手")

    def _on_voice_toggle(self) -> None:
        self._app.toggle_voice_mode()

    def _on_settings(self) -> None:
        from src.ui.settings import SettingsDialog
        dialog = SettingsDialog(self._app.config)
        dialog.exec()

    def _on_quit(self) -> None:
        log.info("用户请求退出")
        self._app.stop()
