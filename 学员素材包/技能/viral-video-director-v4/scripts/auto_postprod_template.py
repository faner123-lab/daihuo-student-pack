#!/usr/bin/env python3
"""Viral Video Director v4.0 — 自助审片、5fps接缝抽帧、精准拼剪、720p升采与双色字幕一键脚本模板.

用法：
  1. 先跑审片探测（提取词级时间戳 + 头尾音频能量 + A尾5fps接缝拼图）：
       python auto_postprod_template.py inspect --a 试片/A段_v1.mp4 --b 试片/B段_v1.mp4 --work 成片工程
  2. 根据实测时间戳微调下方 SUBTITLES 与起止剪辑点后，执行成片构建（无字幕720p母版 + 烧录双色标黄字幕成片 + 20格抽帧核验图）：
       python auto_postprod_template.py build --a 试片/A段_v1.mp4 --b 试片/B段_v1.mp4 --work 成片工程 --out 成片交付/最终成片_720p_v1.mp4 --a-end 14.70 --b-start 0.10 --b-end 14.80
"""
import argparse
import json
import subprocess
import wave
from pathlib import Path

import numpy as np

GOLD = r"{\c&H0038EBFF&}"
WHITE = r"{\c&H00FFFFFF&}"

ASS_HEADER = """[Script Info]
ScriptType: v4.00+
PlayResX: 1280
PlayResY: 720
WrapStyle: 2
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Main,Microsoft YaHei,46,&H00FFFFFF,&H00FFFFFF,&H00000000,&H78000000,-1,0,0,0,100,100,0.8,0,1,3.5,1.6,2,48,48,44,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""

# 示例字幕表（按 inspect 实测词级时间戳替换为你的官方正字，核心数字/金句用 GOLD/WHITE 包裹）
DEFAULT_EVENTS = f"""Dialogue: 0,0:00:02.00,0:00:04.20,Main,,0,0,0,,示例字幕：连续完成{GOLD}20个俯卧撑{WHITE}
"""


def run_inspect(src_a: Path, src_b: Path, work: Path) -> None:
    from faster_whisper import WhisperModel

    work.mkdir(parents=True, exist_ok=True)
    for name, src in [("A", src_a), ("B", src_b)]:
        wavp = work / f"{name}_16k.wav"
        subprocess.run(
            ["ffmpeg", "-y", "-v", "error", "-i", str(src), "-vn", "-ac", "1", "-ar", "16000", "-c:a", "pcm_s16le", str(wavp)],
            check=True,
        )

    # 抽 A 尾最后 2 秒 5fps 拼图，用于肉眼掐准最高动势切点
    subprocess.run(
        [
            "ffmpeg", "-y", "-v", "error", "-ss", "13.0", "-i", str(src_a),
            "-vf", "fps=5,scale=320:180,tile=5x2", "-frames:v", "1",
            str(work / "A_tail_5fps.jpg"),
        ],
        check=True,
    )

    model = WhisperModel("small", device="cpu", compute_type="int8", local_files_only=True)
    out = {}
    for name in ["A", "B"]:
        wavp = work / f"{name}_16k.wav"
        with wave.open(str(wavp), "rb") as f:
            sr = f.getframerate()
            audio = np.frombuffer(f.readframes(f.getnframes()), dtype=np.int16).astype(np.float32) / 32768.0
        dur = len(audio) / sr
        segs, _ = model.transcribe(audio, language="zh", word_timestamps=True)
        res = [
            {
                "start": round(s.start, 3),
                "end": round(s.end, 3),
                "text": s.text,
                "words": [{"s": round(w.start, 3), "e": round(w.end, 3), "w": w.word} for w in (s.words or [])],
            }
            for s in segs
        ]
        rms_head = [round(float(np.sqrt(np.mean(audio[int(t * sr):int((t + 0.1) * sr)] ** 2))), 4) for t in [i * 0.1 for i in range(10)]]
        tail_base = max(0.0, dur - 1.0)
        rms_tail = [round(float(np.sqrt(np.mean(audio[int((tail_base + t) * sr):int((tail_base + t + 0.1) * sr)] ** 2))), 4) for t in [i * 0.1 for i in range(10)]]
        out[name] = {"duration": round(dur, 3), "segments": res, "rms_head": rms_head, "rms_tail": rms_tail}

    (work / "ab_whisper_words.json").write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
    for name in ["A", "B"]:
        print(f"=== {name} (dur={out[name]['duration']}s) ===")
        print("  head RMS:", out[name]["rms_head"])
        print("  tail RMS:", out[name]["rms_tail"])
        for s in out[name]["segments"]:
            print(f"  [{s['start']:6.3f} -> {s['end']:6.3f}] {s['text']}")


def run_build(src_a: Path, src_b: Path, work: Path, out_mp4: Path, a_end: float, b_start: float, b_end: float, ass_file: Path | None) -> None:
    work.mkdir(parents=True, exist_ok=True)
    out_mp4.parent.mkdir(parents=True, exist_ok=True)

    master_clean = work / "master_720p_nosub.mp4"
    total_dur = a_end + (b_end - b_start)
    fade_out_d = 0.20
    fade_out_st = max(0.0, total_dur - fade_out_d)

    fc = (
        f"[0:v]trim=start=0:end={a_end:.2f},setpts=PTS-STARTPTS,fps=30,"
        "scale=1280:720:flags=lanczos,unsharp=3:3:0.35:3:3:0.0,setsar=1[v0];"
        f"[1:v]trim=start={b_start:.2f}:end={b_end:.2f},setpts=PTS-STARTPTS,fps=30,"
        "scale=1280:720:flags=lanczos,unsharp=3:3:0.35:3:3:0.0,setsar=1[v1];"
        "[v0][v1]concat=n=2:v=1:a=0[vout];"
        "[0:a]aresample=48000,aformat=sample_fmts=fltp:channel_layouts=stereo,"
        f"atrim=start=0:end={a_end:.2f},asetpts=PTS-STARTPTS[a0];"
        "[1:a]aresample=48000,aformat=sample_fmts=fltp:channel_layouts=stereo,"
        f"atrim=start={b_start:.2f}:end={b_end:.2f},asetpts=PTS-STARTPTS[a1];"
        "[a0][a1]acrossfade=d=0.02:c1=tri:c2=tri,"
        f"afade=t=out:st={fade_out_st:.2f}:d={fade_out_d:.2f},"
        "loudnorm=I=-14:TP=-1.5:LRA=9[aout]"
    )

    subprocess.run(
        [
            "ffmpeg", "-y", "-v", "error",
            "-i", str(src_a), "-i", str(src_b),
            "-filter_complex", fc,
            "-map", "[vout]", "-map", "[aout]",
            "-c:v", "libx264", "-crf", "16", "-preset", "slow", "-pix_fmt", "yuv420p",
            "-c:a", "aac", "-b:a", "192k", "-ar", "48000",
            "-movflags", "+faststart",
            str(master_clean),
        ],
        check=True,
    )

    if ass_file is None:
        ass_file = work / "captions_v1.ass"
        if not ass_file.exists():
            ass_file.write_text(ASS_HEADER + DEFAULT_EVENTS, encoding="utf-8-sig")

    ass_escaped = str(ass_file.resolve()).replace("\\", "/").replace(":", r"\:")
    subprocess.run(
        [
            "ffmpeg", "-y", "-v", "error",
            "-i", str(master_clean),
            "-vf", f"ass='{ass_escaped}'",
            "-c:v", "libx264", "-crf", "17", "-preset", "slow", "-pix_fmt", "yuv420p",
            "-c:a", "copy",
            "-movflags", "+faststart",
            str(out_mp4),
        ],
        check=True,
    )

    sheet = out_mp4.with_name(out_mp4.stem + "_抽帧核验.jpg")
    step = max(0.5, total_dur / 20.0)
    subprocess.run(
        [
            "ffmpeg", "-y", "-v", "error", "-i", str(out_mp4),
            "-vf", f"fps=1/{step:.2f},scale=320:180,tile=5x4", "-frames:v", "1",
            str(sheet),
        ],
        check=True,
    )
    print("DONE:", out_mp4)
    print("SHEET:", sheet)


def main() -> None:
    p = argparse.ArgumentParser(description="Self-service post-production pipeline for Viral Video Director v4.0.")
    sub = p.add_subparsers(dest="cmd", required=True)

    p_in = sub.add_parser("inspect")
    p_in.add_argument("--a", type=Path, required=True)
    p_in.add_argument("--b", type=Path, required=True)
    p_in.add_argument("--work", type=Path, required=True)

    p_bd = sub.add_parser("build")
    p_bd.add_argument("--a", type=Path, required=True)
    p_bd.add_argument("--b", type=Path, required=True)
    p_bd.add_argument("--work", type=Path, required=True)
    p_bd.add_argument("--out", type=Path, required=True)
    p_bd.add_argument("--a-end", type=float, default=14.85)
    p_bd.add_argument("--b-start", type=float, default=0.00)
    p_bd.add_argument("--b-end", type=float, default=14.80)
    p_bd.add_argument("--ass", type=Path, default=None)

    args = p.parse_args()
    if args.cmd == "inspect":
        run_inspect(args.a, args.b, args.work)
    else:
        run_build(args.a, args.b, args.work, args.out, args.a_end, args.b_start, args.b_end, args.ass)


if __name__ == "__main__":
    main()
