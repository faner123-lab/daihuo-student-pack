# 带货与科普短视频工作台（学员素材包 · AI 协作规则）

本仓库为学员开源素材包，优先适配 **反重力（Antigravity）**，同时兼容 Claude 与 Codex。

## 1. 风格与技能路由
- **总入口选单导航（学员未指定风格，或只说「带我做条视频 / 打开短视频工作台」时）**：`学员素材包/技能/daihuo-studio-launcher/SKILL.md`（先弹出点击式风格选择卡片，选定后再读取下方对应 `SKILL.md`）
- **3D 干货科普（竖屏 1080×1920，分镜 → 出图 → MiniMax H3 视频 → 配音 → 剪辑）**：`学员素材包/技能/3d-explainer-studio/SKILL.md`（写 H3 提示词时配合 `h3-prompt-writing` 与 `h3-quanneng-cankao-zhongtu-chuxian`）
- **墨线健身科普（横屏 1920×1080，配音 → 分镜 → Codex/图像工具出静图 → 代码合成剪辑）**：`学员素材包/技能/moxian-fitness-studio/SKILL.md`
- **3D 剧情带货（竖屏 1080×1920）**：`学员素材包/技能/3d-story-daihuo-studio/SKILL.md`
- **阿炎日漫带货（横屏 1280×720）**：`学员素材包/技能/ip-daihuo-video-studio/SKILL.md`
- **全栈爆款视频导演 v4.0（即梦 Seedance 2.5 / LibTV Wan 3.0）**：`学员素材包/技能/viral-video-director-v4/SKILL.md`

## 2. 反重力（Antigravity）交互与本机执行约定
- **选择题与进度**：需要学员做选择时，优先使用原生点击式选择题工具（`ask_question`）；进入多步工作流后，用步骤面板（`update_steps`）同步展示阶段进度。
- **Python 命令跨平台**：Windows 下优先使用 `python`（或当前 `sys.executable`），macOS / Linux 下使用 `python3`。
- **豆包配音直连与密钥安全**：
  - 学员的豆包（火山引擎）配置保存在本机 `~/学员素材包/豆包配音配置.txt`（Windows 为 `%USERPROFILE%\学员素材包\豆包配音配置.txt`）或环境变量中。
  - **严禁直接打开、读取、打印或复制配置文件里的密钥明文**！
  - 检查配音只运行 `python 学员素材包/脚本/doubao_tts.py --check`；学员确认配音文稿后，在反重力中直接运行 `python 学员素材包/脚本/doubao_tts.py --project <项目文件夹> --rate <语速>` 自动完成逐句合成、首尾静音裁剪、句尾截断自检及 `vo/dur.txt` 输出。
