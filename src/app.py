"""ForAI 应用主类 - 管理所有组件的生命周期"""

import sys

from PyQt6.QtWidgets import QApplication

from src.utils.config import AppConfig
from src.utils.logger import log


class ForAIApp:
    """应用主类，协调所有模块"""

    def __init__(self) -> None:
        self.config = AppConfig()
        self.config.load()

        self._qt_app: QApplication | None = None
        self._tray = None
        self._overlay = None
        self._hotkey_manager = None
        self._voice_recorder = None
        self._text_injector = None
        self._ai_engine = None

    def start(self) -> int:
        """启动应用"""
        log.info("ForAI 启动中...")

        # 初始化 Qt 应用
        self._qt_app = QApplication(sys.argv)
        self._qt_app.setQuitOnLastWindowClosed(False)
        self._qt_app.setApplicationName("ForAI")

        # 初始化各组件
        self._init_components()

        log.info("ForAI 已启动，等待用户操作...")
        return self._qt_app.exec()

    def _init_components(self) -> None:
        """初始化所有组件"""
        from src.ai.engine import AIEngine
        from src.core.clipboard import ClipboardManager
        from src.core.hotkey import HotkeyManager
        from src.core.text_injector import TextInjector
        from src.core.voice import VoiceRecorder
        from src.ui.overlay import OverlayWindow
        from src.ui.tray import SystemTray

        # 核心组件
        self._clipboard = ClipboardManager()
        self._text_injector = TextInjector(self._clipboard)
        self._ai_engine = AIEngine(self.config)
        self._voice_recorder = VoiceRecorder(self.config)

        # UI 组件
        self._overlay = OverlayWindow(self.config)
        self._tray = SystemTray(self)

        # 快捷键管理器（连接所有组件）
        self._hotkey_manager = HotkeyManager(
            config=self.config,
            voice_recorder=self._voice_recorder,
            ai_engine=self._ai_engine,
            text_injector=self._text_injector,
            clipboard=self._clipboard,
            overlay=self._overlay,
        )
        self._hotkey_manager.start()

        # 显示托盘图标
        self._tray.show()

    def stop(self) -> None:
        """停止应用"""
        log.info("ForAI 正在退出...")
        if self._hotkey_manager:
            self._hotkey_manager.stop()
        if self._overlay:
            self._overlay.close()
        if self._qt_app:
            self._qt_app.quit()

    def toggle_voice_mode(self) -> None:
        """切换语音模式"""
        if self._hotkey_manager:
            self._hotkey_manager.toggle_voice_mode()

    @property
    def overlay(self):
        return self._overlay

    @property
    def hotkey_manager(self):
        return self._hotkey_manager

    @property
    def ai_engine(self):
        return self._ai_engine
