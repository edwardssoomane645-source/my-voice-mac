#!/usr/bin/env python3
"""本人声音的双参考续读、试听、选择和气口微调。所有录音留在本机。"""
import sys, os, json, re, random, argparse, secrets, time
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from setup import ROOT, WEIGHTS, MODEL, check_model, digest, require_mac
from importlib import metadata
os.umask(0o077)
CACHE=ROOT/"offline-cache"
os.environ.update(HF_HUB_OFFLINE="1",TRANSFORMERS_OFFLINE="1",HF_HUB_DISABLE_TELEMETRY="1",
    HF_HUB_DISABLE_IMPLICIT_TOKEN="1",DO_NOT_TRACK="1",HF_HOME=str(CACHE/"hf"),
    MPLCONFIGDIR=str(CACHE/"plots"),NUMBA_CACHE_DIR=str(CACHE/"numba"),
    PYTORCH_ENABLE_MPS_FALLBACK="1",TOKENIZERS_PARALLELISM="false",OMP_NUM_THREADS="5")
import numpy as np
import soundfile as sf
from scipy.signal import resample_poly
from audio_local import (assert_ok,read_audio,prepare_ref,describe,gaps,edited,write_wave,match_loudness)
PROFILE_ROOT=ROOT/"profiles"
TAKES=[{"seed":20261217,"cfg_value":2.0,"inference_timesteps":10},
       {"seed":20261223,"cfg_value":2.0,"inference_timesteps":10},
       {"seed":20261229,"cfg_value":1.85,"inference_timesteps":10}]

def label(s):
    assert_ok(bool(re.fullmatch(r"[\w-]{1,64}",s)),"名字限 1 到 64 个中文、字母、数字、下划线或连字符。")
    return s

def uid():
    return time.strftime("%Y%m%d-%H%M%S")+"-"+secrets.token_hex(3)

def dump(p,d):
    with p.open("x",encoding="utf-8") as f:
        json.dump(d,f,ensure_ascii=False,indent=2,allow_nan=False)
        f.write("\n")

def load(p):
    return json.loads(p.read_text("utf-8"))

def read_text(p):
    return Path(p).expanduser().read_text("utf-8-sig").strip()

def inform(m):
    print(json.dumps(m,ensure_ascii=False,indent=2,allow_nan=False),flush=True)

def profile(name):
    pr=PROFILE_ROOT/label(name)
    assert_ok(not pr.is_symlink(),"个人音色目录不能为符号链接。")
    return pr

def read_profile(name):
    pr=profile(name)
    m=load(pr/"profile.json")
    assert_ok(m["source"]=="本人授权的本人录音","需要本人确认声音的使用范围。")
    for a in ("anchor.wav","lead.wav","lead.txt"):
        assert_ok(digest(pr/a)==m["sha256"][a],"声音文件或前句文字发生变化，请新建另一版资料。")
    return pr,m

def inspect(a):
    x=read_audio(a.file,24000,a.span)
    inform({"输入情况":describe(x,24000),"可复听的低能量段":gaps(x,24000),
            "说明":"这些可能包含轻音、换气或静音。只依据数字不能决定删哪一段。"})

def prepare(a):
    assert_ok(a.own_voice,"先由录音人确认这是本人录音，并授权在本机合成本人的声音。")
    pr=profile(a.name)
    assert_ok(not pr.exists(),"此音色名已使用，请另取名称保存新版。")
    txt=read_text(a.transcript)
    assert_ok(2<=len(txt)<=450,"前句逐字稿为空或过长。")
    x,m=prepare_ref(read_audio(a.anchor,24000,a.anchor_span),"音色")
    y,n=prepare_ref(read_audio(a.lead,24000,a.lead_span),"语气")
    assert_ok(x.shape!=y.shape or not np.allclose(x,y,atol=1e-5),"两段录音相同，请使用不同的说话片段。")
    if Path(a.anchor).resolve()==Path(a.lead).resolve():
        assert_ok(a.anchor_span and a.lead_span and
                  (a.anchor_span[1]<=a.lead_span[0] or a.lead_span[1]<=a.anchor_span[0]),
                  "同一文件需指定两个不重叠的时间窗。")
    if not 1.3<=len(re.sub(r"\W","",txt))/n["秒"]<=10:
        n["提醒"].append("逐字稿长度和前句时长相差较大，请核对漏字、额外语句或停顿。")
    pr.mkdir(mode=0o700,parents=True,exist_ok=False)
    write_wave(pr/"anchor.wav",x,24000,True)
    write_wave(pr/"lead.wav",y,24000,True)
    (pr/"lead.txt").write_text(txt+"\n","utf-8")
    names=["anchor.wav","lead.wav","lead.txt"]
    out={"source":"本人授权的本人录音","version":1,"sha256":{t:digest(pr/t) for t in names},
         "anchor":m,"lead":n}
    dump(pr/"profile.json",out)
    inform({"个人资料":str(pr),"音色录音":m,"语气前句":n,"下一步":"先听两段参考，再生成短句试听。"})

