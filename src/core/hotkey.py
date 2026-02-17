"""全局快捷键管理模块

使用 pynput 监听全局键盘事件，检测组合键触发对应功能。

功能：
- 语音录入：按住录音，松开停止，识别后自动润色再粘贴
- AI 辅助（Alt+Q）：获取选中文本 → 直接润色 → 替换
- 快速翻译（Alt+T）：获取选中文本 → 翻译 → 替换
"""

from __future__ import annotations

import threading
import time
from typing import TYPE_CHECKING

from pynput import keyboard
from PyQt6.QtCore import QObject, pyqtSignal

from src.utils.logger import log

if TYPE_CHECKING:
    from src.ai.engine import AIEngine
    from src.core.clipboard import ClipboardManager
    from src.core.text_injector import TextInjector
    from src.core.voice import VoiceRecorder
    from src.ui.overlay import OverlayWindow
    from src.utils.config import AppConfig


def parse_hotkey(hotkey_str: str) -> set[str]:
    """解析快捷键字符串为按键集合"""
    return {k.strip().lower() for k in hotkey_str.split("+")}


_KEY_NAME_MAP = {
    "Key.ctrl_l": "ctrl",
    "Key.ctrl_r": "ctrl",
    "Key.shift": "shift",
    "Key.shift_l": "shift",
    "Key.shift_r": "shift",
    "Key.alt_l": "alt",
    "Key.alt_r": "alt",
    "Key.space": "space",
    "Key.enter": "enter",
    "Key.tab": "tab",
    "Key.esc": "esc",
}


def _normalize_key(key) -> str:
    key_str = str(key)
    if key_str in _KEY_NAME_MAP:
        return _KEY_NAME_MAP[key_str]
    if key_str.startswith("'") and key_str.endswith("'"):
        return key_str[1:-1].lower()
    if key_str.startswith("Key."):
        return key_str[4:].lower()
    return key_str.lower()


