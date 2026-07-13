#!/usr/bin/env python
# -*- coding: utf-8 -*-
import os
import sys
import subprocess
from pathlib import Path

FFMPEG = "ffmpeg"
BATCH_SIZE_S = 300
MODEL = "iic/SenseVoiceSmall"

def log(msg):
    print(">> " + msg, flush=True)

def check_ffmpeg():
    subprocess.run([FFMPEG, "-version"], capture_output=True, check=True)

def extract_audio(src, dst):
    cmd = [FFMPEG, "-y", "-i", src,
           "-vn", "-ac", "1", "-ar", "16000", "-f", "wav", dst]
    subprocess.run(cmd, check=True)

def fmt_srt_time(ms):
    ms = int(ms)
    h = ms // 3_600_000
    m = (ms % 3_600_000) // 60_000
    s = (ms % 60_000) // 1000
    r = ms % 1000
    return f"{h:02d}:{m:02d}:{s:02d},{r:03d}"

def transcribe(wav_path):
    from funasr import AutoModel

    log("加载模型中...")
    model = AutoModel(
        model=MODEL,
        vad_model="fsmn-vad",
        punc_model="ct-punc",
        spk_model="cam++",
        device="cuda",
    )

    log("开始 GPU 转写...")
    res = model.generate(
        input=wav_path,
        batch_size_s=BATCH_SIZE_S,
        merge_vad=True,
    )
    log("GPU 转写完成，开始生成字幕文件")

    raw = res[0]
    sentences = raw.get("sentence_info") or raw.get("sentences") or []
    if not sentences:
        timestamps = raw.get("timestamp", [])
        texts = raw.get("text", "").split("。")
        for i, (t, txt) in enumerate(zip(timestamps, texts)):
            sentences.append({
                "start": t[0]*1000,
                "end": t[1]*1000,
                "spk": 0,
                "sentence": txt.strip()
            })

    out_dir = Path(__file__).parent.resolve()
    base = Path(wav_path).stem
    srt_path = out_dir / f"{base}.srt"
    txt_path = out_dir / f"{base}.txt"

    with open(srt_path, "w", encoding="utf-8", buffering=1) as fs, \
         open(txt_path, "w", encoding="utf-8", buffering=1) as ft:
        for i, s in enumerate(sentences, 1):
            start = fmt_srt_time(s["start"])
            end = fmt_srt_time(s["end"])
            fs.write(f"{i}\n{start} --> {end}\nSPK{s['spk']}: {s['sentence']}\n\n")
            ft.write(f"[{s['start']/1000:.1f}s] SPK{s['spk']}: {s['sentence']}\n")

    log(f"SRT 已生成: {srt_path}")
    log(f"TXT 已生成: {txt_path}")
    sys.exit(0)

def main():
    if len(sys.argv) < 2:
        print("用法: python subtitle.py 视频文件")
        sys.exit(1)

    src = sys.argv[1]
    if not os.path.exists(src):
        print("文件不存在:", src)
        sys.exit(1)

    wav = Path(src).stem + "_16k_tmp.wav"
    try:
        check_ffmpeg()
        log("抽取音频...")
        extract_audio(src, wav)
        transcribe(wav)
    except Exception as e:
        print("!! 错误:", repr(e), flush=True)
        raise
    finally:
        if os.path.exists(wav):
            os.remove(wav)
            log("临时音频已清理")

if __name__ == "__main__":
    main()