#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
subtitle_smart_v3.py
FunASR 智能切片 + Paraformer + CAM++
✅ 防爆版（空结果 / 短切片 / 无语音 / 字段兼容）
✅ 5070 + cu128 + FunASR 1.3.14
✅ AV / 电影 / 多段剧情
"""

import os
import sys
import shutil
from pathlib import Path
from datetime import timedelta

import numpy as np
from sklearn.cluster import AgglomerativeClustering
from funasr import AutoModel

# ===================== 配置区 =====================
FFMPEG = "ffmpeg"
WORK_DIR = Path(__file__).parent / "work"
OUTPUT_DIR = Path(__file__).parent / "output"

MAX_SLICE_SEC = 600          # 最长切片 10min
MIN_VAD_SEC = 0.5            # VAD 最小语音段
SKIP_SEC = 3.0               # <3s 直接跳过（AV 气声）
MAX_SILENCE_MS = 800         # VAD 合并静音
EMB_CLUSTER_THRESH = 0.85    # 全局 SPK 聚类阈值
# ==================================================

WORK_DIR.mkdir(exist_ok=True)
OUTPUT_DIR.mkdir(exist_ok=True)


def log(msg):
    print("[INFO]", msg, flush=True)


def run_cmd(cmd: str):
    """安静执行命令"""
    r = os.system(cmd + " >nul 2>&1" if os.name == "nt" else cmd + " >/dev/null 2>&1")
    return r == 0


def extract_wav(video_path: Path) -> Path:
    wav_path = WORK_DIR / (video_path.stem + "_16k.wav")
    log(f"抽取音频：{wav_path.name}")
    run_cmd(
        f'{FFMPEG} -y -i "{video_path}" '
        f'-vn -ac 1 -ar 16000 -f wav "{wav_path}"'
    )
    return wav_path


def vad_slice(wav_path: Path) -> list:
    """VAD 切语音段"""
    log("VAD 切分语音段...")
    vad = AutoModel(model="fsmn-vad", device="cuda")

    res = vad.generate(
        input=str(wav_path),
        max_end_silence_time=MAX_SILENCE_MS,
        batch_size_s=300
    )

    segs = []
    if not res or not isinstance(res, list) or len(res) == 0:
        log("VAD 返回空结果")
        return segs

    for r in res[0].get("value", []):
        if not isinstance(r, (list, tuple)) or len(r) != 2:
            continue
        s, e = r[0], r[1]
        if (e - s) / 1000.0 < MIN_VAD_SEC:
            continue
        segs.append((s, e))

    log(f"VAD 得到 {len(segs)} 个语音段")
    return segs


def merge_for_diar(segs: list) -> list:
    """合并规则：对话段短，呻吟段长"""
    if not segs:
        return []

    merged = []
    cur_st, cur_ed = segs[0]

    for st, ed in segs[1:]:
        gap = (st - cur_ed) / 1000.0
        dur = (cur_ed - cur_st) / 1000.0

        if gap < 2.0 and dur < MAX_SLICE_SEC:
            cur_ed = ed
        else:
            if dur >= MIN_VAD_SEC:
                merged.append((cur_st, cur_ed))
            cur_st, cur_ed = st, ed

    if (cur_ed - cur_st) / 1000.0 >= MIN_VAD_SEC:
        merged.append((cur_st, cur_ed))

    # 强制按 MAX_SLICE_SEC 切
    final = []
    for st, ed in merged:
        dur = (ed - st) / 1000.0
        if dur <= MAX_SLICE_SEC:
            final.append((st, ed))
        else:
            t = st
            while t < ed:
                final.append((t, min(ed, t + MAX_SLICE_SEC * 1000)))
                t += MAX_SLICE_SEC * 1000

    log(f"合并后切片数：{len(final)}")
    return final


def cut_wav(wav_path: Path, segs: list) -> list:
    wavs = []
    for i, (st, ed) in enumerate(segs):
        seg_wav = WORK_DIR / f"slice_{i:04d}.wav"
        run_cmd(
            f'{FFMPEG} -y -i "{wav_path}" '
            f'-ss {st/1000:.3f} -to {ed/1000:.3f} '
            f'-ac 1 -ar 16000 "{seg_wav}"'
        )
        wavs.append(seg_wav)
    return wavs


def is_dialog_slice(duration_sec: float, slice_idx: int) -> bool:
    """AV 经验规则"""
    if slice_idx <= 2:
        return True
    if duration_sec < 300:
        return True
    return False


def load_models():
    """模型只加载一次"""
    log("加载主模型（Paraformer + CAM++）...")
    model_full = AutoModel(
        model="paraformer-zh",
        vad_model="fsmn-vad",
        punc_model="ct-punc",
        spk_model="cam++",
        device="cuda",
    )

    log("加载快速模型（无 CAM++）...")
    model_fast = AutoModel(
        model="paraformer-zh",
        vad_model="fsmn-vad",
        punc_model="ct-punc",
        device="cuda",
    )
    return model_full, model_fast


def transcribe_slice(wav_path: Path, model, slice_idx: int) -> tuple:
    """防爆到底"""
    try:
        has_spk = getattr(model, "spk_model", None) is not None
        res = model.generate(
            input=str(wav_path),
            batch_size_s=300,
            merge_vad=True,
            return_spk_emb=has_spk
        )

        if not res or not isinstance(res, list) or len(res) == 0:
            log(f"Slice {slice_idx}: 空结果，跳过")
            return [], []

        if not res[0] or not isinstance(res[0], dict):
            log(f"Slice {slice_idx}: res[0] 非法，跳过")
            return [], []

        sentences = res[0].get("sentence_info", []) or res[0].get("sentences", []) or []
        if sentences is None:
            sentences = []

        embs = res[0].get("spk_embedding", []) if has_spk else []

        # 字段名统一：Paraformer 用 text，SenseVoice 用 sentence
        for s in sentences:
            if isinstance(s, dict):
                if "text" in s and "sentence" not in s:
                    s["sentence"] = s["text"]
                if "start" not in s and "st" in s:
                    s["start"] = s["st"]
                if "end" not in s and "ed" in s:
                    s["end"] = s["ed"]

        log(f"Slice {slice_idx}: {len(sentences)} sentences, {len(embs)} embeddings")
        return sentences, embs

    except Exception as e:
        log(f"Slice {slice_idx}: 推理异常，跳过 ({e})")
        return [], []


def cluster_global_spk(all_embs: list) -> dict:
    if not all_embs:
        return {}
    X = np.vstack(all_embs)
    clustering = AgglomerativeClustering(
        n_clusters=None,
        distance_threshold=1.0 - EMB_CLUSTER_THRESH,
        linkage="average"
    )
    labels = clustering.fit_predict(X)
    return {i: int(l) for i, l in enumerate(labels)}


def fmt_srt_time(ms: int) -> str:
    t = timedelta(milliseconds=ms)
    h, rem = divmod(t.seconds, 3600)
    m, s = divmod(rem, 60)
    return f"{h:02d}:{m:02d}:{s:02d},{t.microseconds//1000:03d}"


def write_srt(sentences: list, out_srt: Path):
    if not sentences:
        log("警告：无任何字幕句子")
        return

    with open(out_srt, "w", encoding="utf-8") as f:
        idx = 1
        for s in sentences:
            if not isinstance(s, dict):
                continue
            text = (
                s.get("sentence")
                or s.get("text")
                or s.get("raw_text")
                or ""
            ).strip()
            if not text:
                continue

            start = fmt_srt_time(s.get("start", 0))
            end = fmt_srt_time(s.get("end", 0))
            spk = s.get("spk", 0)

            f.write(f"{idx}\n")
            f.write(f"{start} --> {end}\n")
            f.write(f"SPK{spk}: {text}\n\n")
            idx += 1


def main():
    if len(sys.argv) < 2:
        print("用法: python subtitle_smart_v3.py 视频文件")
        sys.exit(1)

    video = Path(sys.argv[1])
    if not video.exists():
        print("文件不存在:", video)
        sys.exit(1)

    log("====== 开始智能字幕处理 ======")

    wav = extract_wav(video)
    vad_segs = vad_slice(wav)
    if not vad_segs:
        log("无有效语音段，退出")
        return

    merged_segs = merge_for_diar(vad_segs)
    if not merged_segs:
        log("合并后无切片，退出")
        return

    slice_wavs = cut_wav(wav, merged_segs)

    model_full, model_fast = load_models()

    all_sentences = []
    all_embeddings = []

    for i, sw in enumerate(slice_wavs):
        dur_sec = (merged_segs[i][1] - merged_segs[i][0]) / 1000.0

        if dur_sec < SKIP_SEC:
            log(f"Slice {i}: {dur_sec:.1f}s < {SKIP_SEC}s，跳过")
            continue

        use_spk = is_dialog_slice(dur_sec, i)
        model = model_full if use_spk else model_fast

        log(f"Slice {i}: {dur_sec:.1f}s | SPK={'ON' if use_spk else 'OFF'}")

        sentences, embs = transcribe_slice(sw, model, i)

        if not sentences:
            continue

        offset = merged_segs[i][0]
        for s in sentences:
            if isinstance(s, dict):
                s["start"] = s.get("start", 0) + offset
                s["end"] = s.get("end", 0) + offset

        all_sentences.extend(sentences)
        if use_spk:
            all_embeddings.extend(embs)

    if all_embeddings:
        log("全局说话人聚类...")
        spk_map = cluster_global_spk(all_embeddings)
        for s in all_sentences:
            if isinstance(s, dict) and "spk" in s and s["spk"] in spk_map:
                s["spk"] = spk_map[s["spk"]]

    all_sentences.sort(key=lambda x: x.get("start", 0) if isinstance(x, dict) else 0)

    out_srt = OUTPUT_DIR / f"{video.stem}.srt"
    write_srt(all_sentences, out_srt)

    log(f"✅ SRT 已生成: {out_srt}")
    log("====== 处理完成 ======")

    shutil.rmtree(WORK_DIR, ignore_errors=True)


if __name__ == "__main__":
    main()