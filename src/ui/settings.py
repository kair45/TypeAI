"""设置面板 UI

提供图形化的配置界面：
- API Key 配置（云端 STT / LLM）
- 快捷键自定义
- AI 模式切换（云端/本地）
- 语音录制参数
- UI 外观设置
"""

from __future__ import annotations

from PyQt6.QtCore import Qt
from PyQt6.QtGui import QFont
from PyQt6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDialog,
    QDoubleSpinBox,
    QFormLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QSlider,
    QSpinBox,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from src.utils.config import AppConfig
from src.utils.logger import log


class SettingsDialog(QDialog):
    """设置面板对话框"""

    def __init__(self, config: AppConfig, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._config = config
        self._setup_ui()
        self._load_values()

    def _setup_ui(self) -> None:
        """初始化 UI"""
        self.setWindowTitle("ForAI 设置")
        self.setMinimumSize(520, 560)
        self.setStyleSheet(self._get_stylesheet())

        layout = QVBoxLayout(self)
        layout.setSpacing(12)

        # 标题
        title = QLabel("ForAI 设置")
        title.setFont(QFont("Microsoft YaHei UI", 16, QFont.Weight.Bold))
        layout.addWidget(title)

        # 选项卡
        tabs = QTabWidget()
        tabs.addTab(self._create_ai_tab(), "AI 引擎")
        tabs.addTab(self._create_hotkey_tab(), "快捷键")
        tabs.addTab(self._create_voice_tab(), "语音录制")
        tabs.addTab(self._create_ui_tab(), "界面")
        layout.addWidget(tabs)

        # 底部按钮
        btn_layout = QHBoxLayout()
        btn_layout.addStretch()

        btn_save = QPushButton("保存")
        btn_save.setFixedWidth(100)
        btn_save.clicked.connect(self._on_save)
        btn_layout.addWidget(btn_save)

        btn_cancel = QPushButton("取消")
        btn_cancel.setFixedWidth(100)
        btn_cancel.clicked.connect(self.reject)
        btn_layout.addWidget(btn_cancel)

        layout.addLayout(btn_layout)

    # ==================== AI 引擎选项卡 ====================

    def _create_ai_tab(self) -> QWidget:
        widget = QWidget()
        layout = QVBoxLayout(widget)

        # AI 模式选择
        mode_group = QGroupBox("AI 模式")
        mode_layout = QFormLayout(mode_group)

        self._combo_mode = QComboBox()
        self._combo_mode.addItems(["cloud", "local"])
        self._combo_mode.currentTextChanged.connect(self._on_mode_changed)
        mode_layout.addRow("当前模式:", self._combo_mode)

        layout.addWidget(mode_group)

        # 云端配置
        cloud_group = QGroupBox("云端 API 配置")
        cloud_layout = QFormLayout(cloud_group)

        # STT
        cloud_layout.addRow(QLabel("— 语音识别 (STT) —"))
        self._edit_stt_provider = QComboBox()
        self._edit_stt_provider.addItems(["openai", "xunfei"])
        cloud_layout.addRow("STT 提供商:", self._edit_stt_provider)

        self._edit_stt_key = QLineEdit()
        self._edit_stt_key.setEchoMode(QLineEdit.EchoMode.Password)
        self._edit_stt_key.setPlaceholderText("sk-...")
        cloud_layout.addRow("STT API Key:", self._edit_stt_key)

        self._edit_stt_base = QLineEdit()
        self._edit_stt_base.setPlaceholderText("https://api.openai.com/v1")
        cloud_layout.addRow("STT API Base:", self._edit_stt_base)

        self._edit_stt_model = QLineEdit()
        self._edit_stt_model.setPlaceholderText("whisper-1")
        cloud_layout.addRow("STT 模型:", self._edit_stt_model)

        self._edit_stt_lang = QLineEdit()
        self._edit_stt_lang.setPlaceholderText("zh")
        cloud_layout.addRow("默认语言:", self._edit_stt_lang)

        # LLM
        cloud_layout.addRow(QLabel("— 文本处理 (LLM) —"))
        self._edit_llm_provider = QComboBox()
        self._edit_llm_provider.addItems(["openai", "deepseek"])
        cloud_layout.addRow("LLM 提供商:", self._edit_llm_provider)

        self._edit_llm_key = QLineEdit()
        self._edit_llm_key.setEchoMode(QLineEdit.EchoMode.Password)
        self._edit_llm_key.setPlaceholderText("sk-...")
        cloud_layout.addRow("LLM API Key:", self._edit_llm_key)

        self._edit_llm_base = QLineEdit()
        self._edit_llm_base.setPlaceholderText("https://api.openai.com/v1")
        cloud_layout.addRow("LLM API Base:", self._edit_llm_base)

        self._edit_llm_model = QLineEdit()
        self._edit_llm_model.setPlaceholderText("gpt-4o-mini")
        cloud_layout.addRow("LLM 模型:", self._edit_llm_model)

        layout.addWidget(cloud_group)
        self._cloud_group = cloud_group

        # 本地配置
        local_group = QGroupBox("本地 AI 配置")
        local_layout = QFormLayout(local_group)

        # 本地 STT
        local_layout.addRow(QLabel("— 语音识别 (faster-whisper) —"))
        self._combo_local_stt_model = QComboBox()
        self._combo_local_stt_model.addItems(
            ["tiny", "base", "small", "medium", "large-v3"]
        )
        local_layout.addRow("模型大小:", self._combo_local_stt_model)

        self._combo_local_device = QComboBox()
        self._combo_local_device.addItems(["cpu", "cuda"])
        local_layout.addRow("计算设备:", self._combo_local_device)

        self._combo_local_compute = QComboBox()
        self._combo_local_compute.addItems(["int8", "float16", "float32"])
        local_layout.addRow("精度:", self._combo_local_compute)

        # 本地 LLM
        local_layout.addRow(QLabel("— 文本处理 (Ollama) —"))
        self._edit_local_llm_base = QLineEdit()
        self._edit_local_llm_base.setPlaceholderText("http://localhost:11434")
        local_layout.addRow("Ollama 地址:", self._edit_local_llm_base)

        self._edit_local_llm_model = QLineEdit()
        self._edit_local_llm_model.setPlaceholderText("qwen2.5:7b")
        local_layout.addRow("模型名称:", self._edit_local_llm_model)

        layout.addWidget(local_group)
        self._local_group = local_group

        layout.addStretch()

        # 用 ScrollArea 包装以防内容溢出
        scroll = QScrollArea()
        scroll.setWidget(widget)
        scroll.setWidgetResizable(True)
        return scroll

    # ==================== 快捷键选项卡 ====================

    def _create_hotkey_tab(self) -> QWidget:
        widget = QWidget()
        layout = QVBoxLayout(widget)

        group = QGroupBox("快捷键配置")
        form = QFormLayout(group)

        self._edit_hk_voice = QLineEdit()
        self._edit_hk_voice.setPlaceholderText("ctrl+shift+space")
        form.addRow("语音录入:", self._edit_hk_voice)

        self._edit_hk_assist = QLineEdit()
        self._edit_hk_assist.setPlaceholderText("ctrl+shift+enter")
        form.addRow("AI 辅助:", self._edit_hk_assist)

        self._edit_hk_translate = QLineEdit()
        self._edit_hk_translate.setPlaceholderText("ctrl+shift+t")
        form.addRow("快速翻译:", self._edit_hk_translate)

        hint = QLabel(
            "格式：使用 + 连接按键名称，如 ctrl+shift+space\n"
            "支持的修饰键：ctrl, shift, alt\n"
            "注意：修改后需要重启应用生效"
        )
        hint.setStyleSheet("color: #888; font-size: 11px;")
        form.addRow(hint)

        layout.addWidget(group)
        layout.addStretch()
        return widget

    # ==================== 语音录制选项卡 ====================

    def _create_voice_tab(self) -> QWidget:
        widget = QWidget()
        layout = QVBoxLayout(widget)

        group = QGroupBox("语音录制参数")
        form = QFormLayout(group)

        self._spin_sample_rate = QComboBox()
        self._spin_sample_rate.addItems(["8000", "16000", "22050", "44100"])
        form.addRow("采样率:", self._spin_sample_rate)

        self._spin_vad = QSpinBox()
        self._spin_vad.setRange(0, 3)
        self._spin_vad.setToolTip("0=最宽松, 3=最严格")
        form.addRow("VAD 灵敏度 (0-3):", self._spin_vad)

        self._spin_silence = QDoubleSpinBox()
        self._spin_silence.setRange(0.5, 5.0)
        self._spin_silence.setSingleStep(0.5)
        self._spin_silence.setSuffix(" 秒")
        form.addRow("静音超时:", self._spin_silence)

        layout.addWidget(group)
        layout.addStretch()
        return widget

    # ==================== UI 选项卡 ====================

    def _create_ui_tab(self) -> QWidget:
        widget = QWidget()
        layout = QVBoxLayout(widget)

        group = QGroupBox("界面设置")
        form = QFormLayout(group)

        self._combo_position = QComboBox()
        self._combo_position.addItems(["cursor", "center", "bottom_right"])
        labels = {"cursor": "跟随鼠标", "center": "屏幕中央", "bottom_right": "右下角"}
        form.addRow("浮窗位置:", self._combo_position)

        self._slider_opacity = QSlider(Qt.Orientation.Horizontal)
        self._slider_opacity.setRange(50, 100)
        self._slider_opacity.setTickInterval(10)
        form.addRow("浮窗透明度:", self._slider_opacity)

        self._combo_theme = QComboBox()
        self._combo_theme.addItems(["dark", "light"])
        form.addRow("主题:", self._combo_theme)

        layout.addWidget(group)
        layout.addStretch()
        return widget

    # ==================== 数据加载/保存 ====================

    def _load_values(self) -> None:
        """从配置加载当前值到控件"""
        c = self._config

        # AI 模式
        self._combo_mode.setCurrentText(c.get("ai_mode", "cloud"))

        # 云端 STT
        self._edit_stt_provider.setCurrentText(c.get("cloud.stt.provider", "openai"))
        self._edit_stt_key.setText(c.get("cloud.stt.api_key", ""))
        self._edit_stt_base.setText(c.get("cloud.stt.api_base", ""))
        self._edit_stt_model.setText(c.get("cloud.stt.model", "whisper-1"))
        self._edit_stt_lang.setText(c.get("cloud.stt.language", "zh"))

        # 云端 LLM
        self._edit_llm_provider.setCurrentText(c.get("cloud.llm.provider", "openai"))
        self._edit_llm_key.setText(c.get("cloud.llm.api_key", ""))
        self._edit_llm_base.setText(c.get("cloud.llm.api_base", ""))
        self._edit_llm_model.setText(c.get("cloud.llm.model", "gpt-4o-mini"))

        # 本地 STT
        self._combo_local_stt_model.setCurrentText(c.get("local.stt.model_size", "base"))
        self._combo_local_device.setCurrentText(c.get("local.stt.device", "cpu"))
        self._combo_local_compute.setCurrentText(c.get("local.stt.compute_type", "int8"))

        # 本地 LLM
        self._edit_local_llm_base.setText(c.get("local.llm.api_base", "http://localhost:11434"))
        self._edit_local_llm_model.setText(c.get("local.llm.model", "qwen2.5:7b"))

        # 快捷键
        self._edit_hk_voice.setText(c.get("hotkeys.voice_record", "ctrl+shift+space"))
        self._edit_hk_assist.setText(c.get("hotkeys.ai_assist", "ctrl+shift+enter"))
        self._edit_hk_translate.setText(c.get("hotkeys.quick_translate", "ctrl+shift+t"))

        # 语音
        sr = str(c.get("voice.sample_rate", 16000))
        idx = self._spin_sample_rate.findText(sr)
        if idx >= 0:
            self._spin_sample_rate.setCurrentIndex(idx)
        self._spin_vad.setValue(c.get("voice.vad_aggressiveness", 2))
        self._spin_silence.setValue(c.get("voice.silence_timeout", 1.5))

        # UI
        self._combo_position.setCurrentText(c.get("ui.overlay_position", "cursor"))
        self._slider_opacity.setValue(int(c.get("ui.overlay_opacity", 0.9) * 100))
        self._combo_theme.setCurrentText(c.get("ui.theme", "dark"))

        self._on_mode_changed(self._combo_mode.currentText())

    def _on_save(self) -> None:
        """保存设置"""
        c = self._config

        # AI 模式
        c.set("ai_mode", self._combo_mode.currentText())

        # 云端 STT
        c.set("cloud.stt.provider", self._edit_stt_provider.currentText())
        c.set("cloud.stt.api_key", self._edit_stt_key.text().strip())
        c.set("cloud.stt.api_base", self._edit_stt_base.text().strip())
        c.set("cloud.stt.model", self._edit_stt_model.text().strip())
        c.set("cloud.stt.language", self._edit_stt_lang.text().strip())

        # 云端 LLM
        c.set("cloud.llm.provider", self._edit_llm_provider.currentText())
        c.set("cloud.llm.api_key", self._edit_llm_key.text().strip())
        c.set("cloud.llm.api_base", self._edit_llm_base.text().strip())
        c.set("cloud.llm.model", self._edit_llm_model.text().strip())

        # 本地 STT
        c.set("local.stt.model_size", self._combo_local_stt_model.currentText())
        c.set("local.stt.device", self._combo_local_device.currentText())
        c.set("local.stt.compute_type", self._combo_local_compute.currentText())

        # 本地 LLM
        c.set("local.llm.api_base", self._edit_local_llm_base.text().strip())
        c.set("local.llm.model", self._edit_local_llm_model.text().strip())

        # 快捷键
        c.set("hotkeys.voice_record", self._edit_hk_voice.text().strip())
        c.set("hotkeys.ai_assist", self._edit_hk_assist.text().strip())
        c.set("hotkeys.quick_translate", self._edit_hk_translate.text().strip())

        # 语音
        c.set("voice.sample_rate", int(self._spin_sample_rate.currentText()))
        c.set("voice.vad_aggressiveness", self._spin_vad.value())
        c.set("voice.silence_timeout", self._spin_silence.value())

        # UI
        c.set("ui.overlay_position", self._combo_position.currentText())
        c.set("ui.overlay_opacity", self._slider_opacity.value() / 100.0)
        c.set("ui.theme", self._combo_theme.currentText())

        # 保存到文件
        c.save()

        log.info("设置已保存")
        QMessageBox.information(self, "提示", "设置已保存。部分设置（如快捷键）需要重启应用生效。")
        self.accept()

    def _on_mode_changed(self, mode: str) -> None:
        """切换 AI 模式时更新 UI 可见性"""
        is_cloud = mode == "cloud"
        self._cloud_group.setEnabled(is_cloud)
        self._local_group.setEnabled(not is_cloud)

    def _get_stylesheet(self) -> str:
        """获取暗色主题样式表"""
        return """
            QDialog {
                background-color: #1E1E2E;
                color: #CDD6F4;
            }
            QLabel {
                color: #CDD6F4;
            }
            QGroupBox {
                font-weight: bold;
                border: 1px solid #45475A;
                border-radius: 8px;
                margin-top: 12px;
                padding-top: 16px;
                color: #CDD6F4;
            }
            QGroupBox::title {
                subcontrol-origin: margin;
                left: 12px;
                padding: 0 6px;
            }
            QLineEdit, QComboBox, QSpinBox, QDoubleSpinBox {
                background-color: #313244;
                border: 1px solid #45475A;
                border-radius: 6px;
                padding: 6px 10px;
                color: #CDD6F4;
                min-height: 24px;
            }
            QLineEdit:focus, QComboBox:focus {
                border-color: #89B4FA;
            }
            QPushButton {
                background-color: #89B4FA;
                color: #1E1E2E;
                border: none;
                border-radius: 6px;
                padding: 8px 16px;
                font-weight: bold;
            }
            QPushButton:hover {
                background-color: #74C7EC;
            }
            QPushButton:pressed {
                background-color: #89DCEB;
            }
            QTabWidget::pane {
                border: 1px solid #45475A;
                border-radius: 8px;
                background-color: #1E1E2E;
            }
            QTabBar::tab {
                background-color: #313244;
                color: #CDD6F4;
                padding: 8px 16px;
                border-top-left-radius: 6px;
                border-top-right-radius: 6px;
                margin-right: 2px;
            }
            QTabBar::tab:selected {
                background-color: #45475A;
                color: #89B4FA;
            }
            QSlider::groove:horizontal {
                background: #45475A;
                height: 6px;
                border-radius: 3px;
            }
            QSlider::handle:horizontal {
                background: #89B4FA;
                width: 16px;
                height: 16px;
                margin: -5px 0;
                border-radius: 8px;
            }
            QScrollArea {
                border: none;
                background: transparent;
            }
        """
