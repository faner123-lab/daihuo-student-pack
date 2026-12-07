# -*- coding: utf-8 -*-
"""豆包（火山引擎）逐句配音直连工具（反重力 Antigravity / 本地通用版）

特点：
1. 自动读取学员本机的豆包配置（优先级：--config > 环境变量 DOUBAO_TTS_CONFIG > ~/学员素材包/豆包配音配置.txt > 环境变量 VOLC_*），全程绝不打印密钥。
2. 同时兼容「豆包语音合成模型 2.0（/api/v3/tts/unidirectional）」与「火山声音复刻 1.0（/api/v1/tts）」。
3. 支持发音修正表（只改读音，不改字幕原文）、逐句合成、首尾静音自动修剪、句尾 30ms 截断自动重录检测、单句重录（--only 3,5），直接输出渲染模板所需的 vo/01.wav… 和 vo/dur.txt（以及供墨线子句对齐参考的 vo/segs.json）。

常用命令：
  检查配置：      python doubao_tts.py --check
  真测一句：      python doubao_tts.py --check --test
  按稿子配音：    python doubao_tts.py --script 项目/配音稿.txt --out-vo 项目/vo --rate 15
  按项目直配：    python doubao_tts.py --project 项目文件夹 --rate 15
  只重配某几句：  python doubao_tts.py --project 项目文件夹 --only 2,5
"""
import argparse, base64, json, math, os, re, shutil, subprocess, sys, tempfile, time, urllib.error, urllib.request, uuid, wave

HERE = os.path.dirname(os.path.abspath(__file__))
PACK = os.environ.get("PACK") or os.path.dirname(HERE)
HOME_PACK = os.path.join(os.path.expanduser("~"), "学员素材包")
URL_V3 = "https://openspeech.bytedance.com/api/v3/tts/unidirectional"
URL_V1 = "https://openspeech.bytedance.com/api/v1/tts"
SR_V3 = 24000
SR_OUT = 48000
DEFAULT_STYLE = "真诚自然、节奏干脆有力、吐字清晰，每句读完干脆收住，句尾不拖音"


def read_utf8(path):
    with open(path, "r", encoding="utf-8-sig") as f:
        return f.read()


def _is_placeholder(val):
    if not val:
        return True
    bad = ("粘贴", "你的", "YOUR_", "<", "xxxx", "XXXX")
    return any(b in val for b in bad)


def ensure_user_config_template():
    """如果 ~/学员素材包 存在但还没有 豆包配音配置.txt，自动复制一份空白模板过去（绝不覆盖已有配置）。"""
    tpl = os.path.join(HERE, "豆包配音配置.模板.txt")
    if os.path.isdir(HOME_PACK) and os.path.exists(tpl):
        dst = os.path.join(HOME_PACK, "豆包配音配置.txt")
        if not os.path.exists(dst):
            try:
                shutil.copyfile(tpl, dst)
            except Exception:
                pass
        fix_tpl = os.path.join(HERE, "发音修正.模板.txt")
        fix_dst = os.path.join(HOME_PACK, "发音修正.txt")
        if os.path.exists(fix_tpl) and not os.path.exists(fix_dst):
            try:
                shutil.copyfile(fix_tpl, fix_dst)
            except Exception:
                pass


