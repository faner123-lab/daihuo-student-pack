#!/usr/bin/env bash
# 把素材包放到固定位置 ~/学员素材包，并把所有技能装进 反重力（Antigravity）（同时向下兼容 Claude / Codex）
set -e
here="$(cd "$(dirname "$0")" && pwd)"
pack="$HOME/学员素材包"
mkdir -p "$pack"
cp -R "$here/学员素材包/." "$pack/"
echo "1. 素材包已更新到：$pack"

# 初始化学员本机的豆包配音配置与发音修正表（已存在则绝不覆盖）
if [ -f "$pack/脚本/豆包配音配置.模板.txt" ] && [ ! -f "$pack/豆包配音配置.txt" ]; then
  cp "$pack/脚本/豆包配音配置.模板.txt" "$pack/豆包配音配置.txt"
  echo "   已生成豆包配音配置文件（首次使用请打开填写）：$pack/豆包配音配置.txt"
fi
if [ -f "$pack/脚本/发音修正.模板.txt" ] && [ ! -f "$pack/发音修正.txt" ]; then
  cp "$pack/脚本/发音修正.模板.txt" "$pack/发音修正.txt"
fi

install_to() {
  local label="$1"
  local dest="$2"
  mkdir -p "$dest"
  local count=0
  for d in "$here"/学员素材包/技能/*/; do
    [ -d "$d" ] || continue
    cp -R "$d" "$dest/"
    count=$((count + 1))
  done
  echo "2. 已安装 ${count} 个技能到 ${label}：${dest}"
}

install_to "反重力 (Antigravity)" "$HOME/.gemini/config/skills"
install_to "Claude" "$HOME/.claude/skills"

codex_root="${CODEX_HOME:-$HOME/.codex}"
if [ -d "$codex_root" ]; then
  install_to "Codex" "$codex_root/skills"
fi

echo ""
echo "安装完成！"
echo "- 反重力（Antigravity）无需重启，当前对话或新开对话直接可用。"
echo "- 豆包配音只需填一次：$pack/豆包配音配置.txt ，之后反重力会自动调用脚本完成配音。"
