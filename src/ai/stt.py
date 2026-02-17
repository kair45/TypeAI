"""语音识别 (Speech-to-Text) 模块

支持两种后端：
1. 云端 - OpenAI Whisper API
2. 本地 - faster-whisper (离线)
"""

from __future__ import annotations

import io
import tempfile
from abc import ABC, abstractmethod
from pathlib import Path
from typing import TYPE_CHECKING

from src.utils.logger import log

if TYPE_CHECKING:
    from src.utils.config import AppConfig


class STTBackend(ABC):
    """语音识别后端抽象基类"""

    @abstractmethod
    def transcribe(self, audio_data: bytes, language: str = "zh") -> str:
        """将音频数据转为文本

        Args:
            audio_data: WAV 格式的音频 bytes
            language: 识别语言代码

        Returns:
            识别出的文本
        """
        ...


class CloudSTT(STTBackend):
    """云端语音识别 - OpenAI Whisper API"""

    def __init__(self, config: AppConfig) -> None:
        self._api_key = config.get("cloud.stt.api_key", "")
        self._api_base = config.get("cloud.stt.api_base", "https://api.openai.com/v1")
        self._model = config.get("cloud.stt.model", "whisper-1")
        self._default_lang = config.get("cloud.stt.language", "zh")

        if not self._api_key:
            log.warning("云端 STT API Key 未配置")

    def transcribe(self, audio_data: bytes, language: str | None = None) -> str:
        """使用 OpenAI Whisper API 进行语音识别"""
        from openai import OpenAI

        if not self._api_key:
            raise RuntimeError("云端 STT API Key 未配置，请在 config.yaml 中填写 cloud.stt.api_key")

        lang = language or self._default_lang
        base_url = self._api_base.rstrip("/")

        client = OpenAI(api_key=self._api_key, base_url=base_url, timeout=30.0)

        # OpenAI API 需要文件对象
        audio_file = io.BytesIO(audio_data)
        audio_file.name = "recording.wav"

        try:
            log.info("发送音频到云端 STT (model=%s, lang=%s)...", self._model, lang)
            response = client.audio.transcriptions.create(
                model=self._model,
                file=audio_file,
                language=lang,
                response_format="text",
            )
            text = str(response).strip()
            log.info("云端 STT 结果: %s", text[:100])
            return text
        except Exception as e:
            log.error("云端 STT 失败: %s", e)
            raise


class LocalSTT(STTBackend):
    """本地语音识别 - faster-whisper"""

    def __init__(self, config: AppConfig) -> None:
        self._model_size = config.get("local.stt.model_size", "base")
        self._device = config.get("local.stt.device", "cpu")
        self._compute_type = config.get("local.stt.compute_type", "int8")
        self._default_lang = config.get("local.stt.language", "zh")
        self._model = None
        log.info(
            "本地 STT 配置: model=%s, device=%s, compute=%s",
            self._model_size,
            self._device,
            self._compute_type,
        )

    def _ensure_model(self) -> None:
        """懒加载模型"""
        if self._model is not None:
            return

        try:
            from faster_whisper import WhisperModel

            log.info("加载 faster-whisper 模型: %s ...", self._model_size)
            self._model = WhisperModel(
                self._model_size,
                device=self._device,
                compute_type=self._compute_type,
            )
            log.info("faster-whisper 模型已加载")
        except ImportError:
            raise RuntimeError(
                "faster-whisper 未安装。请运行: pip install faster-whisper"
            )
        except Exception as e:
            log.error("加载 faster-whisper 模型失败: %s", e)
            raise

    def transcribe(self, audio_data: bytes, language: str | None = None) -> str:
        """使用 faster-whisper 进行本地语音识别"""
        self._ensure_model()
        lang = language or self._default_lang

        # faster-whisper 需要文件路径或 numpy array
        # 最简单的方式是写入临时文件
        with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as tmp:
            tmp.write(audio_data)
            tmp_path = tmp.name

        try:
            log.info("本地 STT 识别中 (lang=%s)...", lang)
            segments, info = self._model.transcribe(
                tmp_path,
                language=lang,
                beam_size=5,
                vad_filter=True,
            )
            text = "".join(segment.text for segment in segments).strip()
            log.info(
                "本地 STT 结果 (lang=%s, prob=%.2f): %s",
                info.language,
                info.language_probability,
                text[:100],
            )
            return text
        except Exception as e:
            log.error("本地 STT 失败: %s", e)
            raise
        finally:
            try:
                Path(tmp_path).unlink()
            except Exception:
                pass