def load_config(explicit_path=None):
    """读取豆包配置，返回 dict(appid, token, voice, style, cluster, source, ok, missing)。绝不返回打印用的敏感明文日志。"""
    ensure_user_config_template()
    cfg = {
        "appid": os.environ.get("VOLC_APPID", "").strip(),
        "token": (os.environ.get("VOLC_ACCESS_TOKEN") or os.environ.get("VOLC_TOKEN") or "").strip(),
        "voice": (os.environ.get("VOLC_SPEAKER_ID") or os.environ.get("VOLC_VOICE") or "").strip(),
        "style": os.environ.get("VOLC_STYLE", "").strip(),
        "cluster": os.environ.get("VOLC_CLUSTER", "volcano_icl").strip(),
        "source": "环境变量",
    }
    candidates = []
    if explicit_path:
        candidates.append(explicit_path)
    if os.environ.get("DOUBAO_TTS_CONFIG"):
        candidates.append(os.environ["DOUBAO_TTS_CONFIG"])
    candidates.extend([
        os.path.join(HOME_PACK, "豆包配音配置.txt"),
        os.path.join(PACK, "豆包配音配置.txt"),
        os.path.join(os.path.expanduser("~"), ".doubao_tts.txt"),
    ])
    used_files = []
    for p in candidates:
        if p and os.path.isfile(p):
            for raw_line in read_utf8(p).splitlines():
                line = raw_line.strip()
                if not line or line.startswith("#"):
                    continue
                norm = line.replace("：", ":")
                if ":" not in norm:
                    continue
                k, v = norm.split(":", 1)
                k = k.strip().upper()
                v = v.strip()
                if _is_placeholder(v):
                    continue
                if k in ("APPID", "APP_ID", "VOLC_APPID") and not cfg["appid"]:
                    cfg["appid"] = v
                    used_files.append(p)
                elif k in ("TOKEN", "ACCESS_TOKEN", "VOLC_TOKEN", "VOLC_ACCESS_TOKEN") and not cfg["token"]:
                    cfg["token"] = v
                    used_files.append(p)
                elif k in ("VOICE", "SPEAKER", "SPEAKER_ID", "VOLC_SPEAKER_ID", "音色") and not cfg["voice"]:
                    cfg["voice"] = v.split()[0]
                    used_files.append(p)
                elif k in ("STYLE", "风格") and not cfg["style"]:
                    cfg["style"] = v
                elif k in ("CLUSTER", "VOLC_CLUSTER") and v:
                    cfg["cluster"] = v
    if used_files:
        cfg["source"] = used_files[0]
    for key in ("appid", "token", "voice"):
        if _is_placeholder(cfg[key]):
            cfg[key] = ""
    missing = [label for key, label in (("appid", "APPID"), ("token", "TOKEN"), ("voice", "VOICE(音色ID)")) if not cfg[key]]
    cfg["ok"] = len(missing) == 0
    cfg["missing"] = missing
    if not cfg["style"]:
        cfg["style"] = DEFAULT_STYLE
    return cfg


def load_fixes(project_dir=None):
    paths = []
    if project_dir:
        paths.append(os.path.join(project_dir, "发音修正.txt"))
    paths.extend([
        os.path.join(HOME_PACK, "发音修正.txt"),
        os.path.join(PACK, "发音修正.txt"),
        os.path.join(HERE, "发音修正.模板.txt"),
    ])
    fixes = []
    seen = set()
    for p in paths:
        if p and os.path.isfile(p):
            for raw_line in read_utf8(p).splitlines():
                line = raw_line.strip()
                if not line or line.startswith("#"):
                    continue
                for sep in ("→", "->", "=>", "="):
                    if sep in line:
                        a, b = line.split(sep, 1)
                        a, b = a.strip(), b.strip()
                        if a and a not in seen:
                            fixes.append((a, b))
                            seen.add(a)
                        break
    fixes.sort(key=lambda x: -len(x[0]))
    return fixes


def apply_fixes(text, fixes):
    for a, b in fixes:
        text = text.replace(a, b)
    return text


def resource_ids(voice):
    if voice.startswith("S_"):
        return ["seed-icl-2.0", "seed-icl-1.0"]
    if "_uranus_" in voice or voice.startswith("saturn_"):
        return ["seed-tts-2.0", "seed-tts-1.0"]
    return ["seed-tts-2.0", "seed-tts-1.0", "seed-icl-2.0", "seed-icl-1.0"]


