"""LLM 文本处理模块

支持两种后端：
1. 云端 - OpenAI / DeepSeek API（兼容 OpenAI 接口格式）
2. 本地 - Ollama
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import TYPE_CHECKING

from src.ai.prompts import get_prompt
from src.utils.logger import log

if TYPE_CHECKING:
    from src.utils.config import AppConfig


class LLMBackend(ABC):
    """LLM 后端抽象基类"""

    @abstractmethod
    def process(self, text: str, action: str = "rewrite") -> str:
        """处理文本

        Args:
            text: 输入文本
            action: 操作类型（rewrite/translate/complete/grammar 等）

        Returns:
            处理后的文本
        """
        ...


class CloudLLM(LLMBackend):
    """云端 LLM - OpenAI / DeepSeek API"""

    def __init__(self, config: AppConfig) -> None:
        self._api_key = config.get("cloud.llm.api_key", "")
        self._api_base = config.get("cloud.llm.api_base", "https://api.openai.com/v1")
        self._model = config.get("cloud.llm.model", "gpt-4o-mini")

        if not self._api_key:
            log.warning("云端 LLM API Key 未配置")

        log.info(
            "云端 LLM 配置: model=%s, base=%s",
            self._model,
            self._api_base,
        )

    def process(self, text: str, action: str = "rewrite") -> str:
        """使用云端 LLM API 处理文本"""
        from openai import OpenAI

        if not self._api_key:
            raise RuntimeError("云端 LLM API Key 未配置，请在 config.yaml 中填写 cloud.llm.api_key")

        system_prompt, user_prompt = get_prompt(action, text)

        # 去掉 base_url 末尾的斜杠，避免生成双斜杠 URL
        base_url = self._api_base.rstrip("/")

        client = OpenAI(
            api_key=self._api_key,
            base_url=base_url,
            timeout=30.0,  # 30 秒超时
        )

        try:
            log.info("发送到云端 LLM (model=%s, action=%s)...", self._model, action)
            response = client.chat.completions.create(
                model=self._model,
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt},
                ],
                temperature=0.7,
                max_tokens=2048,
            )
            result = response.choices[0].message.content.strip()
            log.info("云端 LLM 结果: %s...", result[:100])
            return result
        except Exception as e:
            log.error("云端 LLM 处理失败: %s", e)
            raise


class LocalLLM(LLMBackend):
    """本地 LLM - Ollama"""

    def __init__(self, config: AppConfig) -> None:
        self._api_base = config.get("local.llm.api_base", "http://localhost:11434")
        self._model = config.get("local.llm.model", "qwen2.5:7b")

        log.info(
            "本地 LLM 配置: model=%s, base=%s",
            self._model,
            self._api_base,
        )

    def process(self, text: str, action: str = "rewrite") -> str:
        """使用 Ollama 本地 LLM 处理文本"""
        import httpx

        system_prompt, user_prompt = get_prompt(action, text)

        try:
            log.info("发送到本地 LLM (model=%s, action=%s)...", self._model, action)
            response = httpx.post(
                f"{self._api_base}/api/chat",
                json={
                    "model": self._model,
                    "messages": [
                        {"role": "system", "content": system_prompt},
                        {"role": "user", "content": user_prompt},
                    ],
                    "stream": False,
                    "options": {
                        "temperature": 0.7,
                        "num_predict": 2048,
                    },
                },
                timeout=60.0,
            )
            response.raise_for_status()
            data = response.json()
            result = data["message"]["content"].strip()
            log.info("本地 LLM 结果: %s...", result[:100])
            return result
        except httpx.ConnectError:
            log.error("无法连接 Ollama，请确保已启动 Ollama 服务")
            raise RuntimeError(
                "无法连接 Ollama 服务。请确保已安装并启动 Ollama (ollama serve)"
            )
        except Exception as e:
            log.error("本地 LLM 处理失败: %s", e)
            raise
