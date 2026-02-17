"""语音录制模块

使用 pyaudio 录制麦克风音频，支持 VAD（语音活动检测）自动停止。
输出为 WAV 格式的 bytes，可直接发送给语音识别引擎。
"""

from __future__ import annotations

import io
import struct
import threading
import wave
from typing import TYPE_CHECKING

import numpy as np

from src.utils.logger import log

if TYPE_CHECKING:
    from src.utils.config import AppConfig

# pyaudio 延迟导入（某些环境可能未安装）
try:
    import pyaudio

    PYAUDIO_AVAILABLE = True
except ImportError:
    PYAUDIO_AVAILABLE = False
    log.warning("pyaudio 未安装，语音录制功能不可用")

# webrtcvad 延迟导入
try:
    import webrtcvad

    VAD_AVAILABLE = True
except ImportError:
    VAD_AVAILABLE = False
    log.warning("webrtcvad 未安装，VAD 功能不可用")


class VoiceRecorder:
    """语音录制器

    支持两种模式：
    1. 手动模式：调用 start_recording / stop_recording 控制
    2. VAD 模式：自动检测静音并停止录音
    """

    def __init__(self, config: AppConfig) -> None:
        self._config = config
        self._sample_rate = config.get("voice.sample_rate", 16000)
        self._channels = config.get("voice.channels", 1)
        self._chunk_size = config.get("voice.chunk_size", 1024)
        self._vad_aggressiveness = config.get("voice.vad_aggressiveness", 2)
        self._silence_timeout = config.get("voice.silence_timeout", 1.5)

        self._pa: pyaudio.PyAudio | None = None
        self._stream = None
        self._is_recording = False
        self._audio_frames: list[bytes] = []
        self._record_thread: threading.Thread | None = None
        self._stop_event = threading.Event()

        # VAD
        self._vad = None
        if VAD_AVAILABLE:
            try:
                self._vad = webrtcvad.Vad(self._vad_aggressiveness)
            except Exception as e:
                log.warning("VAD 初始化失败: %s", e)

        log.info(
            "语音录制器已初始化: rate=%d, channels=%d, vad=%s",
            self._sample_rate,
            self._channels,
            "启用" if self._vad else "禁用",
        )

    def _ensure_pyaudio(self) -> bool:
        """确保 pyaudio 实例已创建"""
        if not PYAUDIO_AVAILABLE:
            return False
        if self._pa is None:
            try:
                self._pa = pyaudio.PyAudio()
            except Exception as e:
                log.error("PyAudio 初始化失败: %s", e)
                return False
        return True

    def start_recording(self) -> bool:
        """开始录音，返回是否成功"""
        if self._is_recording:
            log.warning("已在录音中")
            return False

        if not self._ensure_pyaudio():
            log.error("无法启动录音：PyAudio 不可用")
            return False

        self._audio_frames = []
        self._stop_event.clear()
        self._is_recording = True

        try:
            self._stream = self._pa.open(
                format=pyaudio.paInt16,
                channels=self._channels,
                rate=self._sample_rate,
                input=True,
                frames_per_buffer=self._chunk_size,
            )
        except Exception as e:
            log.error("打开音频流失败: %s", e)
            self._is_recording = False
            return False

        # 在后台线程中录音
        self._record_thread = threading.Thread(
            target=self._recording_loop, daemon=True
        )
        self._record_thread.start()
        log.info("录音已开始")
        return True

    def stop_recording(self) -> bytes | None:
        """停止录音，返回 WAV 格式的音频数据"""
        if not self._is_recording:
            return None

        self._stop_event.set()
        self._is_recording = False

        # 等待录音线程结束
        if self._record_thread and self._record_thread.is_alive():
            self._record_thread.join(timeout=2.0)

        # 关闭流
        if self._stream:
            try:
                self._stream.stop_stream()
                self._stream.close()
            except Exception:
                pass
            self._stream = None

        if not self._audio_frames:
            log.warning("无录音数据")
            return None

        # 合并音频帧并转为 WAV
        wav_data = self._frames_to_wav(self._audio_frames)
        duration = len(self._audio_frames) * self._chunk_size / self._sample_rate
        log.info("录音结束，时长: %.1f 秒", duration)
        return wav_data

    def _recording_loop(self) -> None:
        """录音循环（在后台线程中运行）"""
        silence_frames = 0
        # VAD 需要固定帧长：10ms / 20ms / 30ms
        vad_frame_duration_ms = 30
        vad_frame_size = int(self._sample_rate * vad_frame_duration_ms / 1000)
        max_silence_frames = int(
            self._silence_timeout * 1000 / vad_frame_duration_ms
        )

        while not self._stop_event.is_set():
            try:
                data = self._stream.read(self._chunk_size, exception_on_overflow=False)
                self._audio_frames.append(data)

                # VAD 检测静音
                if self._vad and len(data) >= vad_frame_size * 2:
                    # 取前 vad_frame_size 个样本进行检测
                    vad_data = data[: vad_frame_size * 2]
                    try:
                        is_speech = self._vad.is_speech(vad_data, self._sample_rate)
                        if is_speech:
                            silence_frames = 0
                        else:
                            silence_frames += 1
                            if silence_frames >= max_silence_frames:
                                log.info("VAD 检测到静音超时，自动停止录音")
                                self._stop_event.set()
                                break
                    except Exception:
                        pass  # VAD 检测失败时继续录音

            except Exception as e:
                if not self._stop_event.is_set():
                    log.error("录音读取失败: %s", e)
                break

    def _frames_to_wav(self, frames: list[bytes]) -> bytes:
        """将原始 PCM 帧转为 WAV 格式 bytes"""
        buf = io.BytesIO()
        with wave.open(buf, "wb") as wf:
            wf.setnchannels(self._channels)
            wf.setsampwidth(2)  # 16-bit = 2 bytes
            wf.setframerate(self._sample_rate)
            wf.writeframes(b"".join(frames))
        return buf.getvalue()

    def get_audio_level(self, data: bytes) -> float:
        """计算音频片段的音量级别 (0.0 - 1.0)"""
        try:
            samples = np.frombuffer(data, dtype=np.int16)
            if len(samples) == 0:
                return 0.0
            rms = np.sqrt(np.mean(samples.astype(np.float32) ** 2))
            # 归一化到 0-1，32768 是 16bit 最大值
            return min(1.0, rms / 32768.0 * 4)
        except Exception:
            return 0.0

    def cleanup(self) -> None:
        """清理资源"""
        if self._is_recording:
            self.stop_recording()
        if self._pa:
            try:
                self._pa.terminate()
            except Exception:
                pass
            self._pa = None
