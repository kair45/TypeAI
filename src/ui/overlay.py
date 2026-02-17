"""浮窗提示 UI

显示在屏幕上的半透明浮窗，用于展示：
- 录音状态（带脉冲动画）
- 处理进度
- 结果文本
- 错误提示
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from PyQt6.QtCore import (
    QEasingCurve,
    QPropertyAnimation,
    QTimer,
    Qt,
    pyqtSlot,
    QPoint,
)
from PyQt6.QtGui import QCursor, QFont
from PyQt6.QtWidgets import (
    QGraphicsOpacityEffect,
    QLabel,
    QVBoxLayout,
    QHBoxLayout,
    QWidget,
)

from src.utils.logger import log

if TYPE_CHECKING:
    from src.utils.config import AppConfig

# 现代配色方案
THEME = {
    "bg": "rgba(30, 30, 30, 0.95)",  # 深色背景，微透
    "border": "rgba(255, 255, 255, 0.15)",  # 精致的白边框
    "text_main": "#FFFFFF",
    "text_sub": "#CCCCCC",
}

# 状态配置
STATUS_CONFIG = {
    "recording": {
        "color": "#FF4D4F",  # 红色
        "icon": "🎙️",
        "label": "正在聆听...",
    },
    "processing": {
        "color": "#1890FF",  # 蓝色
        "icon": "✨",
        "label": "思考中...",
    },
    "success": {
        "color": "#52C41A",  # 绿色
        "icon": "✓",
        "label": "完成",
    },
    "error": {
        "color": "#FF4D4F",  # 红色
        "icon": "✕",
        "label": "出错了",
    },
}


class OverlayWindow(QWidget):
    """现代风格浮窗提示窗口"""

    def __init__(self, config: AppConfig) -> None:
        super().__init__()
        self._config = config
        self._position_mode = config.get("ui.overlay_position", "cursor")

        # 动画相关
        self._fade_anim: QPropertyAnimation | None = None
        self._pos_anim: QPropertyAnimation | None = None
        self._hide_timer = QTimer(self)
        self._hide_timer.setSingleShot(True)
        self._hide_timer.timeout.connect(self._animate_hide)

        # 录音脉冲
        self._pulse_timer = QTimer(self)
        self._pulse_timer.setInterval(600)
        self._pulse_timer.timeout.connect(self._pulse_animation)
        self._pulse_step = 0

        self._setup_ui()
        log.info("浮窗 UI 已初始化 (Modern Style)")

    def _setup_ui(self) -> None:
        # 窗口属性：无边框、置顶、透明、不获焦点
        self.setWindowFlags(
            Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.Tool
            | Qt.WindowType.WindowDoesNotAcceptFocus
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)

        # 固定宽度，高度自适应
        self.setFixedWidth(360)

        # 透明度效果
        self._opacity_effect = QGraphicsOpacityEffect(self)
        self._opacity_effect.setOpacity(1.0)
        self.setGraphicsEffect(self._opacity_effect)

        # 主容器
        self._container = QWidget(self)
        self._container.setObjectName("container")
        
        # 主布局 (外层 Widget)
        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(10, 10, 10, 10)  # 留出阴影/动画空间
        main_layout.addWidget(self._container)

        # 容器内部布局 (水平：左图标 + 右内容)
        self._content_layout = QHBoxLayout(self._container)
        self._content_layout.setContentsMargins(16, 16, 16, 16)
        self._content_layout.setSpacing(12)

        # 1. 左侧图标区域
        self._icon_label = QLabel()
        self._icon_label.setFixedSize(32, 32)
        self._icon_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._icon_label.setFont(QFont("Segoe UI Emoji", 18))  # 使用 Emoji 字体
        self._content_layout.addWidget(self._icon_label, 0, Qt.AlignmentFlag.AlignTop)

        # 2. 右侧文本区域 (垂直布局)
        text_layout = QVBoxLayout()
        text_layout.setSpacing(4)
        text_layout.setContentsMargins(0, 2, 0, 0)

        # 2.1 状态标题
        self._status_label = QLabel()
        self._status_label.setFont(QFont("Microsoft YaHei UI", 10, QFont.Weight.Bold))
        self._status_label.setStyleSheet(f"color: {THEME['text_main']};")
        text_layout.addWidget(self._status_label)

        # 2.2 详情文本
        self._detail_label = QLabel()
        self._detail_label.setFont(QFont("Microsoft YaHei UI", 9))
        self._detail_label.setStyleSheet(f"color: {THEME['text_sub']}; line-height: 1.4;")
        self._detail_label.setWordWrap(True)
        self._detail_label.hide()
        text_layout.addWidget(self._detail_label)

        self._content_layout.addLayout(text_layout)
        self._content_layout.addStretch() # 让文本靠左

        # 设置样式表
        self._container.setStyleSheet(f"""
            QWidget#container {{
                background-color: {THEME['bg']};
                border: 1px solid {THEME['border']};
                border-radius: 12px;
            }}
        """)

        self.hide()

    def _update_content(self, status: str, text: str) -> None:
        """更新内容和样式"""
        conf = STATUS_CONFIG.get(status, STATUS_CONFIG["processing"])
        
        # 设置图标
        self._icon_label.setText(conf["icon"])
        
        # 录音状态时，图标背景可以有点动态颜色（通过样式表比较难做动画，这里仅改变文字颜色）
        # 这里我们让图标颜色跟状态色一致
        self._icon_label.setStyleSheet(f"color: {conf['color']}; background: transparent;")

        # 区分是“状态切换”还是“结果展示”
        # 如果 text 很长，说明是结果；如果很短，可能是状态描述
        if status in ("recording", "processing") or len(text) < 15:
            # 仅显示单行状态
            display_title = text if text else conf["label"]
            self._status_label.setText(display_title)
            self._detail_label.hide()
            
            # 状态颜色
            self._status_label.setStyleSheet(f"color: {conf['color']};")
        else:
            # 显示结果：标题为“完成”或“失败”，内容为长文本
            self._status_label.setText(conf["label"])
            self._status_label.setStyleSheet(f"color: {conf['color']};")
            
            self._detail_label.setText(text)
            self._detail_label.show()

    def _position_window(self) -> None:
        """计算并设置窗口位置"""
        target_pos = QPoint()
        
        if self._position_mode == "cursor":
            cursor_pos = QCursor.pos()
            # 默认在鼠标右下方一点，防止遮挡选中的文本
            x = cursor_pos.x() + 20
            y = cursor_pos.y() + 20
            
            # 边界检查
            screen = self.screen()
            if screen:
                geo = screen.availableGeometry()
                # 如果靠右边太近，就放左边
                if x + self.width() > geo.right():
                    x = cursor_pos.x() - self.width() - 20
                # 如果靠下边太近，就放上边
                if y + self.height() > geo.bottom():
                    y = cursor_pos.y() - self.height() - 20
            
            target_pos = QPoint(x, y)
            
        elif self._position_mode == "center":
            screen = self.screen()
            if screen:
                geo = screen.availableGeometry()
                x = geo.center().x() - self.width() // 2
                y = geo.center().y() - self.height() // 2
                target_pos = QPoint(x, y)
        else:
            screen = self.screen()
            if screen:
                geo = screen.availableGeometry()
                x = geo.right() - self.width() - 20
                y = geo.bottom() - self.height() - 60
                target_pos = QPoint(x, y)

        self.move(target_pos)
        self._target_pos = target_pos # 保存目标位置用于动画

    def _stop_anim(self) -> None:
        if self._fade_anim:
            self._fade_anim.stop()
            self._fade_anim = None
        if self._pos_anim:
            self._pos_anim.stop()
            self._pos_anim = None

    def _animate_show(self) -> None:
        """显示动画：淡入 + 轻微上浮"""
        self._stop_anim()
        
        self.show()
        self.raise_()
        self.adjustSize() # 确保尺寸正确
        
        # 淡入
        self._opacity_effect.setOpacity(0.0)
        self._fade_anim = QPropertyAnimation(self._opacity_effect, b"opacity")
        self._fade_anim.setDuration(250)
        self._fade_anim.setStartValue(0.0)
        self._fade_anim.setEndValue(1.0)
        self._fade_anim.setEasingCurve(QEasingCurve.Type.OutCubic)
        self._fade_anim.start()

        # 位移（从下往上浮动 10px）
        start_pos = QPoint(self.x(), self.y() + 10)
        end_pos = QPoint(self.x(), self.y())
        self.move(start_pos)
        
        self._pos_anim = QPropertyAnimation(self, b"pos")
        self._pos_anim.setDuration(250)
        self._pos_anim.setStartValue(start_pos)
        self._pos_anim.setEndValue(end_pos)
        self._pos_anim.setEasingCurve(QEasingCurve.Type.OutCubic)
        self._pos_anim.start()

    def _animate_hide(self) -> None:
        """隐藏动画：淡出"""
        self._stop_anim()
        
        self._fade_anim = QPropertyAnimation(self._opacity_effect, b"opacity")
        self._fade_anim.setDuration(200)
        self._fade_anim.setStartValue(1.0)
        self._fade_anim.setEndValue(0.0)
        self._fade_anim.finished.connect(self._do_hide)
        self._fade_anim.start()

    def _do_hide(self) -> None:
        self._pulse_timer.stop()
        self.hide()

    def _pulse_animation(self) -> None:
        """录音时的图标跳动效果"""
        self._pulse_step += 1
        
        # 简单的颜色深浅变化模拟呼吸
        base_color = STATUS_CONFIG['recording']['color'] # #FF4D4F
        # 偶数次用浅色，奇数次用深色
        color = "#FF7875" if self._pulse_step % 2 == 0 else "#D9363E"
        
        self._icon_label.setStyleSheet(f"color: {color}; background: transparent;")
        
        # 同时改变状态文字的颜色
        self._status_label.setStyleSheet(f"color: {color}; font-weight: bold;")

    # ==================== 公开接口 ====================

    @pyqtSlot(str, str)
    def show_status(self, status: str, text: str) -> None:
        """显示浮窗"""
        self._hide_timer.stop()
        
        # 停止之前的脉冲动画
        if self._pulse_timer.isActive():
            self._pulse_timer.stop()
        
        # 更新内容和基本样式
        self._update_content(status, text)
        
        # 如果是录音状态，启动脉冲
        if status == "recording":
            self._pulse_timer.start()
            
        self._position_window()
        self._animate_show()

    @pyqtSlot()
    def hide_delayed(self, delay_ms: int = 1500) -> None:
        """延迟隐藏"""
        self._hide_timer.start(delay_ms)

    # 兼容旧接口
    @property
    def is_menu_mode(self) -> bool: return False
    def handle_menu_key(self, key: str) -> bool: return False