def synth_v3(cfg, text, voice, style, rate):
    """豆包语音合成 2.0（/api/v3/tts/unidirectional），返回 (raw_wav_bytes_24k, rid_or_err, ok)"""
    last_err = ""
    for rid in resource_ids(voice):
        add = {"context_texts": [style]} if style else {}
        body = {
            "user": {"uid": "student-pack"},
            "req_params": {
                "text": text,
                "speaker": voice,
                "audio_params": {
                    "format": "pcm",
                    "sample_rate": SR_V3,
                    "speech_rate": int(rate),
                    "enable_timestamp": True,
                },
                "additions": json.dumps(add, ensure_ascii=False),
            },
        }
        req = urllib.request.Request(
            URL_V3,
            data=json.dumps(body, ensure_ascii=False).encode("utf-8"),
            method="POST",
            headers={
                "Content-Type": "application/json",
                "X-Api-App-Id": cfg["appid"],
                "X-Api-Access-Key": cfg["token"],
                "X-Api-Resource-Id": rid,
                "X-Api-Request-Id": str(uuid.uuid4()),
            },
        )
        try:
            with urllib.request.urlopen(req, timeout=120) as r:
                raw = r.read().decode("utf-8", "ignore")
        except urllib.error.HTTPError as e:
            msg = e.read().decode("utf-8", "ignore")[:300]
            last_err = f"HTTP {e.code} ({rid}): {msg}"
            continue
        except urllib.error.URLError as e:
            return b"", f"网络无法连接火山引擎：{e}", False
        pcm = bytearray()
        err = ""
        for line in raw.splitlines():
            line = line.strip()
            if not line:
                continue
            try:
                j = json.loads(line)
            except Exception:
                continue
            code = j.get("code")
            if code == 0 and j.get("data"):
                pcm += base64.b64decode(j["data"])
            elif code not in (0, 20000000):
                err = f"code={code} msg={j.get('message')} ({rid})"
        if pcm:
            buf = tempfile.NamedTemporaryFile(suffix=".wav", delete=False)
            buf.close()
            with wave.open(buf.name, "wb") as w:
                w.setnchannels(1)
                w.setsampwidth(2)
                w.setframerate(SR_V3)
                w.writeframes(bytes(pcm))
            data = open(buf.name, "rb").read()
            os.unlink(buf.name)
            return data, rid, True
        last_err = err or f"未返回音频数据 ({rid})"
    return b"", last_err, False


def synth_v1(cfg, text, voice, rate):
    """兼容旧版火山声音复刻 1.0（/api/v1/tts），rate(-50~100) 换算为 speed_ratio(0.5~2.0)。"""
    speed_ratio = max(0.5, min(2.0, 1.0 + float(rate) / 100.0))
    clusters = [cfg.get("cluster") or "volcano_icl"]
    if not voice.startswith("S_") and "volcano_tts" not in clusters:
        clusters.insert(0, "volcano_tts")
    elif "volcano_tts" not in clusters:
        clusters.append("volcano_tts")
    last_err = ""
    for cl in clusters:
        body = {
            "app": {"appid": cfg["appid"], "token": cfg["token"], "cluster": cl},
            "user": {"uid": "student-pack"},
            "audio": {"voice_type": voice, "encoding": "mp3", "speed_ratio": round(speed_ratio, 2)},
            "request": {"reqid": str(uuid.uuid4()), "text": text, "operation": "query"},
        }
        req = urllib.request.Request(
            URL_V1,
            data=json.dumps(body, ensure_ascii=False).encode("utf-8"),
            headers={"Content-Type": "application/json", "Authorization": "Bearer;" + cfg["token"]},
        )
        try:
            res = json.loads(urllib.request.urlopen(req, timeout=90).read().decode("utf-8", "ignore"))
        except Exception as e:
            last_err = f"v1({cl}): {e}"
            continue
        if res.get("code") == 3000 and res.get("data"):
            return base64.b64decode(res["data"]), f"v1:{cl}", True
        last_err = f"v1({cl}) code={res.get('code')} msg={str(res.get('message', ''))[:160]}"
    return b"", last_err, False


