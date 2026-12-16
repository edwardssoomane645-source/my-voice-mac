# 安装与检查

在本机解压后把终端切到包含 `SKILL.md` 的 `my-voice-mac` 目录。Codex 可以直接按这个文件工作，无须全局安装。首次对话无需朋友自己输命令。

## 先做本机检查

```sh
uname -m
sw_vers -productVersion
command -v python3.12
command -v ffmpeg
df -h "$HOME"
```

只支持苹果芯片 Mac 的原生 arm64 进程。Python 选 3.12。若系统缺少，先看用户是否已有 uv、Homebrew 或 Python.org 解释器。说明后取得同意，任选一条已有路径。不主动安装工具管理器，不用 sudo，不改全局 Python。若用户用 uv，运行 `uv python install 3.12` 后用 `uv python find 3.12` 找原生解释器。若已使用 Homebrew，可用 `brew install python@3.12`，并用 `"$(brew --prefix python@3.12)/bin/python3.12"` 调用。

下文假定命令为 `python3.12`。没有 FFmpeg 时 WAV 仍可用，macOS 自带的 afconvert 也能解码常见音频。需要读取视频或检查 LUFS 时优先使用 FFmpeg。若缺少，先征得同意再通过已有包管理器安装。未测响度时明确告知。

```sh
export MY_VOICE_HOME="$HOME/MyVoiceMac"
python3.12 scripts/setup.py doctor
```

用户可在第一次操作时更换 `MY_VOICE_HOME`。以后每次命令都沿用同一目录，不能直接搬移已安装的 Python 环境。模型 4.96 GB，另需依赖和临时空间。第一次建议预留至少 12 GiB，核查内存和磁盘后再装。小内存机器先关掉其他重负载应用，做一条短样。不承诺所有 Mac 的性能或音质一致。

## 环境与模型分开安装

先解释联网范围。仅从 PyPI 下载依赖，从 [OpenBMB 的官方模型仓库](https://huggingface.co/openbmb/VoxCPM2) 取公开文件。脚本无需填任何服务密钥，不会上传原始音频。等用户同意后执行。

```sh
python3.12 scripts/setup.py install
python3.12 scripts/setup.py fetch
python3.12 scripts/setup.py verify
python3.12 scripts/setup.py doctor
```

首次安装使用项目私有的 `runtime-312`。命令有失败就停下来定位，不需要重新执行已成功的步骤。模型文件名、固定修订和 SHA-256 见 `scripts/weights.json`。所有组件校验通过才可开始推理。推理脚本设置 Hugging Face 和 Transformers 离线模式。

已有相同模型时，可用 `export MY_VOICE_WEIGHTS="/本机已有的模型目录"`，跳过 fetch，直接 verify。该目录只读。想下载到项目时先取消该变量。已验证的参考依赖见 `scripts/tested-mac-py312.txt`，它作为 pip 的版本约束。锁定的二进制包与较老的 macOS 不兼容时，说明风险，经同意可尝试 `python3.12 scripts/setup.py install --flexible`。该路径只固定 VoxCPM 版本，需要重新做短样回归。

## 常见阻塞

- 当前环境看不到 Metal 时，先核实原生终端。在运行隔离环境的 Codex 中，必要时按权限要求申请本次本机推理，不能改系统安全设置。不要悄悄切到云端。
- 模型下载中断可在查明网络问题后重跑 fetch，已有文件会核验。若出现同名不同校验值，保留该文件，改用新目录或请本人指定可信副本。大文件下载允许手动从官方仓库对应修订取得原件，不能用 Git LFS 占位文件。
- 音频打不开先尝试用户提供的原始 WAV、M4A 或转换副本。不可改动原件。缺少依赖优先检查使用的是否为 `$MY_VOICE_HOME/runtime-312/bin/python`。
- 个人录音和输出位于 `profiles`，环境位于 `runtime-312`，模型位于 `VoxCPM2`，运行缓存位于 `offline-cache`。重装时不要覆盖或删除个人声音目录。
