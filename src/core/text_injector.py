"""文本注入模块

将文本注入到当前活动窗口中，使用 剪贴板 + 模拟 Ctrl+V 方案。
兼容微信、QQ、浏览器等几乎所有 Windows 应用。

使用 keybd_event API 模拟按键，比 SendInput 更简单可靠
（SendInput 的 INPUT 结构体在 ctypes 中容易因 union 大小不匹配而失败）。
"""

from __future__ import annotations

import ctypes
import time
from typing import TYPE_CHECKING

from src.utils.logger import log

if TYPE_CHECKING:
    from src.core.clipboard import ClipboardManager

# 常量
KEYEVENTF_KEYUP = 0x0002

# 虚拟键码
VK_CONTROL = 0x11
VK_SHIFT = 0x10
VK_MENU = 0x12  # Alt
VK_RETURN = 0x0D
VK_MAP = {
    "ctrl": VK_CONTROL,
    "shift": VK_SHIFT,
    "alt": VK_MENU,
    "enter": VK_RETURN,
    "a": 0x41,
    "c": 0x43,
    "v": 0x56,
    "x": 0x58,
    "z": 0x5A,
    "t": 0x54,
}

# keybd_event 函数引用
_keybd_event = ctypes.windll.user32.keybd_event


def wait_for_modifiers_release(timeout: float = 2.0) -> None:
    """等待用户物理释放所有修饰键 (Ctrl, Shift, Alt)"""
    modifier_vks = [VK_CONTROL, VK_SHIFT, VK_MENU]
    start = time.time()
    while time.time() - start < timeout:
        all_released = True
        for vk in modifier_vks:
            if ctypes.windll.user32.GetAsyncKeyState(vk) & 0x8000:
                all_released = False
                break
        if all_released:
            log.debug("所有修饰键已释放")
            return
        time.sleep(0.02)
    log.warning("等待修饰键释放超时 (%.1fs)", timeout)


def _get_scan_code(vk: int) -> int:
    """获取虚拟键码对应的硬件扫描码"""
    return ctypes.windll.user32.MapVirtualKeyW(vk, 0)


def simulate_hotkey(*keys: str) -> None:
    """模拟按下组合键

    使用 keybd_event API + 硬件扫描码，兼容性最好。

    Args:
        keys: 按键名称列表，如 ("ctrl", "v") 表示 Ctrl+V
    """
    vk_codes = []
    for k in keys:
        vk = VK_MAP.get(k.lower())
        if vk is None:
            log.warning("未知按键: %s", k)
            continue
        vk_codes.append(vk)

    if not vk_codes:
        return

    # 按下所有键（带扫描码）
    for vk in vk_codes:
        scan = _get_scan_code(vk)
        _keybd_event(vk, scan, 0, 0)
        time.sleep(0.01)

    time.sleep(0.02)  # 间隔确保按键被注册

    # 释放所有键（逆序，带扫描码）
    for vk in reversed(vk_codes):
        scan = _get_scan_code(vk)
        _keybd_event(vk, scan, KEYEVENTF_KEYUP, 0)
        time.sleep(0.01)

    log.debug("已模拟按键: %s", "+".join(keys))


class TextInjector:
    """文本注入器

    通过剪贴板 + 模拟 Ctrl+V 将文本注入到当前活动窗口。
    会保存和恢复用户原有的剪贴板内容。
    """

    def __init__(self, clipboard: ClipboardManager) -> None:
        self._clipboard = clipboard
        log.info("文本注入器已初始化")

    def inject_text(self, text: str) -> bool:
        """将文本注入到当前活动窗口"""
        if not text:
            return False

        try:
            # 0. 等待用户松开所有修饰键
            wait_for_modifiers_release()

            # 1. 保存当前剪贴板内容
            self._clipboard.save()

            # 2. 将目标文本写入剪贴板
            if not self._clipboard.set_text(text):
                self._clipboard.restore()
                return False

            # 3. 短暂延迟确保剪贴板写入完成
            time.sleep(0.05)

            # 4. 模拟 Ctrl+V 粘贴
            simulate_hotkey("ctrl", "v")

            # 5. 等待粘贴完成
            time.sleep(0.15)

            # 6. 恢复原始剪贴板内容
            time.sleep(0.2)
            self._clipboard.restore()

            log.info("文本已注入: %s...", text[:30])
            return True

        except Exception as e:
            log.error("文本注入失败: %s", e)
            try:
                self._clipboard.restore()
            except Exception:
                pass
            return False