def synthesize_raw(cfg, text, voice=None, style=None, rate=15):
    """优先走豆包 2.0 v3 接口，失败自动回退火山 1.0 v1 接口。返回 (bytes, ext, backend_tag)。"""
    v = voice or cfg["voice"]
    st = style if style is not None else cfg["style"]
    data, tag, ok = synth_v3(cfg, text, v, st, rate)
    if ok:
        return data, ".wav", tag
    data1, tag1, ok1 = synth_v1(cfg, text, v, rate)
    if ok1:
        return data1, ".mp3", tag1
    sys.exit(f"【豆包配音合成失败】\n- v3 接口：{tag}\n- v1 接口：{tag1}\n请检查「豆包配音配置.txt」里的 APPID / TOKEN / VOICE 是否填写正确，以及对应音色和字数包是否已开通。")


def process_line_wav(raw_bytes, raw_ext, out_wav_path):
    """转 48kHz 单声道 WAV，精准裁掉首尾多余静音（保留句内逗号停顿 + 首尾 35ms 自然余量 + 15ms 淡入淡出），并测句尾 30ms 归一化 RMS。"""
    import numpy as np
    from scipy.io import wavfile

    tmp_in = tempfile.NamedTemporaryFile(suffix=raw_ext, delete=False)
    tmp_in.write(raw_bytes)
    tmp_in.close()
    tmp_wav = tempfile.NamedTemporaryFile(suffix=".wav", delete=False)
    tmp_wav.close()
    try:
        subprocess.run(
            ["ffmpeg", "-nostdin", "-v", "error", "-y", "-i", tmp_in.name, "-ar", str(SR_OUT), "-ac", "1", tmp_wav.name],
            check=True,
        )
        sr, arr = wavfile.read(tmp_wav.name)
        x = arr.astype(np.float32) / 32768.0
        peak = float(np.abs(x).max()) + 1e-9
        xn = x / peak

        # 合成刚结束时的原始末端检测（在裁剪静音前，如果最后一个非零窗口就是高能量陡断，说明接口句尾截断）
        win = max(1, int(sr * 0.01))
        n_win = len(xn) // win
        if n_win >= 4:
            rms_env = np.sqrt((xn[: n_win * win].reshape(n_win, win) ** 2).mean(axis=1))
            active_idx = np.where(rms_env > 0.018)[0]
            if len(active_idx) > 0:
                first_w, last_w = int(active_idx[0]), int(active_idx[-1])
                pad_head = int(sr * 0.030)
                pad_tail = int(sr * 0.045)
                s0 = max(0, first_w * win - pad_head)
                s1 = min(len(x), (last_w + 1) * win + pad_tail)
                # 判断原始音频末尾是否紧贴最后一帧且能量未自然衰减（疑似截断）
                raw_tail_30 = xn[max(0, (last_w + 1) * win - int(sr * 0.03)) : min(len(xn), (last_w + 1) * win + int(sr * 0.02))]
                tail_near_end = (len(xn) - (last_w + 1) * win) < int(sr * 0.025)
                raw_tail_rms = float(np.sqrt((raw_tail_30 ** 2).mean())) if len(raw_tail_30) else 0.0
                truncated = bool(tail_near_end and raw_tail_rms > 0.08)
                trimmed = x[s0:s1].copy()
            else:
                trimmed = x.copy()
                truncated = False
        else:
            trimmed = x.copy()
            truncated = False

        # 首尾柔和淡入 12ms / 淡出 25ms，保证最终文件末端 30ms RMS 平滑收干净
        fi = min(len(trimmed) // 4, int(sr * 0.012))
        fo = min(len(trimmed) // 3, int(sr * 0.025))
        if fi > 1:
            trimmed[:fi] *= np.linspace(0.0, 1.0, fi, dtype=np.float32)
        if fo > 1:
            trimmed[-fo:] *= np.linspace(1.0, 0.0, fo, dtype=np.float32)

        tail30 = trimmed[-int(sr * 0.03) :] / (float(np.abs(trimmed).max()) + 1e-9)
        final_tail_rms = float(np.sqrt((tail30 ** 2).mean())) if len(tail30) else 0.0

        os.makedirs(os.path.dirname(os.path.abspath(out_wav_path)), exist_ok=True)
        wavfile.write(out_wav_path, sr, (np.clip(trimmed, -1.0, 1.0) * 32767).astype(np.int16))
        dur = round(len(trimmed) / float(sr), 3)
        return dur, truncated, round(final_tail_rms, 4)
    finally:
        for p in (tmp_in.name, tmp_wav.name):
            if os.path.exists(p):
                try:
                    os.unlink(p)
                except Exception:
                    pass


def detect_clause_segs(wav_path, line_text, dur):
    """按标点切分子句，尝试用 silencedetect 找句内停顿，失败或数量不匹配时按字数比例分配，供墨线 segs.json 使用。"""
    parts = [re.sub(r"[，。！？：、；,.!?:;]$", "", p) for p in re.findall(r"[^，。！？：、；]+[，。！？：、；]?", line_text) if p.strip()]
    if not parts:
        parts = [line_text]
    if len(parts) == 1:
        return [{"text": parts[0], "start": 0.0, "end": dur}]
    r = subprocess.run(
        ["ffmpeg", "-nostdin", "-i", wav_path, "-af", "silencedetect=noise=-36dB:d=0.08", "-f", "null", "-"],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    mids = []
    starts = [float(x) for x in re.findall(r"silence_start:\s*([\d.]+)", r.stderr)]
    ends = [float(x) for x in re.findall(r"silence_end:\s*([\d.]+)", r.stderr)]
    for s, e in zip(starts, ends):
        mid = (s + e) / 2.0
        if 0.08 < mid < dur - 0.08:
            mids.append(round(mid, 3))
    if len(mids) == len(parts) - 1:
        edges = [0.0] + mids + [dur]
    else:
        weights = [max(1, len(c)) for c in parts]
        tot = float(sum(weights))
        acc = 0.0
        edges = [0.0]
        for w in weights[:-1]:
            acc += dur * (w / tot)
            edges.append(round(acc, 3))
        edges.append(dur)
    return [{"text": c, "start": edges[i], "end": edges[i + 1]} for i, c in enumerate(parts)]


def parse_script_file(script_path):
    raw = read_utf8(script_path)
    meta = {"voice": "", "style": "", "rate": None}
    body = raw
    if "\n---" in raw or raw.strip().startswith("---"):
        parts = re.split(r"(?m)^---\s*$", raw, maxsplit=1)
        if len(parts) == 2:
            head, body = parts
            for line in head.splitlines():
                norm = line.strip().replace("：", ":")
                if ":" not in norm:
                    continue
                k, v = norm.split(":", 1)
                k, v = k.strip().upper(), v.strip()
                if k in ("音色", "VOICE", "SPEAKER") and v:
                    meta["voice"] = v.split()[0]
                elif k in ("风格", "STYLE") and v:
                    meta["style"] = v
                elif k in ("语速", "RATE") and v:
                    try:
                        meta["rate"] = int(v)
                    except ValueError:
                        pass
    lines = [l.strip() for l in body.splitlines() if l.strip() and not l.strip().startswith("#")]
    return meta, lines


def main():
    ap = argparse.ArgumentParser(description="豆包（火山引擎）逐句配音直连工具")
    ap.add_argument("--config", help="指定豆包配音配置文件路径")
    ap.add_argument("--check", action="store_true", help="检查豆包配音配置是否就绪（不打印密钥）")
    ap.add_argument("--test", action="store_true", help="配合 --check 真实合成一句测试音频")
    ap.add_argument("--project", help="项目文件夹（自动读取 project.json 里的 lines 或 配音稿.txt，输出到 项目/vo/）")
    ap.add_argument("--script", help="配音稿 txt（一句一行，可选 --- 头部设置）")
    ap.add_argument("--out-vo", help="输出 vo 目录（默认 项目/vo）")
    ap.add_argument("--voice", help="覆盖音色 ID")
    ap.add_argument("--style", help="覆盖语气风格提示（豆包 2.0 支持）")
    ap.add_argument("--rate", type=int, default=None, help="语速（-50~100，3D科普推荐 10~15，墨线健身推荐 30）")
    ap.add_argument("--only", help="只重配指定句号（1 起，逗号分隔，如 --only 2,5）")
    ap.add_argument("--text", help="单句合成模式：要合成的文本")
    ap.add_argument("--output", help="单句合成模式：输出文件路径")
    args = ap.parse_args()

    cfg = load_config(args.config)
    default_cfg_path = os.path.join(HOME_PACK, "豆包配音配置.txt")

    if args.check:
        if cfg["ok"]:
            print(f"[OK]   豆包配音配置已就绪（音色：{cfg['voice']}，配置来源：{cfg['source']}）")
            if args.test:
                raw_b, ext, tag = synthesize_raw(cfg, "你好，配音连通测试正常。", rate=10)
                ok_sz = len(raw_b) > 1000
                print(f"[{'OK' if ok_sz else '失败'}] 真实合成测试通过（通道：{tag}）")
                sys.exit(0 if ok_sz else 1)
            sys.exit(0)
        else:
            print(f"[未配置] 豆包配音缺少：{', '.join(cfg['missing'])}")
            print(f"  -> 请用记事本打开 {default_cfg_path} ，填入火山控制台的 APPID、TOKEN 和 VOICE（音色ID）后保存。")
            sys.exit(1)

    if not cfg["ok"]:
        sys.exit(
            f"【豆包配音尚未配置】缺少：{', '.join(cfg['missing'])}\n"
            f"请用记事本打开：{default_cfg_path}\n"
            f"填入你的 APPID、TOKEN、VOICE 后保存，再让反重力继续配音。"
        )

    # 兼容旧版单句调用：--text "..." --output xxx.mp3/wav
    if args.text and args.output:
        fixes = load_fixes()
        spoken = apply_fixes(args.text, fixes)
        rate = args.rate if args.rate is not None else 10
        raw_b, ext, tag = synthesize_raw(cfg, spoken, voice=args.voice, style=args.style, rate=rate)
        if args.output.lower().endswith(".wav"):
            dur, _, _ = process_line_wav(raw_b, ext, args.output)
            print(f"OK {args.output} ({dur}s, {tag})")
        else:
            os.makedirs(os.path.dirname(os.path.abspath(args.output)), exist_ok=True)
            if ext == ".mp3":
                open(args.output, "wb").write(raw_b)
            else:
                tmp_w = tempfile.NamedTemporaryFile(suffix=ext, delete=False)
                tmp_w.write(raw_b)
                tmp_w.close()
                subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-y", "-i", tmp_w.name, args.output], check=True)
                os.unlink(tmp_w.name)
            print(f"OK {args.output} ({tag})")
        return

    # 确定项目与台词列表
    proj_dir = os.path.abspath(args.project) if args.project else None
    script_path = args.script
    if proj_dir and not script_path:
        cand_txt = os.path.join(proj_dir, "配音稿.txt")
        if os.path.isfile(cand_txt):
            script_path = cand_txt

    meta = {"voice": "", "style": "", "rate": None}
    lines = []
    if script_path:
        meta, lines = parse_script_file(script_path)
    elif proj_dir:
        pj = os.path.join(proj_dir, "project.json")
        if not os.path.isfile(pj):
            sys.exit(f"找不到 {pj} 或 配音稿.txt，请先准备文案或指定 --script。")
        lines = json.loads(read_utf8(pj)).get("lines", [])
    else:
        ap.print_help()
        sys.exit(1)

    if not lines:
        sys.exit("配音文案为空，请检查配音稿或 project.json 的 lines。")

    vo_dir = os.path.abspath(args.out_vo) if args.out_vo else (os.path.join(proj_dir, "vo") if proj_dir else os.path.join(os.path.dirname(os.path.abspath(script_path)), "vo"))
    os.makedirs(vo_dir, exist_ok=True)

    voice = args.voice or meta["voice"] or cfg["voice"]
    style = args.style or meta["style"] or cfg["style"]
    rate = args.rate if args.rate is not None else (meta["rate"] if meta["rate"] is not None else 15)
    fixes = load_fixes(proj_dir)
    only_set = {int(x.strip()) for x in args.only.split(",") if x.strip()} if args.only else None

    print(f"== 豆包逐句配音开始 ==\n音色：{voice} | 语速：{rate} | 共 {len(lines)} 句 | 输出目录：{vo_dir}")
    dur_map = {}
    dur_file = os.path.join(vo_dir, "dur.txt")
    if os.path.isfile(dur_file):
        for l in read_utf8(dur_file).splitlines():
            if l.strip():
                k, v = l.split()
                dur_map[int(k)] = float(v)

    segs_all = {}
    segs_file = os.path.join(vo_dir, "segs.json")
    if os.path.isfile(segs_file):
        try:
            segs_all = json.loads(read_utf8(segs_file))
        except Exception:
            segs_all = {}

    warn_lines = []
    for idx, orig_line in enumerate(lines, 1):
        out_wav = os.path.join(vo_dir, f"{idx:02d}.wav")
        if only_set and idx not in only_set:
            if idx not in dur_map and os.path.isfile(out_wav):
                from scipy.io import wavfile
                sr0, a0 = wavfile.read(out_wav)
                dur_map[idx] = round(len(a0) / float(sr0), 3)
            continue

        spoken = apply_fixes(orig_line, fixes)
        # 确保结尾有收尾标点，减少 TTS 句尾悬空截断概率
        if not re.search(r"[。！？.!?…]$", spoken):
            spoken_try = spoken + "。"
        else:
            spoken_try = spoken

        print(f"  [{idx:02d}/{len(lines):02d}] {orig_line} ...", end="", flush=True)
        dur, truncated, tail_rms, tag = 0.0, False, 0.0, ""
        for attempt in range(1, 4):
            q_text = spoken_try if attempt == 1 else (spoken_try + "。")
            raw_b, ext, tag = synthesize_raw(cfg, q_text, voice=voice, style=style, rate=rate)
            dur, truncated, tail_rms = process_line_wav(raw_b, ext, out_wav)
            if not truncated:
                break
            print(f" (疑似句尾截断，自动重录第{attempt}次)", end="", flush=True)

        dur_map[idx] = dur
        segs_all[str(idx)] = detect_clause_segs(out_wav, orig_line, dur)
        flag = " [注意:请人工试听句尾]" if truncated else ""
        if truncated:
            warn_lines.append(idx)
        print(f" -> {dur:.2f}s ({tag}){flag}")

    dur_lines = [f"{i} {dur_map.get(i, 0.0):.3f}" for i in range(1, len(lines) + 1)]
    with open(dur_file, "w", encoding="utf-8") as f:
        f.write("\n".join(dur_lines) + "\n")
    with open(segs_file, "w", encoding="utf-8") as f:
        json.dump(segs_all, f, ensure_ascii=False, indent=2)

    total_sec = sum(dur_map.get(i, 0.0) for i in range(1, len(lines) + 1))
    print(f"\n配音完成！共 {len(lines)} 句，净语音总长 {total_sec:.2f} 秒。")
    print(f"- 时长表：{dur_file}\n- 子句表：{segs_file}")
    if warn_lines:
        print(f"[提醒] 第 {','.join(map(str, warn_lines))} 句检测到句尾能量偏高，建议试听；如需重配可运行：--only {','.join(map(str, warn_lines))}")


if __name__ == "__main__":
    main()
