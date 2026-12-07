# 把素材包放到固定位置 %USERPROFILE%\学员素材包，并把所有技能装进 反重力（Antigravity）（同时向下兼容 Claude / Codex）
$ErrorActionPreference = "Stop"
$pack = Join-Path $env:USERPROFILE "学员素材包"
New-Item -ItemType Directory -Force -Path $pack | Out-Null
Copy-Item -Recurse -Force (Join-Path $PSScriptRoot "学员素材包\*") $pack
Write-Host "1. 素材包已更新到：$pack"

# 初始化学员本机的豆包配音配置与发音修正表（如果已存在则绝不覆盖）
$ttsTpl = Join-Path $pack "脚本\豆包配音配置.模板.txt"
$ttsCfg = Join-Path $pack "豆包配音配置.txt"
if ((Test-Path $ttsTpl) -and (-not (Test-Path $ttsCfg))) {
  Copy-Item $ttsTpl $ttsCfg
  Write-Host "   已生成豆包配音配置文件（首次使用请用记事本填写）：$ttsCfg"
}
$fixTpl = Join-Path $pack "脚本\发音修正.模板.txt"
$fixCfg = Join-Path $pack "发音修正.txt"
if ((Test-Path $fixTpl) -and (-not (Test-Path $fixCfg))) {
  Copy-Item $fixTpl $fixCfg
}

# 目标技能目录：反重力（优先，免重启直接生效）+ Claude（向下兼容）+ Codex（若本机已装）
$targets = @(
  @{ Name = "反重力 (Antigravity)"; Path = (Join-Path $env:USERPROFILE ".gemini\config\skills"); Always = $true },
  @{ Name = "Claude";               Path = (Join-Path $env:USERPROFILE ".claude\skills");        Always = $true }
)
$codexRoot = if ($env:CODEX_HOME) { $env:CODEX_HOME } else { Join-Path $env:USERPROFILE ".codex" }
if (Test-Path $codexRoot) {
  $targets += @{ Name = "Codex"; Path = (Join-Path $codexRoot "skills"); Always = $true }
}

$skillDirs = Get-ChildItem -Directory (Join-Path $PSScriptRoot "学员素材包\技能")
foreach ($t in $targets) {
  New-Item -ItemType Directory -Force -Path $t.Path | Out-Null
  foreach ($d in $skillDirs) {
    Copy-Item -Recurse -Force $d.FullName $t.Path
  }
  Write-Host "2. 已安装 $($skillDirs.Count) 个技能到 $($t.Name)：$($t.Path)"
}

Write-Host ""
Write-Host "安装完成！"
Write-Host "- 反重力（Antigravity）无需重启，当前对话或新开对话直接可用。"
Write-Host "- 豆包配音只需用记事本填一次：$ttsCfg ，之后反重力会自动调用脚本完成配音。"