def trial(pr,run,k):
    assert_ok(k in [1,2,3],"试听序号为 1、2 或 3。")
    d=pr/"runs"/label(run)
    assert_ok(not d.is_symlink(),"试听目录不能为符号链接。")
    manifest=load(d/"run.json")
    assert_ok(manifest["profile"]==digest(pr/"profile.json"),"与当前个人音色不一致。")
    assert_ok(manifest["kind"]=="demo","只能从试听批次选择。")
    take=load(d/("take-%d.json"%k))
    assert_ok(take["audio_sha"]==digest(d/("试听-%d.wav"%k)),"试听音频已变更。")
    assert_ok(take["params"] in TAKES,"请核对试听参数版本。")
    return d,take

def choose(a):
    pr,_=read_profile(a.name)
    d,t=trial(pr,a.run,a.take)
    p=pr/"choices";p.mkdir(exist_ok=True)
    choice=uid()
    dump(p/(choice+".json"),dict(t,run=d.name,take=a.take))
    tmp=pr/(".active-"+choice)
    tmp.write_text(choice,"utf-8")
    tmp.replace(pr/"active.txt")
    print("个人默认已保存",choice,"试听",a.take,"。请用未录过的一句话复核。")

def preset(pr):
    assert_ok((pr/"active.txt").is_file(),"先跑 demo，等本人听完选定编号后再 choose。")
    key=label(read_text(pr/"active.txt"))
    c=load(pr/"choices"/(key+".json"))
    _,t=trial(pr,c["run"],c["take"])
    assert_ok(t["params"]==c["params"],"试听参数不一致。")
    return t["params"]

def seedall(torch,s):
    random.seed(s);np.random.seed(s);torch.manual_seed(s);torch.mps.manual_seed(s)

