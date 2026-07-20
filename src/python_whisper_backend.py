"""
In-process transcription backend using faster-whisper + pyannote.audio.
"""

import os
import sys
import json
import time
import logging
import argparse
import traceback

os.environ["HF_HUB_DISABLE_SYMLINKS_WARNING"] = "1"
_script_dir = os.path.dirname(os.path.abspath(__file__))
_bin_dir = os.path.normpath(os.path.join(_script_dir, "..", "bin"))
if os.path.isdir(_bin_dir):
    os.environ.setdefault("PATH", "")
    os.environ["PATH"] = _bin_dir + os.pathsep + os.environ["PATH"]

logger = logging.getLogger(__name__)

try:
    from faster_whisper import WhisperModel
    FASTER_WHISPER_AVAILABLE = True
except ImportError:
    FASTER_WHISPER_AVAILABLE = False

try:
    import torch
    TORCH_AVAILABLE = True
except ImportError:
    TORCH_AVAILABLE = False

PYANNOTE_AVAILABLE = False
try:
    from pyannote.audio import Pipeline
    from pyannote.core import Annotation
    from pyannote.audio.pipelines import SpeakerDiarization
    from pyannote.audio import Model
    PYANNOTE_AVAILABLE = True
except ImportError:
    Annotation = None


def seconds_to_srt(sec):
    h = int(sec // 3600)
    m = int((sec % 3600) // 60)
    s = int(sec % 60)
    ms = int((sec - int(sec)) * 1000)
    return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"


def format_timestamp(sec):
    m = int(sec // 60)
    s = int(sec % 60)
    ms = int((sec - int(sec)) * 100)
    return f"{m:02d}:{s:02d}.{ms:02d}"


def write_srt(segments, output_path):
    with open(output_path, "w", encoding="utf-8") as f:
        for i, seg in enumerate(segments, 1):
            speaker = f" [{seg.get('speaker', 'SPEAKER')}]" if seg.get("speaker") else ""
            f.write(f"{i}\n")
            f.write(f"{seconds_to_srt(seg['start'])} --> {seconds_to_srt(seg['end'])}\n")
            f.write(f"{seg['text'].strip()}{speaker}\n\n")


def write_txt(segments, output_path):
    with open(output_path, "w", encoding="utf-8") as f:
        for seg in segments:
            start = format_timestamp(seg["start"])
            end = format_timestamp(seg["end"])
            speaker = f"[{seg['speaker']}] " if seg.get("speaker") else ""
            f.write(f"[{start} -> {end}] {speaker}{seg['text'].strip()}\n")


def write_json(segments, output_path, info=None):
    data = {"segments": segments}
    if info:
        data["info"] = info
    with open(output_path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)


def write_vtt(segments, output_path):
    with open(output_path, "w", encoding="utf-8") as f:
        f.write("WEBVTT\n\n")
        for seg in segments:
            start = seconds_to_srt(seg["start"]).replace(",", ".")
            end = seconds_to_srt(seg["end"]).replace(",", ".")
            speaker = f" [{seg.get('speaker', 'SPEAKER')}]" if seg.get("speaker") else ""
            f.write(f"{start} --> {end}\n{seg['text'].strip()}{speaker}\n\n")


OUTPUT_WRITERS = {
    "srt": write_srt,
    "txt": write_txt,
    "json": write_json,
    "vtt": write_vtt,
}


def get_speaker_at(annotation, time_sec):
    for turn, _, spk in annotation.itertracks(yield_label=True):
        if turn.start <= time_sec <= turn.end:
            return spk
    return None


def merge_diarization(segments, diarization_result):
    annotation = getattr(diarization_result, 'speaker_diarization', diarization_result)
    diar_turns = [(turn.start, turn.end, spk) for turn, _, spk in annotation.itertracks(yield_label=True)]
    if not diar_turns:
        for seg in segments:
            seg["speaker"] = "SPEAKER_00"
        return segments

    def dominant_speaker(start, end):
        durations = {}
        for td_start, td_end, td_spk in diar_turns:
            overlap = max(0, min(end, td_end) - max(start, td_start))
            if overlap > 0:
                durations[td_spk] = durations.get(td_spk, 0) + overlap
        if not durations:
            return None
        return max(durations, key=durations.get)

    merged = []
    for seg in segments:
        seg_start = seg["start"]
        seg_end = seg["end"]
        words = seg.get("words") or []

        spk = dominant_speaker(seg_start, seg_end)
        if not words or spk is None:
            seg["speaker"] = spk or "SPEAKER_00"
            merged.append(seg)
            continue

        cuts = [seg_start]
        for td_start, td_end, td_spk in diar_turns:
            if seg_start < td_start < seg_end:
                cuts.append(td_start)
            if seg_start < td_end < seg_end:
                cuts.append(td_end)
        cuts.append(seg_end)
        cuts = sorted(set(round(c, 3) for c in cuts))

        for ci in range(len(cuts) - 1):
            cs = cuts[ci]
            ce = cuts[ci + 1]
            if ce - cs < 1.0:
                continue
            spk = dominant_speaker(cs, ce) or "SPEAKER_00"
            chunk_words = [w for w in words if w["start"] >= cs - 0.02 and w["end"] <= ce + 0.02]
            if not chunk_words:
                continue
            chunk_txt = " ".join(w["word"] for w in chunk_words).strip()
            if chunk_txt:
                merged.append({
                    "start": cs,
                    "end": ce,
                    "text": chunk_txt,
                    "speaker": spk,
                })

    if not merged:
        merged = segments
        for seg in merged:
            seg["speaker"] = seg.get("speaker") or "SPEAKER_00"
    return merged


class PythonTranscriber:
    def __init__(self, progress_callback=None, log_callback=None):
        self.progress_callback = progress_callback
        self.log_callback = log_callback
        self._stopped = False
        self._model = None
        self._diarization_pipeline = None

    def stop(self):
        self._stopped = True

    def _log(self, msg):
        logger.info(msg)
        if self.log_callback:
            self.log_callback(msg)

    def _progress(self, msg):
        if self.progress_callback:
            self.progress_callback(msg)

    def _get_asset_path(self, filename):
        base = os.path.dirname(os.path.abspath(__file__))
        return os.path.normpath(os.path.join(base, "..", "bin", "_xxl_data", "faster_whisper", "assets", filename))

    def transcribe(self, audio_path, model_name="large-v3", model_dir=None,
                   device="cuda",
                   compute_type="float16", language=None, task="transcribe",
                   beam_size=5, best_of=5, temperature=0.0,
                   vad_method=None, vad_device=None, vad_threshold=0.4,
                   diarize=None, diarize_device=None,
                   min_speakers=1, max_speakers=2,
                   max_segment_duration=8,
                   word_timestamps=True,
                   output_dir=None, output_formats=None):
        if not FASTER_WHISPER_AVAILABLE:
            raise RuntimeError("faster-whisper not installed")

        audio_path = os.path.abspath(audio_path)
        if not os.path.isfile(audio_path):
            raise FileNotFoundError(f"Audio file not found: {audio_path}")

        self._log(f"Loading model {model_name} on {device} (compute_type={compute_type})...")
        self._progress(f"\n正在加载模型 {model_name}...")

        model_path = model_dir or model_name
        if model_dir and os.path.isdir(model_dir):
            model_path = model_dir
            self._log(f"Using local model at {model_dir}")

        self._model = WhisperModel(
            model_path,
            device=device,
            compute_type=compute_type,
            download_root=None,
        )

        self._log(f"Model loaded. Transcribing {audio_path}...")
        self._progress("正在转录音频...")
        if self._stopped:
            return []

        audio_start = time.time()
        segments, info = self._model.transcribe(
            audio_path,
            language=language,
            task=task,
            beam_size=beam_size,
            best_of=best_of,
            temperature=temperature,
            word_timestamps=True if diarize else word_timestamps,
            vad_filter=(vad_method == "pyannote_v3"),
            vad_parameters=dict(
                threshold=vad_threshold,
                min_speech_duration_ms=200,
            ) if vad_method == "pyannote_v3" else None,
        )

        result_segments = []
        segment_count = 0
        for seg in segments:
            if self._stopped:
                break
            words_list = []
            if seg.words:
                for w in seg.words:
                    words_list.append({
                        "word": w.word,
                        "start": w.start,
                        "end": w.end,
                    })
            result_segments.append({
                "start": seg.start,
                "end": seg.end,
                "text": seg.text.strip(),
                "speaker": None,
                "words": words_list or None,
            })
            segment_count += 1
            if segment_count % 10 == 0:
                self._progress(f"已识别 {segment_count} 个片段...")

        if max_segment_duration > 0:
            split_segments = []
            end_punct = set(".!?。！？")
            for seg in result_segments:
                seg_dur = seg["end"] - seg["start"]
                if seg_dur <= max_segment_duration:
                    split_segments.append(seg)
                    continue
                words = seg.get("words") or []
                if not words:
                    split_segments.append(seg)
                    continue
                remaining = list(words)
                chunk_start = seg["start"]
                chunk_text = []
                last_punct_idx = -1
                while remaining:
                    chunk_start = remaining[0]["start"]
                    chunk_text = []
                    last_punct_idx = -1
                    for i, w in enumerate(remaining):
                        chunk_text.append(w["word"])
                        if any(w["word"].endswith(p) for p in end_punct):
                            last_punct_idx = i
                        current_dur = w["end"] - chunk_start
                        if current_dur > max_segment_duration and last_punct_idx >= 0:
                            split_end = remaining[last_punct_idx]["end"]
                            split_text = " ".join(w["word"] for w in remaining[:last_punct_idx + 1]).strip()
                            if split_text:
                                split_segments.append({
                                    "start": chunk_start,
                                    "end": split_end,
                                    "text": split_text,
                                    "speaker": None,
                                    "words": None,
                                })
                            remaining = remaining[last_punct_idx + 1:]
                            break
                    else:
                        if chunk_text:
                            split_segments.append({
                                "start": chunk_start,
                                "end": remaining[-1]["end"],
                                "text": " ".join(chunk_text).strip(),
                                "speaker": None,
                                "words": None,
                            })
                        remaining = []
            result_segments = split_segments

        if max_segment_duration > 0 and len(result_segments) > 1:
            merged = [result_segments[0]]
            for seg in result_segments[1:]:
                text_len = len(seg["text"])
                word_count = seg["text"].count(" ") + 1
                if text_len < 15 and word_count <= 4:
                    prev = merged[-1]
                    prev["text"] += " " + seg["text"]
                    prev["end"] = seg["end"]
                else:
                    merged.append(seg)
            result_segments = merged

        elapsed = time.time() - audio_start
        duration_str = f"{info.duration:.2f}s" if info and info.duration else "?"
        speed_str = f"{info.duration / elapsed:.2f}x" if info and info.duration and elapsed > 0 else "?"
        self._progress(f"已识别 {segment_count} 个片段 ({duration_str}, {speed_str})")

        if self._stopped:
            return []

        if diarize and PYANNOTE_AVAILABLE:
            self._log(f"Running diarization on {diarize_device or device}...")
            self._progress("正在运行说话人分离...")
            diarize_start = time.time()

            diar_device = diarize_device or device
            if diar_device == "cuda" and TORCH_AVAILABLE and torch.cuda.is_available():
                diar_device = "cuda"
            else:
                diar_device = "cpu"

            import soundfile as sf
            import numpy as np
            import subprocess as sp
            try:
                waveform, sr = sf.read(audio_path, dtype="float32")
            except Exception:
                self._log("soundfile cannot read source, decoding via ffmpeg...")
                ffmpeg = os.path.join(_bin_dir, "ffmpeg.exe")
                if not os.path.isfile(ffmpeg):
                    ffmpeg = "ffmpeg"
                temp_wav = audio_path + "_diar_temp.wav"
                sp.run([ffmpeg, "-y", "-i", audio_path, "-ar", "16000", "-ac", "1", "-f", "wav", temp_wav],
                       capture_output=True, text=True)
                waveform, sr = sf.read(temp_wav, dtype="float32")
                try:
                    os.remove(temp_wav)
                except Exception:
                    pass
            if waveform.ndim == 1:
                waveform = waveform[np.newaxis, :]
            else:
                waveform = waveform.T
            waveform = torch.from_numpy(waveform)
            waveform_dict = {"waveform": waveform, "sample_rate": sr}

            try:
                hf_token = os.environ.get("HF_TOKEN") or os.environ.get("HUGGINGFACE_TOKEN")
                pipeline = Pipeline.from_pretrained(
                    "pyannote/speaker-diarization-3.1",
                    token=hf_token,
                )
            except Exception:
                self._log("HF download failed, building local pipeline...")
                self._progress("使用本地说话人分离模型...")
                pipeline = self._build_local_diarization_pipeline()

            pipeline.to(torch.device(diar_device))
            diarization = pipeline(waveform_dict, min_speakers=min_speakers, max_speakers=max_speakers)
            result_segments = merge_diarization(result_segments, diarization)

            diar_elapsed = time.time() - diarize_start
            self._progress(f"说话人分离完成, 耗时 {diar_elapsed:.1f}s")

        elif diarize and not PYANNOTE_AVAILABLE:
            self._progress("警告: pyannote.audio 未安装, 跳过说话人分离")

        if output_dir and output_formats:
            os.makedirs(output_dir, exist_ok=True)
            base_name = os.path.splitext(os.path.basename(audio_path))[0]
            info_dict = {
                "language": info.language if info else None,
                "duration": info.duration if info else None,
            }

            for fmt in output_formats:
                fmt = fmt.strip().lower()
                writer = OUTPUT_WRITERS.get(fmt)
                if writer:
                    out_path = os.path.join(output_dir, f"{base_name}.{fmt}")
                    if fmt == "json":
                        writer(result_segments, out_path, info_dict)
                    else:
                        writer(result_segments, out_path)
                    self._log(f"Wrote {out_path}")
                else:
                    self._log(f"Unknown output format: {fmt}")

            self._progress(f"输出已保存至: {output_dir}")
            self._progress(f"Operation finished in: {time.time() - audio_start:.1f}s")

        return result_segments