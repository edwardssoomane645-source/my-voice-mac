"""本地音频工具。低能量段仅供复听。只有人听过并给出的编辑点才会裁剪。"""
from pathlib import Path
import math, re, shutil, subprocess as sp, tempfile
import numpy as np
import soundfile as sf
from scipy import signal

def assert_ok(b, message):
    if not b:
        raise ValueError(message)

def read_audio(path, target=24000, window=None):
    p=Path(path).expanduser().resolve(strict=True)
    assert_ok(p.is_file() and p.suffix.lower() in {
        ".m4a",".mp4",".mov",".wav",".flac",".aiff",".aif",".mp3",".caf",".aac",".ogg"},
        "请输入本机的普通音频文件或口播视频。")
    try:
        with sf.SoundFile(str(p)) as f:
            sr=f.samplerate
            assert_ok(len(f)<=sr*600,"请先从长录音中导出一段不超过十分钟的声音。")
            x=f.read(dtype="float64",always_2d=True).mean(axis=1)
    except (sf.LibsndfileError, RuntimeError):
        if shutil.which("ffmpeg"):
            args=["ffmpeg","-v","error","-nostdin","-protocol_whitelist","file,pipe",
                  "-i",str(p),"-vn","-t","600","-ac","1","-ar",str(target),"-f","f32le","-"]
            x=np.frombuffer(sp.check_output(args),dtype="<f4").astype("float64")
            sr=target
        elif shutil.which("afconvert"):
            with tempfile.TemporaryDirectory() as td:
                out=Path(td)/"capture.wav"
                sp.run(["afconvert","-f","WAVE","-d","LEI16@24000","-c","1",str(p),str(out)],check=True)
                x,sr=sf.read(out,dtype="float64")
        else:
            raise ValueError("无法解码该格式，请在本机转成 WAV。")
    if window:
        a,b=window
        assert_ok(0<=a<b<=len(x)/sr+.002,"输入时间窗应在原录音范围内，单位为秒。")
        x=x[round(sr*a):round(sr*b)]
    assert_ok(len(x)>=sr*.25 and np.all(np.isfinite(x)),"音频为空、太短或含异常数值。")
    if sr != target:
        g=math.gcd(target,sr)
        x=signal.resample_poly(x,target//g,sr//g)
    return x

def db(x):
    return 20*np.log10(np.maximum(1e-9,x))

def blocks(x,sr,ms=10):
    n=round(ms*sr/1000)
    return db(np.mean(x[:len(x)//n*n].reshape(-1,n)**2,axis=1)**.5)

def describe(x,sr):
    assert_ok(len(x)>.2*sr and np.isfinite(x).all(),"音频无效。")
    y=blocks(x,sr);peak=float(np.max(np.abs(x)))
    clip=float(np.mean(np.abs(x)>=.9995))
    floor,high=np.percentile(y,[8,90])
    active=y>max(-60,high-25)
    ids=np.flatnonzero(active)
    warnings=[]
    if clip>.00015:warnings.append("可能有破音，降低输入增益或换原录音。")
    if high-floor<12:warnings.append("响度变化较小，复听环境声、配乐或混响。")
    if peak<.038:warnings.append("声音偏轻，复听底噪。")
    if ids.size and (ids[0]>60 or (len(y)-ids[-1])>70):
        warnings.append("首尾停顿偏长，建议核对取景时间。")
    return {"秒":round(len(x)/sr,3),"采样率":int(sr),"峰值dBFS":round(float(db(peak)),2),
            "削波占比":round(clip,6),"活跃秒":round(.01*len(ids),2),"提醒":warnings}

def prepare_ref(x,role):
    m=describe(x,24000)
    assert_ok(m["活跃秒"]>=1.2 and m["峰值dBFS"]>-47,"未检测到足够的有效说话声。")
    assert_ok(m["削波占比"]<.01,"削波过多。请换一段没有爆音的录音。")
    assert_ok(2<=m["秒"]<=35,"每段请取 2 至 35 秒，使用时间窗即可，无需重录整段。")
    if role=="音色" and not 9<=m["秒"]<=21:m["提醒"].append("主参考建议选自然连续的 12 到 16 秒。")
    if role=="语气" and not 4<=m["秒"]<=11:m["提醒"].append("接话前句建议选 5 到 8 秒。")
    # Preserve an already good recording. No global denoiser, compressor or speed change.
    peak=np.max(np.abs(x))
    # Floating-point peaks a little over 0 dBFS are retained in the working file.
    if peak<.18 or peak>1.25:
        x=x*(.82/peak)
    return x,m

def gaps(x,sr):
    # Only flag candidates. Unvoiced consonants can also be quiet.
    y=blocks(x,sr,5)
    threshold=float(np.clip(np.percentile(y,90)-25,-51,-34))
    below=y<threshold
    edges=np.diff(np.r_[0,below.astype(int),0])
    return [{"开始":round(a*.005,3),"结束":round(b*.005,3)}
        for a,b in zip(np.flatnonzero(edges==1),np.flatnonzero(edges==-1))
        if b-a>=20 and a>=10 and b<len(y)-10]

def match_loudness(x,sr):
    peak=np.max(np.abs(x))
    assert_ok(np.isfinite(peak) and peak>1e-5,"没有可用的人声。")
    ff=shutil.which("ffmpeg")
    if ff:
        p=sp.run([ff,"-hide_banner","-nostats","-f","f32le","-ar",str(sr),"-ac","1",
                  "-i","-","-af","ebur128=peak=true","-f","null","-"],
                 input=x.astype("<f4").tobytes(),stdout=sp.DEVNULL,stderr=sp.PIPE)
        s=p.stderr.decode(errors="ignore").rsplit("Summary:",1)[-1]
        d=re.search(r"\bI:\s+(-?[\d.]+)\s+LUFS",s)
        pk=re.search(r"Peak:\s+(-?[\d.]+)\s+dBFS",s)
        if p.returncode==0 and d and pk and float(d[1])>-68:
            g=min(-21-float(d[1]),-1.6-float(pk[1]),-1.6-float(db(peak)))
            return x*10**(g/20),"按 -21 LUFS 目标匹配，峰值优先"
    y=blocks(x,sr)
    level=float(np.percentile(y,86))
    return x*min(10**((-17-level)/20),.79/peak),"近似听感匹配，未测 LUFS"

def edited(x,sr,edit=None):
    e=edit or {}
    assert_ok(isinstance(e,dict) and set(e)<=set(["keep","cuts","gain_db"]),"编辑表含未知字段。")
    assert_ok(len(x)>=int(sr*.3) and np.isfinite(x).all(),"生成音频太短或损坏。")
    a,b=e.get("keep",[0,len(x)/sr])
    i,j=round(a*sr),round(b*sr)
    assert_ok(0<=i<j<=len(x) and (j-i)>.25*sr,"保留区间超出音频长度。")
    x=np.asarray(x,dtype=float).copy()
    key=e.get("gain_db",[])
    if key:
        pts,gains=np.asarray(key,dtype=float).T
        assert_ok(np.all(np.diff(pts)>0) and pts[0]>=0 and pts[-1]<=len(x)/sr+.001
                  and np.max(np.abs(gains))<=3.0,"音量点时间需递增，增益限于 ±3 dB。")
        x*=10**(np.interp(np.arange(len(x))/sr,pts,gains)/20)
    right=j
    for left_t,right_t,remove_t in reversed(e.get("cuts",[])):
        l,r,n=map(lambda z:round(z*sr),(left_t,right_t,remove_t))
        assert_ok(i<=l<r<=right and 0<n<r-l and r-l-n>=sr*.015,
            "气口区间需按原件时间递增，互不重叠，每段至少留出 15 毫秒淡接。")
        left=(r+l-n)//2;high=left+n
        x[l:left]*=np.cos(np.linspace(0,np.pi/2,left-l))**2
        x[high:r]*=np.sin(np.linspace(0,np.pi/2,r-high))**2
        x=np.r_[x[:left],x[high:]];j-=n;right=l
    x=x[i:j]
    assert_ok(len(x)>=.25*sr,"剪后音频过短。")
    up=round(.005*sr);down=round(.015*sr)
    x[:up]*=np.sin(np.linspace(0,np.pi/2,up))**2
    x[-down:]*=np.cos(np.linspace(0,np.pi/2,down))**2
    x,mode=match_loudness(x,sr)
    x=np.pad(x.astype("float32").astype(float),(round(.080*sr),round(.135*sr)))
    if mode.startswith("按 "):
        x,mode=match_loudness(x,sr)
    return x,mode

def write_wave(p,x,sr,raw=False):
    assert_ok(not p.exists(),"输出已存在，停止覆盖。")
    assert_ok(len(x)>sr*.2 and np.all(np.isfinite(x)),"输出音频无效。")
    if raw:sf.write(p,x,sr,subtype="FLOAT")
    else:
        assert_ok(np.max(np.abs(x))<1,"导出前峰值过高。")
        sf.write(p,np.rint(x*32768).astype("<i2"),sr,subtype="PCM_16")
    info=sf.info(p)
    assert_ok(info.frames==len(x) and info.samplerate==sr,"落盘校验失败。")
