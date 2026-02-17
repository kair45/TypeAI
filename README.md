# ForAI - 系统级 AI 输入助手

一款 Windows 系统级 AI 输入助手，支持语音转文字和文本智能润色，可在微信、QQ、浏览器等任意应用中使用。

## 功能

| 快捷键 | 功能 | 说明 |
|--------|------|------|
| `Ctrl+Shift+Space` | 语音输入 | 按住说话，松开自动识别、润色并粘贴 |
| `Alt+Q` | AI 润色 | 选中文本后按下，自动将口语化内容提炼为书面表达 |
| `Alt+T` | 快速翻译 | 选中文本后按下，中英互译 |

**核心特点：**
- 语音输入完成后**自动润色**，去除口头禅和冗余，输出流畅的书面文本
- 支持**云端**（OpenAI / DeepSeek / SiliconFlow）和**本地**（Ollama + faster-whisper）双模式
- 云端不可用时自动降级到本地

## 快速开始

### 方式一：直接运行 EXE（推荐）

1. 从 [Releases](https://github.com/kair45/TypeAI/releases) 下载最新版本
2. 解压后用文本编辑器打开 `config.yaml`，填入 API Key：

```yaml
cloud:
  stt:
    api_key: "sk-你的密钥"
    api_base: https://api.siliconflow.cn/v1/
    model: TeleAI/TeleSpeechASR
  llm:
    api_key: "sk-你的密钥"
    api_base: https://api.siliconflow.cn/v1/
    model: deepseek-ai/DeepSeek-V3.2
```

3. 双击 `ForAI.exe` 启动
4. 程序在系统托盘运行（右下角蓝色 **F** 图标），右键可退出

### 方式二：从源码运行

```bash
# 1. 克隆项目
git clone https://github.com/kair45/TypeAI.git
cd TypeAI

# 2. 安装依赖
pip install -r requirements.txt

# 3. 编辑配置文件，填入 API Key
# 编辑 config.yaml

# 4. 启动
python main.py
```

> **注意**：`pyaudio` 在 Windows 上可能需要额外安装：
> ```bash
> pip install pipwin && pipwin install pyaudio
> ```

## 打包为 EXE

将项目打包为独立的 `.exe`，用户无需安装 Python，双击即可使用。

### 1. 安装打包工具

```bash
pip install pyinstaller
```

### 2. 执行打包

在项目根目录运行：

```bash
pyinstaller --noconfirm --onefile --noconsole --name ForAI --add-data "config.yaml;." --hidden-import pynput.keyboard._win32 --hidden-import pynput.mouse._win32 main.py
```

参数说明：
- `--onefile`：打包为单个 exe 文件
- `--noconsole`：隐藏控制台窗口（托盘应用不需要）
- `--add-data "config.yaml;."`：将默认配置文件打包进去
- `--hidden-import`：pynput 在 Windows 上的隐式依赖

### 3. 分发

打包完成后 `dist/` 目录下生成 `ForAI.exe`。将以下文件放在同一文件夹分发：

```
ForAI/
├── ForAI.exe          ← 主程序
└── config.yaml        ← 配置文件（用户编辑填入 API Key）
```

> 如果用户没有 `config.yaml`，程序首次启动会自动生成一份默认配置模板。

## 配置说明

`config.yaml` 完整配置：

```yaml
# AI 模式：cloud（云端）或 local（本地）
ai_mode: cloud

# 云端配置
cloud:
  stt:
    api_key: ""                              # 语音识别 API Key
    api_base: https://api.siliconflow.cn/v1/ # API 地址
    model: TeleAI/TeleSpeechASR              # 语音模型
    language: zh                             # 识别语言
  llm:
    api_key: ""                              # 文本处理 API Key
    api_base: https://api.siliconflow.cn/v1/ # API 地址
    model: deepseek-ai/DeepSeek-V3.2         # LLM 模型

# 本地配置（需安装 Ollama 和 faster-whisper）
local:
  stt:
    model_size: base    # whisper 模型大小：tiny/base/small/medium/large
    device: cpu         # 设备：cpu/cuda
    compute_type: int8  # 计算类型
    language: zh
  llm:
    api_base: http://localhost:11434  # Ollama 地址
    model: qwen2.5:7b                # 本地模型

# 快捷键
hotkeys:
  voice_record: ctrl+shift+space  # 语音录入
  ai_assist: alt+q                # AI 润色
  quick_translate: alt+t          # 快速翻译

# 语音录入参数
voice:
  sample_rate: 16000
  channels: 1
  chunk_size: 1024
  vad_aggressiveness: 2    # VAD 灵敏度 0-3
  silence_timeout: 1.5     # 静音多久自动停止（秒）

# UI 设置
ui:
  overlay_opacity: 0.9           # 浮窗透明度
  overlay_position: cursor       # 浮窗位置：cursor/center/bottom_right
  theme: dark
```

## 本地模式配置

如果不想使用云端 API，可以切换为本地模式：

1. 安装 [Ollama](https://ollama.com/) 并下载模型：
```bash
ollama pull qwen2.5:7b
```

2. 修改 `config.yaml`：
```yaml
ai_mode: local
```

3. （可选）安装 faster-whisper GPU 加速：
```bash
pip install faster-whisper[cuda]
```

## 项目结构

```
ForAI/
├── main.py                   # 程序入口
├── config.yaml               # 用户配置
├── requirements.txt          # Python 依赖
└── src/
    ├── app.py                # 应用主类
    ├── ui/
    │   ├── tray.py           # 系统托盘
    │   ├── overlay.py        # 浮窗提示
    │   └── settings.py       # 设置面板
    ├── core/
    │   ├── hotkey.py         # 全局快捷键
    │   ├── voice.py          # 语音录制
    │   ├── text_injector.py  # 文本注入（剪贴板 + Ctrl+V）
    │   └── clipboard.py      # 剪贴板管理
    ├── ai/
    │   ├── engine.py         # AI 引擎统一接口
    │   ├── stt.py            # 语音识别
    │   ├── llm.py            # LLM 文本处理
    │   └── prompts.py        # Prompt 模板
    └── utils/
        ├── config.py         # 配置管理
        └── logger.py         # 日志
```

## 常见问题

**Q: 杀毒软件报毒？**
PyInstaller 打包的 exe 可能被误报，添加信任即可。

**Q: 双击 exe 没反应？**
检查 `config.yaml` 是否和 exe 在同一目录。程序启动后在系统托盘运行，不会弹出窗口。

**Q: AI 润色卡住不动？**
检查 `config.yaml` 中的 `api_key` 是否已正确填写。空 Key 会导致请求超时。

**Q: 选中文本后按 Alt+Q 提示"未选中文本"？**
请先用鼠标选中文本，等待约 0.5 秒后再按快捷键。部分应用（如某些游戏）不支持模拟 Ctrl+C。

## 许可证

MIT License
