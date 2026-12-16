#!/usr/bin/env python3
"""Bootstrap only. No audio is read here. Network IO only in install / fetch."""
import argparse, hashlib, json, os, platform, shutil, subprocess, sys, venv
from pathlib import Path

os.umask(0o077)
HERE = Path(__file__).resolve().parent
ROOT = Path(os.environ.get("MY_VOICE_HOME", Path.home()/"MyVoiceMac")).expanduser().resolve()
WEIGHTS = Path(os.environ.get("MY_VOICE_WEIGHTS", ROOT/"VoxCPM2")).expanduser().resolve()
ENV = ROOT/"runtime-312"
PY = ENV/"bin/python"
MODEL = json.loads((HERE/"weights.json").read_text("utf-8"))
if ROOT.is_relative_to(HERE.parent) or WEIGHTS.is_relative_to(HERE.parent):
    raise SystemExit("请把个人数据和模型放在技能文件夹以外。")
if MODEL["id"] != "openbmb/VoxCPM2" or any(Path(k).name!=k for k in MODEL["sha256"]):
    raise SystemExit("模型清单错误。")

def digest(p):
    h=hashlib.sha256()
    with p.open("rb") as f:
        for block in iter(lambda:f.read(4*1024**2),b""):
            h.update(block)
    return h.hexdigest()

def check_model(full=True):
    errors=[]
    for name,sha in MODEL["sha256"].items():
        f=WEIGHTS/name
        if not f.is_file():
            errors.append(name+" 缺失")
        elif f.stat().st_size!=MODEL["sizes"][name]:
            errors.append(name+" 大小不符")
        elif full and digest(f)!=sha:
            errors.append(name+" SHA-256 不符")
    return errors

def require_mac():
    if sys.platform!="darwin" or platform.machine()!="arm64":
        raise SystemExit("需要苹果芯片 Mac 的原生 arm64 环境。如果使用 Rosetta，请换用原生终端。")
    if sys.version_info[:2]!=(3,12):
        raise SystemExit("请先用原生 python3.12 运行 setup.py。安装方式见 references/setup.md。")

def run(args):
    subprocess.run([str(x) for x in args],check=True)

def doctor():
    parent=ROOT
    while not parent.exists():
        parent=parent.parent
    disk=shutil.disk_usage(parent).free/1024**3
    print("系统",sys.platform,platform.machine(),platform.mac_ver()[0],"Python",platform.python_version())
    print("数据目录",ROOT,"\n剩余 %.1f GiB"%disk,"  模型大小 %.2f GB"%(sum(MODEL["sizes"].values())/1e9))
    if sys.platform=="darwin":
        try:
            ram=int(subprocess.check_output(["/usr/sbin/sysctl","-n","hw.memsize"],stderr=subprocess.DEVNULL))
            print("统一内存 %.1f GiB"%(ram/2**30))
        except (OSError,ValueError,subprocess.SubprocessError):
            print("当前进程无法读取内存信息。")
    print("音频解码",shutil.which("ffmpeg") or shutil.which("afconvert") or "仅 libsndfile")
    print("模型初检",check_model(False) or "文件大小正常，合成前另验哈希")
    print("项目解释器",PY if PY.is_file() else "尚未安装")
    if PY.is_file() and (ENV/".personal-voice").is_file():
        run([PY,"-I","-c","import torch, importlib.metadata as m; print('torch',torch.__version__,'Metal',torch.backends.mps.is_available(),'voxcpm',m.version('voxcpm'))"])
    if disk<12 and not WEIGHTS.is_dir():
        print("首次安装建议预留 12 GiB 以上，模型、依赖和临时下载会占用额外空间。")

def install(flexible):
    require_mac()
    guard=ENV/".personal-voice"
    if ENV.exists() and not guard.is_file():
        raise SystemExit("运行环境目录已存在且非本工具创建。请另选 MY_VOICE_HOME。")
    if not ENV.exists():
        ROOT.mkdir(mode=0o700,parents=True,exist_ok=True)
        ENV.mkdir(mode=0o700)
        guard.write_text("my-voice-mac 1\n",encoding="utf-8")
    if not (ENV/"bin"/"pip").is_file():
        venv.EnvBuilder(with_pip=True,symlinks=True).create(ENV)
    pip=[PY,"-I","-m","pip","--disable-pip-version-check"]
    args=["install","--prefer-binary","--no-input","--retries","2","--timeout","60"]
    if not flexible:
        args+=["-c",HERE/"tested-mac-py312.txt"]
    run(pip+args+["voxcpm==2.0.3","scipy>=1.11","soundfile>=0.12","numpy","huggingface-hub>=0.30"])
    run(pip+["check"])
    run([PY,"-I","-c","import torch, soundfile, scipy; from voxcpm import VoxCPM; print('Metal',torch.backends.mps.is_available())"])
    print("本地环境就绪",PY)

def fetch():
    require_mac()
    if "MY_VOICE_WEIGHTS" in os.environ:
        raise SystemExit("自备模型目录是只读的。若要下载到项目目录，请取消 MY_VOICE_WEIGHTS。")
    if not (ENV/".personal-voice").is_file():
        raise SystemExit("请先运行 install。")
    if sys.prefix!=str(ENV):
        run([PY,Path(__file__).resolve(),"fetch"])
        return
    os.environ.update(HF_HUB_DISABLE_TELEMETRY="1",HF_HUB_DISABLE_IMPLICIT_TOKEN="1",
                      HF_HOME=str(ROOT/"model-cache"),HF_HUB_DOWNLOAD_TIMEOUT="90")
    from huggingface_hub import hf_hub_download
    WEIGHTS.mkdir(mode=0o700,parents=True,exist_ok=True)
    for key,sha in MODEL["sha256"].items():
        dst=WEIGHTS/key
        if not dst.exists():
            print("下载公开模型组件",key,flush=True)
            hf_hub_download(repo_id=MODEL["id"],filename=key,revision=MODEL["revision"],
                local_dir=str(WEIGHTS),endpoint="https://huggingface.co",token=False)
        if not dst.is_file() or digest(dst)!=sha:
            raise SystemExit("停止。请单独检查未通过校验的文件，未覆盖已有文件 "+str(dst))
    print("七项模型文件校验通过。现在可以断网合成。")

if __name__=="__main__":
    a=argparse.ArgumentParser(description=__doc__)
    a.add_argument("action",choices=["doctor","install","fetch","verify"])
    a.add_argument("--flexible",action="store_true",help="仅在锁定依赖无法安装时显式选用")
    op=a.parse_args()
    if op.action=="doctor":doctor()
    elif op.action=="install":install(op.flexible)
    elif op.action=="fetch":fetch()
    else:
        errs=check_model()
        if errs:raise SystemExit("\n".join(errs))
        print("模型核对通过",MODEL["id"],MODEL["revision"],len(MODEL["sha256"]))
