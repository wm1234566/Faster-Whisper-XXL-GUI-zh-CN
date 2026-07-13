# Faster Whisper XXL GUI 中文版

![AMOLED主题截图](AMOLEDThemeScreenshot.png)

Faster Whisper XXL GUI 是一个桌面图形界面程序，用于 **Faster Whisper** 语音转文字引擎，支持本地文件和 YouTube 视频转录、VAD 语音检测、说话人分离等功能。

**本项目基于 [cbro33/Faster-Whisper-XXL-GUI](https://github.com/cbro33/Faster-Whisper-XXL-GUI) 原版，主要改进：**

- **新增 Python 后端** — 支持 RTX 50 系列（Blackwell）显卡，解决原版 exe 捆绑 PyTorch 2.2.2 不兼容 Blackwell CUDA 内核的问题
- **说话人分离精度优化** — 基于逐词时间戳和说话人 turn 边界切分，实现按说话人分段
- **中文界面汉化** — 完整中文化
- **完整参数文档** — 内置各场景推荐参数

## 功能特性

- 本地文件转录（音频/视频拖放支持）
- YouTube 视频下载并转录（仅音频或完整视频）
- 多种输出格式（SRT、VTT、JSON、TXT、TSV、LRC）
- VAD 语音活动检测（过滤静音段，提高准确率）
- **说话人分离**（多人对话中区分不同说话人）
- Python 后端模式（兼容 RTX 50 系列 Blackwell 显卡）
- 模型管理器（下载 Hugging Face 模型、本地导入、转换）
- 音频预处理（增益调节、响度均衡）
- 浅色/深色/AMOLED 主题切换
- 设置持久化
- 批量转录（支持多个文件和文件夹）

## 快速开始

### 下载预编译版本（推荐）

从 [Releases](https://github.com/wm1234566/Faster-Whisper-XXL-GUI-zh-CN/releases) 下载最新 `.exe` 文件，直接运行即可。❌还没打包，有需要我可以打个包

### 从源代码运行

1. 安装 **Python 3.10 - 3.12**
2. 克隆仓库并安装依赖：
```bash
git clone https://github.com/wm1234566/Faster-Whisper-XXL-GUI-zh-CN.git
cd Faster-Whisper-XXL-GUI-zh-CN
pip install -r requirements.txt
```
3. 如果需要进行 Transformers → CTranslate2 模型转换：
```bash
pip install ctranslate2 transformers[torch] safetensors sentencepiece
```
4. 启动：
```bash
python src/faster-whisper-xxl-gui.py
```

### RTX 50 系列（Blackwell）显卡额外步骤

如果你的显卡是 **RTX 5060 / 5070 / 5080 / 5090**，需要安装 CUDA 12.8 版本的 PyTorch 以启用 Python 后端：

```bash
pip uninstall -y torch torchvision torchaudio
pip install torch==2.7.0+cu128 torchvision==0.22.0+cu128 torchaudio==2.7.0+cu128 \
  --index-url https://download.pytorch.org/whl/cu128
pip install faster-whisper pyannote.audio soundfile
```

然后在 GUI 中勾选 **"使用 Python 后端"** 复选框。

### 说话人分离的 Hugging Face 认证

说话人分离模型 `pyannote/speaker-diarization-3.1` 是受限模型，需要：

1. 访问 https://hf.co/pyannote/speaker-diarization-3.1 → 点击 **Accept** 接受协议
2. 同样接受 `pyannote/segmentation-3.0` 和 `pyannote/speaker-diarization-community-1`
3. 在 https://hf.co/settings/tokens 创建 Access Token
4. 设置环境变量 `HF_TOKEN=hf_xxxxx`

## 参数说明

### 模型选择

| 模型 | 推荐场景 | 速度 | 显存占用 |
|---|---|---|---|
| `large-v3-turbo` | **日常默认**（视频、多语言、ASMR 等） | ⭐⭐⭐⭐⭐ | ~3GB |
| `large-v3` | **高精度需求**（专业字幕、低质量音频） | ⭐⭐⭐ | ~5GB |
| `distil-large-v3` | **快速处理**（长音频、实时场景） | ⭐⭐⭐⭐⭐⭐ | ~2GB |
| `medium` | 低配 GPU 或纯 CPU | ⭐⭐⭐⭐ | ~1.5GB |
| `small` / `base` / `tiny` | 老设备或快速测试 | 较快~极快 | <1GB |

### 高级参数

| 参数 | 默认值 | 说明 | 推荐值 |
|---|---|---|---|
| **束大小 (beam_size)** | 5 | 搜索宽度。越大越精确但越慢 | 5（均衡），8（追求质量） |
| **最佳候选数 (best_of)** | 5 | 温度>0 时保留的候选项数 | 5，无需更改 |
| **耐心值 (patience)** | 1.0 | 束搜索耐心因子。>1 探索更多路径 | 1.0，1.5（更准但慢 30%） |
| **温度 (temperature)** | 0.0 | 采样温度。0 为确定性输出 | 0.0 保留默认 |
| **初始提示** | 空 | 引导模型的上下文文本 | 输入专业术语、说话人姓名等 |

### VAD（语音活动检测）

| 参数 | 默认值 | 说明 | 推荐值 |
|---|---|---|---|
| **VAD 方法** | `pyannote_v3` | 推荐 `pyannote_v3`（更准）或 `silero`（更快） | `pyannote_v3` |
| **VAD 阈值** | 0.4 | 0~1，越低越敏感（保留更多片段） | 0.4，嘈杂音频降至 0.2~0.3 |
| **最小语音时长** | 200ms | 低于此时长当作噪音过滤 | 200ms，ASMR/短促耳语降至 100ms |
| **VAD 设备** | Auto | CPU 或 CUDA。显存 ≤8GB 自动 CPU | CUDA（有余量），<8GB 建议 CPU |

### 说话人分离

| 参数 | 说明 | 推荐值 |
|---|---|---|
| **后端** | `pyannote_v3.1` / `v3.0` / `reverb` | `pyannote_v3.1` |
| **设备** | CUDA / CPU | CPU（节省显存），RTX 50 系列勾选"使用 Python 后端" |
| **固定说话人** | 已知人数时直接填入 | 设为确切人数，设为 0 禁用 |
| **最小/最多说话人** | 未知人数时的搜索范围 | 日常 1~3，多人 2~6 |

## 各类视频推荐参数

| 视频类型 | 模型 | 语言 | 说话人分离 | VAD | 束大小 | 说明 |
|---|---|---|---|---|---|---|
| **ASMR / 单人朗读** | `large-v3-turbo` | 指定语言 | **关闭** | 可选（阈值 0.25） | 5 | 单人不需分离 |
| **单人演讲 / 教学** | `large-v3-turbo` | 指定语言 | 关闭 | pyannote | 5 | 减少停顿处无效字幕 |
| **双人对话（播客/访谈）** | `large-v3-turbo` | 指定语言 | 开启，最小 2 最多 2 | pyannote | 5~8 | 固定 2 人最准确 |
| **多人对话（综艺/会议）** | `large-v3` | 指定语言 | 开启，最小 2 最多 5 | pyannote | 5 | 用 v3 提高准确率 |
| **日语/英语 AV** | `large-v3-turbo` | 指定语言 | 开启，最小 2 最多 3 | pyannote | 5 | 指定语言比 auto 准很多 |
| **多语言视频（中英混合）** | `large-v3` | `auto` | 可选 | pyannote | 8 | auto 模式用更大束补偿精度 |
| **低质量录音 / 嘈杂** | `large-v3` | 指定语言 | 可选 | pyannote 阈值 0.2~0.3 | 8 | 降低阈值 + 加大束大小 |

## 与原版的区别

| 维度 | 原版 (cbro33) | 本中文版 |
|---|---|---|
| **语言** | 英文 | **中文** |
| **RTX 50 系列支持** | ❌ 仅 RTX 40 及以下 | ✅ 支持 Blackwell (RTX 5060~5090) |
| **转录引擎** | 仅 exe 模式 | exe 模式 + **Python 后端模式** |
| **说话人分离精度** | 按 segment 中点匹配 | **逐词时间戳 + 说话人 turn 边界切分** |
| **音频预处理** | 每次生成临时 wav | **相同参数复用已有 wav** |
| **原视频保护** | 有 bug 会误删源文件 | ✅ 已修复源文件删除 bug |
| **文档** | 英文 WIKI | 中文 README + WIKI |

## 依赖安装

```bash
pip install -r requirements.txt
```

### 完整依赖列表

```
PyQt6
faster-whisper
ctranslate2
pyannote.audio
soundfile
huggingface_hub
yt-dlp
```

## 使用说明

1. 在 **文件** 选项卡中添加要转录的文件（支持拖放）
2. 在 **全局设置** 中选择模型、语言、输出格式
3. 根据需要调整 **高级**、**VAD**、**音频预处理** 参数
4. 多人对话时在 **VAD** 选项卡中开启说话人分离
5. RTX 50 系列显卡勾选 **"使用 Python 后端"**
6. 点击 **运行** 开始转录

## 许可证

本项目使用 [GNU GPL 3](https://www.gnu.org/licenses/gpl-3.0.html)。