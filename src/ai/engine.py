"""AI 引擎统一接口

工厂模式管理本地和云端 AI 后端的切换。
提供统一的 speech_to_text 和 process_text 接口。
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from src.ai.llm import CloudLLM, LocalLLM, LLMBackend
from src.ai.stt import CloudSTT, LocalSTT, STTBackend
from src.utils.logger import log

if TYPE_CHECKING:
    from src.utils.config import AppConfig


class AIEngine:
    """AI 引擎 - 统一管理 STT 和 LLM 后端

    支持 cloud / local 模式切换，以及自动降级。
    """

    def __init__(self, config: AppConfig) -> None:
        self._config = config
        self._mode = config.get("ai_mode", "cloud")

        # 延迟初始化的后端实例
        self._cloud_stt: CloudSTT | None = None
        self._local_stt: LocalSTT | None = None
        self._cloud_llm: CloudLLM | None = None
        self._local_llm: LocalLLM | None = None

        log.info("AI 引擎已初始化，模式: %s", self._mode)

    @property
    def mode(self) -> str:
        return self._mode

    @mode.setter
    def mode(self, value: str) -> None:
        if value not in ("cloud", "local"):
            raise ValueError(f"无效模式: {value}")
        self._mode = value
        self._config.set("ai_mode", value)
        log.info("AI 模式已切换为: %s", value)

    def _get_stt(self) -> STTBackend:
        """获取当前模式的 STT 后端"""
        if self._mode == "cloud":
            if self._cloud_stt is None:
                self._cloud_stt = CloudSTT(self._config)
            return self._cloud_stt
        else:
            if self._local_stt is None:
                self._local_stt = LocalSTT(self._config)
            return self._local_stt

    def _get_llm(self) -> LLMBackend:
        """获取当前模式的 LLM 后端"""
        if self._mode == "cloud":
            if self._cloud_llm is None:
                self._cloud_llm = CloudLLM(self._config)
            return self._cloud_llm
        else:
            if self._local_llm is None:
                self._local_llm = LocalLLM(self._config)
            return self._local_llm

    def speech_to_text(
        self, audio_data: bytes, language: str | None = None
    ) -> str:
        """语音转文字

        Args:
            audio_data: WAV 格式的音频 bytes
            language: 识别语言（None 使用配置默认值）

        Returns:
            识别出的文本
        """
        stt = self._get_stt()
        try:
            text = stt.transcribe(audio_data, language=language)
            return text
        except Exception as e:
            # 自动降级：云端失败尝试本地
            if self._mode == "cloud":
                log.warning("云端 STT 失败，尝试本地降级: %s", e)
                try:
                    if self._local_stt is None:
                        self._local_stt = LocalSTT(self._config)
                    return self._local_stt.transcribe(audio_data, language=language)
                except Exception as fallback_e:
                    log.error("本地 STT 降级也失败: %s", fallback_e)
            raise

    def process_text(self, text: str, action: str = "rewrite") -> str:
        """AI 文本处理

        Args:
            text: 输入文本
            action: 操作类型 (rewrite/translate/complete/grammar 等)

        Returns:
            处理后的文本
        """
        llm = self._get_llm()
        try:
            result = llm.process(text, action=action)
            return result
        except Exception as e:
            # 自动降级：云端失败尝试本地
            if self._mode == "cloud":
                log.warning("云端 LLM 失败，尝试本地降级: %s", e)
                try:
                    if self._local_llm is None:
                        self._local_llm = LocalLLM(self._config)
                    return self._local_llm.process(text, action=action)
                except Exception as fallback_e:
                    log.error("本地 LLM 降级也失败: %s", fallback_e)
            raise

    def polish_text(self, raw_text: str) -> str:
        """润色文本：口语化 → 书面化

        Args:
            raw_text: 原始文本（可能是口语化的）

        Returns:
            润色后的文本
        """
        if len(raw_text) < 10:
            return raw_text

        try:
            return self.process_text(raw_text, action="polish")
        except Exception as e:
            log.warning("文本润色失败，返回原始文本: %s", e)
            return raw_text

    def reload_config(self) -> None:
        """重新加载配置（切换模式后调用）"""
        self._mode = self._config.get("ai_mode", "cloud")
        # 清空缓存的后端实例，下次使用时重新创建
        self._cloud_stt = None
        self._local_stt = None
        self._cloud_llm = None
        self._local_llm = None
        log.info("AI 引擎配置已重新加载，模式: %s", self._mode)
