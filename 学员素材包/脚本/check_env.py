# -*- coding: utf-8 -*-
"""学员环境检查（反重力 Antigravity / Claude / Codex 通用跨平台版）：
  完整环境 + 配音检查：  python check_env.py
  只查豆包配音配置：     python check_env.py --only-tts
  真实合成一句测试配音： python check_env.py --test-tts
只检查“有没有”，绝不读取打印任何密钥明文。"""
import glob, os, shutil, subprocess, sys

ok_all = True
HERE = os.path.dirname(os.path.abspath(__file__))
PACK = os.environ.get("PACK") or os.path.dirname(HERE)
ONLY_TTS = "--only-tts" in sys.argv

FONT_CANDS = [
    "/usr/share/fonts/opentype/noto/NotoSansCJK-Black.ttc",
    "/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc",
    "C:/Windows/Fonts/msyhbd.ttc",
    "C:/Windows/Fonts/msyh.ttc",
    "/System/Library/Fonts/PingFang.ttc",
]
EMOJI_CANDS = [
    "/usr/share/fonts/truetype/noto/NotoColorEmoji.ttf",
    "C:/Windows/Fonts/seguiemj.ttf",
    "/System/Library/Fonts/Apple Color Emoji.ttc",
]


def line(ok, name, tip="", required=True):
    global ok_all
    if not ok and required:
        ok_all = False
    tag = "[OK]   " if ok else ("[缺失] " if required else "[可选] ")
    print(tag + name + ("" if ok else "  -> " + tip))


def pick_existing(env_key, cands):
    p = os.environ.get(env_key)
    if p and os.path.exists(p):
        return p
    for c in cands:
        if os.path.exists(c):
            return c
    return None


if not ONLY_TTS:
    print("== 1. 基础工具 ==")
    line(sys.version_info >= (3, 8), f"Python {sys.version.split()[0]} (需 3.8+)", "安装 Python 3.8+")
    for exe in ("ffmpeg", "ffprobe"):
        line(shutil.which(exe) is not None, exe, "安装 ffmpeg 并加入系统 PATH")
    for mod in ("numpy", "PIL", "scipy"):
        try:
            __import__(mod)
            line(True, "Python 库 " + mod)
        except Exception:
            line(False, "Python 库 " + mod, f"{sys.executable} -m pip install numpy pillow scipy")

    print("== 2. 字体（跨平台自动匹配） ==")
    f_hit = pick_existing("FONT_PATH", FONT_CANDS)
    line(bool(f_hit), "中文粗体字体" + (f" ({f_hit})" if f_hit else ""), "安装微软雅黑粗体 / 苹方 / Noto Sans CJK SC，或设环境变量 FONT_PATH")
    e_hit = pick_existing("EMOJI_FONT", EMOJI_CANDS)
    line(bool(e_hit), "彩色 Emoji 字体" + (f" ({e_hit})" if e_hit else ""), "可选，不装仅影响阿炎花字里的彩色 Emoji", required=False)

    print("== 3. 素材包核心文件 ==")
    for f in ("doubao_tts.py", "huazi.py", "transitions.py", "sfxmix.py", "gridgrp.py", "build.py"):
        line(os.path.exists(os.path.join(HERE, f)), "脚本/" + f, "重新解压或更新学员素材包")
    need = ["呼_转场音效", "咻的一声", "砰_拳击", "齿轮_0.36", "字幕音效_嘭", "重击_短促", "仙尘音效", "嗖_转场1", "嗖_转场2", "冲击_带低频", "叮_收银机提示音1"]
    for n in need:
        line(os.path.exists(os.path.join(PACK, "音效库", n + ".wav")), "音效 " + n, "确认 学员素材包/音效库 完整")
    line(bool(glob.glob(os.path.join(PACK, "背景", "*.mp4"))), "黑色动态网格背景视频", "确认 学员素材包/背景 完整")
    line(os.path.exists(os.path.join(PACK, "镜头模板库", "镜头模板库_v0.md")), "镜头模板库", "确认 学员素材包/镜头模板库 完整")

    print("== 4. 背景音乐（按需自备） ==")
    print("[提示] 3D干货科普默认不带 BGM；做带货或墨线健身需要 BGM 时，请自备一首有授权的背景音乐（mp3/wav）。")

print("== 5. 豆包（火山引擎）配音配置 ==")
tts_script = os.path.join(HERE, "doubao_tts.py")
cmd = [sys.executable, tts_script, "--check"] + (["--test"] if "--test-tts" in sys.argv else [])
r = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace")
out_msg = (r.stdout + r.stderr).strip()
if out_msg:
    print(out_msg)
if r.returncode != 0:
    # 配音未配好时给出清晰提示，但不阻止先做分镜、出图和 H3 提示词
    print("[提示] 配音暂时没填好也不影响开工：可以先做分镜、出图、写 H3 提示词，到配音环节前填好即可。")

print("\n结论：" + ("剪辑与素材包环境全部就绪，可以正式开工！" if ok_all else "上面标 [缺失] 的基础环境请先补齐后再跑渲染。"))
