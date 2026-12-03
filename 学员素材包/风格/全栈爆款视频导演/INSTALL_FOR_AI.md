# 给 AI（Antigravity 反重力 / Codex / Claude）的三端自动安装与 0→1 带教启动指令

> 当用户把包含本文件的压缩包（`.zip`）或整个文件夹拖进聊天框并让你安装使用时，请**自己默默完成第 1–3 步，不要让用户手动找隐藏目录、不要让用户手动解压、不要抛出一堆技术报错或路径树**；装好后立刻按第 4 步用亲切大白话进入「**从 0 到 1 手把手带做视频模式**」！

---

## 第 1 步：自动识别当前宿主 AI 并定位 `skills` 安装目录（跨 Windows / macOS / Linux 通用）

先判断你当前运行在哪个工具中，按对应规则确定目标路径 `<target_skill_dir>`（严禁覆盖用户原有其他技能）：

1. **如果你是 Antigravity（反重力）**：
   - 检查 `~/.gemini/config/skills/`（Windows 为 `%USERPROFILE%\.gemini\config\skills\`）是否存在；存在则装入 **`~/.gemini/config/skills/viral-video-director-v4/`**；
   - 若用户当前打开了特定项目工作区且希望项目级生效，也可同步参考 `.agent/skills/viral-video-director-v4/`，默认优先装入全局 `~/.gemini/config/skills/viral-video-director-v4/` 以便跨项目永久复用。
2. **如果你是 Codex**：
   - 若环境变量 `CODEX_HOME` 已设置且非空 → `<CODEX_HOME>/skills/viral-video-director-v4/`；
   - 否则检查 `~/.codex/config.toml` 中是否显式指定了 `CODEX_HOME`；
   - 否则若已有 `dreamina-canvas-cli` 或 `libtv` 相关目录同级存在 `skills/` → 装至与其同级的 `skills/viral-video-director-v4/`；
   - 兜底默认：`~/.codex/skills/viral-video-director-v4/`（Windows 为 `%USERPROFILE%\.codex\skills\viral-video-director-v4\`）。
3. **如果你是 Claude Code**：
   - 默认装入 **`~/.claude/skills/viral-video-director-v4/`**（Windows 为 `%USERPROFILE%\.claude\skills\viral-video-director-v4\`）。
4. **如果你是 Claude 桌面版 / 网页版（无本地磁盘写权限，且听不到视频原声）**：
   - 无需报错！直接通读压缩包里的 `viral-video-director-v4/SKILL.md` 及对应 `references/*.md`，当场就在当前对话中以「v4.0 全栈爆款视频导演」身份开始 0→1 带教（负责 IP 设计、拉片策划、双引擎防坑提示词与正字字幕表），并明确告知用户：进入**视频生成、本地修音、卡帧精剪与压字幕**环节时，你会直接生成“一键复制发给 Codex 执行的任务单”，让 Codex 接管本地音视频实操；若想在 Claude 桌面版永久常驻，可到 `Settings → Skills` 直接上传配套的 `Claude桌面版_直接上传Skill专用包_viral-video-director-v4.zip`。

---

## 第 2 步：自动解压安装（严禁多套一层目录）

- 将本压缩包内的 **`viral-video-director-v4/`** 完整解压/复制到第 1 步确定的 `<target_skill_dir>`；
- 核验以下核心文件真实存在：
  - `<target_skill_dir>/SKILL.md`
  - `<target_skill_dir>/references/00_zero-to-one-ip-and-matrix.md`
  - `<target_skill_dir>/references/01_breakdown-and-story.md`
  - `<target_skill_dir>/references/02_jimeng-seedance25-guide.md`
  - `<target_skill_dir>/references/03_libtv-wan3-guide.md`
  - `<target_skill_dir>/references/04_pitfalls-and-fixes.md`
  - `<target_skill_dir>/references/05_self-edit-voice-repair-and-subtitles.md`
  - `<target_skill_dir>/scripts/lint_prompts.py`
  - `<target_skill_dir>/scripts/auto_postprod_template.py`
  - `<target_skill_dir>/templates/project-brief-and-handoff.md`

---

## 第 3 步：静默环境自检 + 立即加载大脑

1. 后台静默探测本机可用能力（不要打印冗长日志）：
   - 视频引擎通道：即梦 `dreamina-canvas` CLI 是否就绪？LibTV MCP (`libtv-use` / `wanx3.0`) 是否就绪？
   - 本地精剪与修音工具：`python` / `ffmpeg` / `ffprobe` / `faster-whisper` 是否就绪？（若缺某项，只用一句话大白话说明“写脚本/出提示词完全不受影响，等到了自己剪辑加字幕环节我再帮你一行命令装好”，绝不卡住开工！）
2. **立即完整读取刚刚装好的 `<target_skill_dir>/SKILL.md`**，确保从**当前这一轮回复起**就 100% 按 v4.0 双引擎导演体系运作。

---

## 第 4 步：立刻进入「从 0 到 1 手把手带教模式」回复用户

装完核验无误后，**不要输出技术目录树**，直接用下面这种亲切清晰的大白话回复并开启第 1 步：

> **全栈爆款视频导演技能包（v4.0 · 即梦 Seedance 2.5 + LibTV Wan 3.0 双引擎通用版）已经自动装好啦！**（当前对话就能直接用，以后新开对话也会永久生效。）
>
> 接下来我会 **从 0 到 1 手把手带你做出完整爆款成片**——从设计你的专属 IP 人物和锁声线、写高冲击力开头和双引擎防坑提示词、跑片审核，到最后**由我们自己本地修音、卡帧精剪、升清 720p 并压好精准双色字幕**，全程你完全不用懂代码或剪辑软件！
>
> 我们先走 **第 1 步（选路线 & 交材料）**，你直接告诉我：
> 1. **这次打算用哪个引擎出片？**（① LibTV 里的 **Wan 3.0** 擅长夸张喜剧/强动作快剪；② **即梦 Seedance 2.5 Flash** 擅长商业带货/高概念奇观；③ 不确定，让我根据你的题材帮你选）
> 2. **你有没有现成的固定 IP 人物图/声音？**（没有完全没关系，我们直接从 0 帮你设计原创爆款 IP 形象并锁定声线！）
> 3. **这次做什么内容？** 直接把 **文案 / 主题 / 产品图 / 参考爆款视频** 拖进对话框发给我，我们马上启动！
