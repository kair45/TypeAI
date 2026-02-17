"""剪贴板管理模块

负责剪贴板的读写操作，以及保存/恢复用户原有剪贴板内容。
使用 pywin32 的 win32clipboard 实现。
"""

from __future__ import annotations

import ctypes
import time

import win32clipboard
import win32con

from src.utils.logger import log


class ClipboardManager:
    """剪贴板管理器"""

    def __init__(self) -> None:
        self._saved_data: dict[int, bytes | str] | None = None
        log.info("剪贴板管理器已初始化")

    def save(self) -> None:
        """保存当前剪贴板内容"""
        self._saved_data = {}
        try:
            win32clipboard.OpenClipboard()
            if win32clipboard.IsClipboardFormatAvailable(win32con.CF_UNICODETEXT):
                self._saved_data[win32con.CF_UNICODETEXT] = (
                    win32clipboard.GetClipboardData(win32con.CF_UNICODETEXT)
                )
            win32clipboard.CloseClipboard()
        except Exception as e:
            log.warning("保存剪贴板失败: %s", e)
            try:
                win32clipboard.CloseClipboard()
            except Exception:
                pass

    def restore(self) -> None:
        """恢复之前保存的剪贴板内容"""
        if self._saved_data is None:
            return
        try:
            win32clipboard.OpenClipboard()
            win32clipboard.EmptyClipboard()
            for fmt, data in self._saved_data.items():
                win32clipboard.SetClipboardData(fmt, data)
            win32clipboard.CloseClipboard()
            self._saved_data = None
        except Exception as e:
            log.warning("恢复剪贴板失败: %s", e)
            try:
                win32clipboard.CloseClipboard()
            except Exception:
                pass

    def set_text(self, text: str) -> bool:
        """将文本写入剪贴板"""
        try:
            win32clipboard.OpenClipboard()
            win32clipboard.EmptyClipboard()
            win32clipboard.SetClipboardData(win32con.CF_UNICODETEXT, text)
            win32clipboard.CloseClipboard()
            return True
        except Exception as e:
            log.error("写入剪贴板失败: %s", e)
            try:
                win32clipboard.CloseClipboard()
            except Exception:
                pass
            return False

    def get_text(self) -> str | None:
        """从剪贴板读取文本"""
        try:
            win32clipboard.OpenClipboard()
            if win32clipboard.IsClipboardFormatAvailable(win32con.CF_UNICODETEXT):
                data = win32clipboard.GetClipboardData(win32con.CF_UNICODETEXT)
                win32clipboard.CloseClipboard()
                return data
            win32clipboard.CloseClipboard()
            return None
        except Exception as e:
            log.error("读取剪贴板失败: %s", e)
            try:
                win32clipboard.CloseClipboard()
            except Exception:
                pass
            return None

    def get_selected_text(self) -> str | None:
        """获取当前选中的文本（通过模拟 Ctrl+C）

        流程：
        1. 等待修饰键（Alt/Ctrl/Shift）全部物理释放
        2. 保存剪贴板 → 清空 → 模拟 Ctrl+C → 读取 → 恢复

        重要：调用前不要弹出任何窗口，否则前台焦点会丢失。
        """
        from src.core.text_injector import simulate_hotkey, wait_for_modifiers_release

        # ---- 步骤 0: 等待修饰键释放 ----
        # 用户可能还在按着 Alt（触发快捷键时），必须等 Alt 释放
        # 否则模拟的 Ctrl+C 会变成 Alt+Ctrl+C
        log.info("[get_selected_text] 等待修饰键释放...")
        wait_for_modifiers_release(timeout=3.0)

        # 记录前台窗口
        hwnd = ctypes.windll.user32.GetForegroundWindow()
        log.info("[get_selected_text] 前台窗口: %s", hwnd)

        # 保存剪贴板
        self.save()

        max_attempts = 3
        for attempt in range(max_attempts):
            # 清空剪贴板
            try:
                win32clipboard.OpenClipboard()
                win32clipboard.EmptyClipboard()
                win32clipboard.CloseClipboard()
            except Exception as e:
                log.warning("清空剪贴板失败: %s", e)
                try:
                    win32clipboard.CloseClipboard()
                except Exception:
                    pass

            # 检查前台窗口
            hwnd_now = ctypes.windll.user32.GetForegroundWindow()
            if hwnd_now != hwnd:
                log.warning("前台窗口已改变: %s -> %s", hwnd, hwnd_now)

            # 模拟 Ctrl+C
            time.sleep(0.05)
            log.info("[get_selected_text] 模拟 Ctrl+C (第 %d 次)...", attempt + 1)
            simulate_hotkey("ctrl", "c")

            # 等待剪贴板更新
            wait_time = 0.25 + attempt * 0.25
            time.sleep(wait_time)

            # 读取
            selected = self.get_text()
            log.info(
                "[get_selected_text] 结果 (第 %d 次): %s",
                attempt + 1,
                repr(selected[:60]) if selected else "None",
            )

            if selected and selected.strip():
                log.info("[get_selected_text] 成功获取文本")
                return selected

        log.warning("[get_selected_text] %d 次尝试均失败", max_attempts)
        self.restore()
        return None