class HotkeyManager(QObject):
    """全局快捷键管理器"""

    sig_show_overlay = pyqtSignal(str, str)
    sig_hide_overlay = pyqtSignal()

    def __init__(
        self,
        config: AppConfig,
        voice_recorder: VoiceRecorder,
        ai_engine: AIEngine,
        text_injector: TextInjector,
        clipboard: ClipboardManager,
        overlay: OverlayWindow,
    ) -> None:
        super().__init__()
        self._config = config
        self._voice = voice_recorder
        self._ai = ai_engine
        self._injector = text_injector
        self._clipboard = clipboard
        self._overlay = overlay

        self._hotkey_voice = parse_hotkey(config.get("hotkeys.voice_record", "ctrl+shift+space"))
        self._hotkey_assist = parse_hotkey(config.get("hotkeys.ai_assist", "alt+q"))
        self._hotkey_translate = parse_hotkey(config.get("hotkeys.quick_translate", "alt+t"))

        self._pressed_keys: set[str] = set()
        self._is_recording = False
        self._listener: keyboard.Listener | None = None
        self._worker_thread: threading.Thread | None = None

        # 防抖
        self._last_trigger_time: float = 0
        self._debounce_interval = 1.0

        # 连接信号
        self.sig_show_overlay.connect(self._overlay.show_status)
        self.sig_hide_overlay.connect(self._overlay.hide_delayed)

        log.info(
            "快捷键: 语音=%s, AI润色=%s, 翻译=%s",
            config.get("hotkeys.voice_record"),
            config.get("hotkeys.ai_assist"),
            config.get("hotkeys.quick_translate"),
        )

    def start(self) -> None:
        self._listener = keyboard.Listener(
            on_press=self._on_key_press,
            on_release=self._on_key_release,
        )
        self._listener.daemon = True
        self._listener.start()
        log.info("全局快捷键监听已启动")

    def stop(self) -> None:
        if self._listener:
            self._listener.stop()
            self._listener = None

    def _is_debounced(self) -> bool:
        now = time.time()
        if now - self._last_trigger_time < self._debounce_interval:
            return True
        self._last_trigger_time = now
        return False

    # ==================== 键盘事件 ====================

    def _on_key_press(self, key) -> None:
        normalized = _normalize_key(key)
        self._pressed_keys.add(normalized)

        # 语音录入
        if self._pressed_keys >= self._hotkey_voice and not self._is_recording:
            if not self._is_debounced():
                self._start_recording()
            return

        # AI 润色：选中文本 → 润色 → 替换
        if self._pressed_keys >= self._hotkey_assist:
            if not self._is_debounced():
                log.info("检测到 AI 润色快捷键")
                self._trigger_polish()
            return

        # 快速翻译：选中文本 → 翻译 → 替换
        if self._pressed_keys >= self._hotkey_translate:
            if not self._is_debounced():
                log.info("检测到翻译快捷键")
                self._trigger_translate()
            return

    def _on_key_release(self, key) -> None:
        normalized = _normalize_key(key)
        self._pressed_keys.discard(normalized)

        if self._is_recording and not (self._pressed_keys >= self._hotkey_voice):
            self._stop_recording()

    # ==================== 语音录入（录完自动润色） ====================

    def _start_recording(self) -> None:
        if self._is_recording:
            return
        self._is_recording = True
        log.info("开始语音录入")
        self.sig_show_overlay.emit("recording", "正在录音...")
        self._voice.start_recording()

    def _stop_recording(self) -> None:
        if not self._is_recording:
            return
        self._is_recording = False
        log.info("停止语音录入")
        self.sig_show_overlay.emit("processing", "识别中...")

        audio_data = self._voice.stop_recording()
        if audio_data is None or len(audio_data) < 1600:
            self.sig_show_overlay.emit("error", "录音过短")
            self.sig_hide_overlay.emit()
            return

        self._worker_thread = threading.Thread(
            target=self._process_voice, args=(audio_data,), daemon=True
        )
        self._worker_thread.start()

    def _process_voice(self, audio_data: bytes) -> None:
        """语音处理：识别 → 润色 → 粘贴"""
        try:
            # 1. 语音识别
            raw_text = self._ai.speech_to_text(audio_data)
            if not raw_text or not raw_text.strip():
                self.sig_show_overlay.emit("error", "未识别到内容")
                self.sig_hide_overlay.emit()
                return

            raw_text = raw_text.strip()
            log.info("语音识别结果: %s", raw_text)

            # 2. 自动润色（短文本跳过）
            if len(raw_text) >= 10:
                self.sig_show_overlay.emit("processing", "润色中...")
                try:
                    polished = self._ai.process_text(raw_text, action="polish")
                    if polished and polished.strip():
                        log.info("润色结果: %s", polished.strip())
                        raw_text = polished.strip()
                except Exception as e:
                    log.warning("语音润色失败，使用原始文本: %s", e)

            # 3. 注入文本
            self.sig_show_overlay.emit("success", raw_text[:80])
            time.sleep(0.3)
            self._injector.inject_text(raw_text)

        except Exception as e:
            log.error("语音处理失败: %s", e)
            self.sig_show_overlay.emit("error", f"识别失败: {e}")
        finally:
            self.sig_hide_overlay.emit()

    # ==================== AI 润色（选中文本直接润色） ====================

    def _trigger_polish(self) -> None:
        log.info("触发 AI 润色")
        self._worker_thread = threading.Thread(
            target=self._process_polish, daemon=True
        )
        self._worker_thread.start()

    def _process_polish(self) -> None:
        """获取选中文本 → 润色 → 替换"""
        try:
            # 1. 获取选中文本
            selected = self._clipboard.get_selected_text()
            if not selected or not selected.strip():
                self.sig_show_overlay.emit("error", "未选中文本")
                self.sig_hide_overlay.emit()
                return

            selected = selected.strip()
            log.info("选中文本: %s...", selected[:50])
            self.sig_show_overlay.emit("processing", "润色中...")

            # 2. AI 润色
            result = self._ai.process_text(selected, action="polish")
            if not result or not result.strip():
                self.sig_show_overlay.emit("error", "润色无结果")
                self.sig_hide_overlay.emit()
                return

            result = result.strip()
            log.info("润色结果: %s...", result[:80])
            self.sig_show_overlay.emit("success", result[:80])
            time.sleep(0.3)

            # 3. 替换原文
            self._injector.inject_text(result)

        except Exception as e:
            log.error("AI 润色失败: %s", e)
            self.sig_show_overlay.emit("error", f"润色失败: {e}")
        finally:
            self.sig_hide_overlay.emit()

    # ==================== 快速翻译 ====================

    def _trigger_translate(self) -> None:
        log.info("触发快速翻译")
        self._worker_thread = threading.Thread(
            target=self._process_translate, daemon=True
        )
        self._worker_thread.start()

    def _process_translate(self) -> None:
        """获取选中文本 → 翻译 → 替换"""
        try:
            selected = self._clipboard.get_selected_text()
            if not selected or not selected.strip():
                self.sig_show_overlay.emit("error", "未选中文本")
                self.sig_hide_overlay.emit()
                return

            selected = selected.strip()
            log.info("翻译文本: %s...", selected[:50])
            self.sig_show_overlay.emit("processing", "翻译中...")

            result = self._ai.process_text(selected, action="translate")
            if not result or not result.strip():
                self.sig_show_overlay.emit("error", "翻译无结果")
                self.sig_hide_overlay.emit()
                return

            result = result.strip()
            log.info("翻译结果: %s...", result[:80])
            self.sig_show_overlay.emit("success", result[:80])
            time.sleep(0.3)
            self._injector.inject_text(result)

        except Exception as e:
            log.error("翻译失败: %s", e)
            self.sig_show_overlay.emit("error", f"翻译失败: {e}")
        finally:
            self.sig_hide_overlay.emit()

    def toggle_voice_mode(self) -> None:
        if self._is_recording:
            self._stop_recording()
        else:
            self._start_recording()
