"""ForAI 配置管理模块"""

import copy
import sys
from pathlib import Path
from typing import Any

import yaml

from src.utils.logger import log


def _get_app_dir() -> Path:
    """获取应用所在目录（兼容 PyInstaller 打包）

    - 打包后：exe 所在目录
    - 开发时：项目根目录（main.py 所在目录）
    """
    if getattr(sys, "frozen", False):
        # PyInstaller 打包后，sys.executable 是 exe 路径
        return Path(sys.executable).parent
    # 开发模式：返回当前工作目录
    return Path.cwd()


# 默认配置（与 config.yaml 结构一致）
DEFAULT_CONFIG: dict[str, Any] = {
    "ai_mode": "cloud",
    "cloud": {
        "stt": {
            "provider": "openai",
            "api_key": "",
            "api_base": "https://api.openai.com/v1",
            "model": "whisper-1",
            "language": "zh",
        },
        "llm": {
            "provider": "openai",
            "api_key": "",
            "api_base": "https://api.openai.com/v1",
            "model": "gpt-4o-mini",
        },
    },
    "local": {
        "stt": {
            "model_size": "base",
            "device": "cpu",
            "compute_type": "int8",
            "language": "zh",
        },
        "llm": {
            "provider": "ollama",
            "api_base": "http://localhost:11434",
            "model": "qwen2.5:7b",
        },
    },
    "hotkeys": {
        "voice_record": "ctrl+shift+space",
        "ai_assist": "alt+q",
        "quick_translate": "alt+t",
    },
    "voice": {
        "sample_rate": 16000,
        "channels": 1,
        "chunk_size": 1024,
        "vad_aggressiveness": 2,
        "silence_timeout": 1.5,
    },
    "ui": {
        "overlay_opacity": 0.9,
        "overlay_position": "cursor",
        "theme": "dark",
    },
}

# 配置文件搜索路径（优先找 exe/项目目录下的，再找用户目录）
CONFIG_PATHS = [
    _get_app_dir() / "config.yaml",
    Path.home() / ".forai" / "config.yaml",
]


def _deep_merge(base: dict, override: dict) -> dict:
    """深度合并两个字典，override 覆盖 base"""
    result = copy.deepcopy(base)
    for key, value in override.items():
        if key in result and isinstance(result[key], dict) and isinstance(value, dict):
            result[key] = _deep_merge(result[key], value)
        else:
            result[key] = copy.deepcopy(value)
    return result


class AppConfig:
    """应用配置单例"""

    _instance: "AppConfig | None" = None
    _data: dict[str, Any]
    _config_path: Path | None

    def __new__(cls) -> "AppConfig":
        if cls._instance is None:
            cls._instance = super().__new__(cls)
            cls._instance._data = copy.deepcopy(DEFAULT_CONFIG)
            cls._instance._config_path = None
        return cls._instance

    def load(self, path: Path | None = None) -> None:
        """从文件加载配置"""
        if path and path.exists():
            self._load_from(path)
            return

        for candidate in CONFIG_PATHS:
            if candidate.exists():
                self._load_from(candidate)
                return

        # 未找到配置文件，自动在 exe/项目目录下生成一份模板
        log.warning("未找到配置文件，自动生成默认配置...")
        self._config_path = CONFIG_PATHS[0]
        self.save()

    def _load_from(self, path: Path) -> None:
        try:
            with open(path, "r", encoding="utf-8") as f:
                user_config = yaml.safe_load(f) or {}
            self._data = _deep_merge(DEFAULT_CONFIG, user_config)
            self._config_path = path
            log.info("已加载配置: %s", path)
        except Exception as e:
            log.error("加载配置失败: %s - %s", path, e)

    def save(self, path: Path | None = None) -> None:
        """保存配置到文件"""
        save_path = path or self._config_path or CONFIG_PATHS[0]
        save_path.parent.mkdir(parents=True, exist_ok=True)
        try:
            with open(save_path, "w", encoding="utf-8") as f:
                yaml.dump(
                    self._data,
                    f,
                    default_flow_style=False,
                    allow_unicode=True,
                    sort_keys=False,
                )
            log.info("配置已保存: %s", save_path)
        except Exception as e:
            log.error("保存配置失败: %s", e)

    def get(self, key_path: str, default: Any = None) -> Any:
        """通过点号路径获取配置值，如 'cloud.stt.api_key'"""
        keys = key_path.split(".")
        value = self._data
        for k in keys:
            if isinstance(value, dict) and k in value:
                value = value[k]
            else:
                return default
        return value

    def set(self, key_path: str, value: Any) -> None:
        """通过点号路径设置配置值"""
        keys = key_path.split(".")
        data = self._data
        for k in keys[:-1]:
            if k not in data or not isinstance(data[k], dict):
                data[k] = {}
            data = data[k]
        data[keys[-1]] = value

    @property
    def data(self) -> dict[str, Any]:
        return self._data

    @classmethod
    def reset(cls) -> None:
        """重置单例（用于测试）"""
        cls._instance = None
