#!/usr/bin/env python3
"""Zero-latency (0.1s) dual-engine prompt gate for Viral Video Director v4.0.

Supports:
  --mode jimeng  (default) Seedance 2.5 Flash (@图片N / {台词} / no double quotes / no pink elephants)
  --mode wan3              LibTV Wan 3.0 ({{Node ...}} / Chinese quotes / clean hard cuts / word-count budget)
"""
import argparse
import pathlib
import re
import sys

sys.stdout.reconfigure(encoding="utf-8")

JIMENG_PINK_ELEPHANTS = [
    "对称走廊",
    "锅炉",
    "铁皮",
    "乌云",
    "废墟",
    "挂历",
    "双胞胎",
    "五胞胎",
    "无商标",
    "无标",
    "暗黑房间",
    "无字",
    "字母符号",
    "蚀刻",
]

WAN3_BANNED_PATTERNS = [
    "运动模糊甩镜",
    "极速水平动感甩镜",
    "Whip-Pan",
    "数字面板",
    "发光数字10",
]


def lint_jimeng(text: str, name: str, allow_short_glyphs: bool) -> int:
    sections = re.split(r"^##+\s+([^\n]+)$", text, flags=re.M)
    errors = []
    checked = 0

    for idx in range(1, len(sections), 2):
        title = sections[idx].strip()
        body = sections[idx + 1]
        code_match = re.search(r"```text\n(.*?)\n```", body, flags=re.S)
        if not code_match:
            continue
        checked += 1
        prompt = code_match.group(1)

        ref_match = re.search(r"\*\*本段 `--ref`\*\*[：:]\s*([^\n]+)", body)
        if ref_match:
            declared = set(re.findall(r"@(?:图片|音频|视频)\d+", ref_match.group(1)))
            used = set(re.findall(r"@(?:图片|音频|视频)\d+", prompt))
            if declared != used:
                errors.append(f"[{title}] --ref 不一致: 声明={sorted(declared)} vs 正文使用={sorted(used)}")

        if allow_short_glyphs:
            if '"' in prompt:
                errors.append(f"[{title}] 含英文直引号 '\"'（请统一用中文引号包裹 ≤4 字浮雕字）")
            for span in re.findall(r"\u201c([^\u201d]*)\u201d", prompt):
                if len(span) > 4:
                    errors.append(f"[{title}] 含超长双引号短语 “{span}”（易触发大白字标题）")
        else:
            for q in ('"', "\u201c", "\u201d"):
                if q in prompt:
                    errors.append(f"[{title}] 含双引号 {repr(q)}（即梦易触发屏幕糊出大白字）")

        for word in JIMENG_PINK_ELEPHANTS:
            if word in prompt:
                errors.append(f"[{title}] 含粉红大象/乱码触发词: {word}")

        spoken = re.findall(r"\{([^}]*)\}", prompt)
        if not spoken or any(not s.strip() for s in spoken):
            errors.append(f"[{title}] 缺少有效 {{台词}} 块或存在空花括号")

    if checked == 0:
        print(f"WARN: 未在 {name} 中检测到 ```text 提示词代码块")
        return 1
    if errors:
        print(f"FAIL [jimeng] ({len(errors)} 项拦截) - {name}:")
        for err in errors:
            print(f"  - {err}")
        return 1
    print(f"PASS [jimeng] (共校验 {checked} 段提示词，引号合规 / 0 粉红大象词 / --ref 匹配) - {name}")
    return 0


def lint_wan3(text: str, name: str) -> int:
    sections = re.split(r"^##+\s+([^\n]+)$", text, flags=re.M)
    errors = []
    warnings = []
    checked = 0

    for idx in range(1, len(sections), 2):
        title = sections[idx].strip()
        body = sections[idx + 1]
        code_match = re.search(r"```text\n(.*?)\n```", body, flags=re.S)
        if not code_match:
            continue
        checked += 1
        prompt = code_match.group(1)

        nodes = re.findall(r"\{\{Node\s+[^}]+\}\}", prompt)
        if not nodes:
            errors.append(f"[{title}] 未检测到 {{{{Node ...}}}} 节点引用占位符")

        for bad in WAN3_BANNED_PATTERNS:
            if bad in prompt:
                errors.append(f"[{title}] 含 Wan 3.0 高危雷词: {bad}")

        if "{" in re.sub(r"\{\{Node\s+[^}]+\}\}", "", prompt):
            errors.append(f"[{title}] 检测到非 Node 的单花括号（Wan 3.0 台词请用中文双引号 “...”，勿混用即梦 {{台词}} 语法）")

        spoken_chunks = re.findall(r"\u201c([^\u201d]+)\u201d", prompt)
        if not spoken_chunks:
            warnings.append(f"[{title}] 未检测到中文双引号台词（如为纯无台词空镜请忽略）")
        else:
            zh_chars = sum(len(re.findall(r"[\u4e00-\u9fff0-9]", c)) for c in spoken_chunks)
            if zh_chars > 72:
                warnings.append(f"[{title}] 15秒台词共 {zh_chars} 字，偏多（建议控在 42-65 字防口型赶拍吞字）")

    if checked == 0:
        print(f"WARN: 未在 {name} 中检测到 ```text 提示词代码块")
        return 1
    if warnings:
        print(f"WARN [wan3] ({len(warnings)} 项建议) - {name}:")
        for w in warnings:
            print(f"  - {w}")
    if errors:
        print(f"FAIL [wan3] ({len(errors)} 项拦截) - {name}:")
        for err in errors:
            print(f"  - {err}")
        return 1
    print(f"PASS [wan3] (共校验 {checked} 段 Wan 3.0 提示词，节点语法合规 / 0 甩镜乱码雷词) - {name}")
    return 0


def main() -> None:
    parser = argparse.ArgumentParser(description="Dual-engine prompt linter (Jimeng Seedance 2.5 + LibTV Wan 3.0).")
    parser.add_argument("path", type=pathlib.Path, help="Path to prompt markdown file")
    parser.add_argument("--mode", choices=["jimeng", "wan3"], default="jimeng", help="Target video engine")
    parser.add_argument("--allow-short-glyphs", action="store_true", help="[jimeng] Allow <=4 char Chinese quotes")
    args = parser.parse_args()
    text = args.path.read_text(encoding="utf-8")
    if args.mode == "wan3":
        sys.exit(lint_wan3(text, args.path.name))
    sys.exit(lint_jimeng(text, args.path.name, args.allow_short_glyphs))


if __name__ == "__main__":
    main()