def generate(a):
    require_mac()
    pr,meta=read_profile(a.name)
    demo=a.mode=="demo"
    lines=[s.strip() for s in read_text(a.text).splitlines() if s.strip()]
    assert_ok(1<=len(lines)<=16 and all(1<=len(x)<=125 for x in lines),
              "请按完整意群分行，每行 1 到 125 字，每次最多 16 行。")
    assert_ok(all(re.search(r"\w",x) for x in lines),"请删除只有标点的行。")
    if demo:
        assert_ok(len(lines)==1 and len(lines[0])<=110,"试听只用一句或一小段，不超过 110 字。")
        assert_ok(lines[0]!=read_text(pr/"lead.txt"),"试听请用与前句不同的新内容。")
        jobs=[(lines[0],p) for p in TAKES[:a.takes]]
    else:
        base=preset(pr)
        jobs=[(line,dict(base,seed=base["seed"]+i)) for i,line in enumerate(lines)]
    model_err=check_model(True)
    assert_ok(not model_err,"模型未就绪。请先用 setup.py 核查模型。\n"+"\n".join(model_err))
    assert_ok(metadata.version("voxcpm")=="2.0.3","请使用配套的 voxcpm 2.0.3 环境。")
    for p in ["hf","plots","numba"]:(CACHE/p).mkdir(parents=True,exist_ok=True)
    import torch
    assert_ok(torch.backends.mps.is_available(),
            "本进程看不到 Apple Metal。确认系统和原生终端，若是沙盒限制，请申请仅为本次本地推理使用 Metal。")
    torch.set_num_threads(min(5,os.cpu_count() or 1))
    from voxcpm import VoxCPM
    seedall(torch,20261216)
    engine=VoxCPM.from_pretrained(str(WEIGHTS),device="mps",load_denoiser=False,
                                  optimize=False,local_files_only=True)
    sr=int(engine.tts_model.sample_rate)
    assert_ok(sr==48000,"请核查是否使用了正确的 VoxCPM2 权重。")
    d=pr/"runs"/uid();d.mkdir(parents=True,exist_ok=False)
    print("批次",d.name,flush=True)
    dump(d/"run.json",{"profile":digest(pr/"profile.json"),"kind":a.mode,"count":len(jobs),
                       "voxcpm":metadata.version("voxcpm"),"torch":str(torch.__version__),
                       "weights":MODEL["revision"],"sr":sr})
    outputs=[]
    for i,(line,params) in enumerate(jobs,1):
        seedall(torch,params["seed"])
        kw=dict(text=line,reference_wav_path=str(pr/"anchor.wav"),
                prompt_wav_path=str(pr/"lead.wav"),prompt_text=read_text(pr/"lead.txt"),
                cfg_value=params["cfg_value"],inference_timesteps=params["inference_timesteps"],
                max_len=420,normalize=False,denoise=False,retry_badcase=False)
        start=time.monotonic()
        with torch.inference_mode():
            y=np.asarray(engine.generate(**kw),dtype=np.float32).reshape(-1)
        torch.mps.synchronize()
        assert_ok(len(y)>=.30*sr and np.isfinite(y).all() and np.max(np.abs(y))>.001,"输出异常，请单独复查这一句。")
        raw=d/("原始-%d.wav"%i)
        write_wave(raw,y,sr,True)
        out,level=edited(y,sr)
        p=d/(("试听-%d.wav" if demo else "口播-%d.wav")%i)
        write_wave(p,out,sr)
        z=describe(out,sr)
        if not 1<=len(line)/z["秒"]<=10:
            z["提醒"].append("检查漏字、拖长、吞尾或重复。")
        dump(d/("take-%d.json"%i),{"params":params,"text":line,"audio_sha":digest(p),
                "raw_sha":digest(raw),"音频":z,"音量处理":level,"原件低能量段":gaps(y,sr)})
        outputs.append(out)
        print(p,round(len(out)/sr,2),"秒，耗时",round(time.monotonic()-start,1),flush=True)
        if len(z["提醒"]):print(*z["提醒"])
    if demo:
        lead=sf.read(pr/"lead.wav")[0]
        original,_=match_loudness(resample_poly(lead,2,1),sr)
        seq=[original]
        for x in outputs:seq.extend([np.zeros(round(sr*.62)),x])
        write_wave(d/"先真人再试听.wav",np.concatenate(seq),sr)
    elif len(outputs)>1:
        write_wave(d/"连听待审.wav",np.concatenate(outputs),sr)
    print("输出目录",d,flush=True)

def revise(a):
    pr,_=read_profile(a.name)
    d=pr/"runs"/label(a.run)
    info=load(d/"run.json")
    assert_ok(1<=a.take<=info["count"] and digest(pr/"profile.json")==info["profile"],"批次或序号错误。")
    meta=load(d/("take-%d.json"%a.take))
    source=d/("原始-%d.wav"%a.take)
    assert_ok(digest(source)==meta["raw_sha"],"原件发生变化，已停止。")
    x,sr=sf.read(source)
    edit=load(Path(a.edits).expanduser())
    y,mode=edited(x,sr,edit)
    p=d/("精修-%d-"%a.take+uid()+".wav")
    write_wave(p,y,sr)
    dump(p.with_suffix(".json"),{"编辑":edit,"原始":meta["raw_sha"],"结果":digest(p),"听感音量":mode})
    print("新试听",p,"原件已保留。")

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    sub=parser.add_subparsers(dest="mode",required=True)
    s=sub.add_parser("inspect");s.add_argument("file")
    s.add_argument("--span",type=float,nargs=2,metavar=("START","END"))
    s=sub.add_parser("prepare")
    for k in ["name","anchor","lead","transcript"]:s.add_argument("--"+k,required=True)
    for k in ["anchor","lead"]:s.add_argument("--"+k+"-span",nargs=2,type=float)
    s.add_argument("--own-voice",action="store_true")
    for job in ("demo","speak","choose","polish"):
        s=sub.add_parser(job);s.add_argument("--name",required=True)
        if job in ("demo","speak"):s.add_argument("--text",required=True)
        if job=="demo":s.add_argument("--takes",type=int,choices=(1,2,3),default=3)
        if job in ("choose","polish"):
            s.add_argument("--take",type=int,required=True);s.add_argument("--run",required=True)
        if job=="polish":s.add_argument("--edits",required=True)
    a=parser.parse_args()
    {"inspect":inspect,"prepare":prepare,"choose":choose,"demo":generate,"speak":generate,"polish":revise}[a.mode](a)

if __name__=="__main__":
    try:main()
    except (ValueError,FileNotFoundError,FileExistsError,OSError,KeyError,TypeError) as ex:
        raise SystemExit("未完成。"+str(ex))
