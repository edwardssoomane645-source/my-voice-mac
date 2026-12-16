# 我的电子嘴巴

把两段本人录音交给自己 Mac 上的 Codex。第一段用来确定音色，第二段用来接上说话的语气。先听三种读法，选出自己喜欢的版本，再让它读一段没录过的新稿。

**[免登录下载技能包 · v1.0.0](https://github.com/edwardssoomane645-source/my-voice-mac/releases/download/v1.0.0/my-voice-mac-v1.0.0.zip)**　[查看校验文件](https://github.com/edwardssoomane645-source/my-voice-mac/releases/download/v1.0.0/SHA256SUMS.txt)

## 把这一段发给 Codex

```text
请下载 https://github.com/edwardssoomane645-source/my-voice-mac/releases/download/v1.0.0/my-voice-mac-v1.0.0.zip
核对 ZIP 的 SHA-256 为 ca35eaac6c4f1f13bf5264643f68c0e5dea8079acfad537b9533f948fbbfd6fe，检查文件后解压到本地新目录，读取 my-voice-mac/SKILL.md。
我想在自己的苹果芯片 Mac 上用本人的录音合成中文口播。请先检查环境，说明首次下载量，带我录两段声音，做同一句的三版试听。选完再换稿测试。录音和结果留在本机，不要上传。
```

如果已经下载，把 ZIP 的本机路径发给 Codex 即可。也可以自己先解压，打开包含 `SKILL.md` 的文件夹。只想用一次时无须改全局设置。

## 需要准备什么

- 一台苹果芯片 Mac 和能操作本机文件、运行命令的 Codex。使用原生 arm64 Python 3.12 和 Apple Metal。建议预留 12 GiB 空间。
- 手机或电脑录音。先录 12 到 16 秒自然讲话，再录 5 到 8 秒想延续的语气。第二段请附准确文字。可以合成一个文件，中间留两秒空白。[这里有两段可以直接读的示范](my-voice-mac/references/record.md)。
- 一句没有录过的新文案。先拿短句测试。听听声音像不像你、说话是否自然，有没有漏字和多余的呼吸。结果因人、录音和文案而异。

## 第一次使用

小 ZIP 包含技能说明、脚本、环境约束和校验信息。首次需要联网安装依赖并下载约 4.96 GB 的 [VoxCPM2 官方模型](https://huggingface.co/openbmb/VoxCPM2)。不用填写语音服务密钥。推理脚本用本地模型，生成 48 kHz 单声道 WAV。个人档案和结果默认保存在 `~/MyVoiceMac/profiles`，请妥善保管。

本工具只用于录音者本人授权的声音。不要用来冒充身份或绕过语音验证。公开使用时请如实说明合成来源。不要把个人录音、声音目录、生成结果或含个人路径的日志提交至公开仓库。

## 想了解细节

[技能入口](my-voice-mac/SKILL.md) · [安装与检查](my-voice-mac/references/setup.md) · [试听、换稿和精修](my-voice-mac/references/run.md)

底层使用 [OpenBMB VoxCPM](https://github.com/OpenBMB/VoxCPM) 和 [voxcpm 2.0.3](https://pypi.org/project/voxcpm/2.0.3/)。模型与第三方依赖由使用者在本机另行安装，遵循各自的许可。
