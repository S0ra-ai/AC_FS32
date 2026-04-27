<#
.SYNOPSIS
    将 AC_FS32 智巡机器人主控注册为 Windows 服务 (基于 NSSM)。

.DESCRIPTION
    使用 NSSM (Non-Sucking Service Manager) 把 src/main.py 注册为 Windows
    服务, 实现进程崩溃后自动重启, 等价于 Linux 下的 systemd 守护。

.PREREQUISITES
    需要先手动下载并安装 NSSM:
      1. 访问 https://nssm.cc/download
      2. 下载 nssm-2.24.zip 并解压
      3. 把 win64\nssm.exe 拷贝到 C:\Windows\System32\ 或加入 PATH
    安装完成后在 PowerShell 验证: nssm version

.PARAMETER ProjectDir
    AC_FS32 项目根目录 (默认: 当前目录)

.PARAMETER ServiceName
    Windows 服务名称 (默认: ZhiXunRobot)

.PARAMETER UvPath
    uv 可执行文件绝对路径 (默认: 自动查找 PATH)

.EXAMPLE
    # 在管理员 PowerShell 下执行
    .\scripts\windows\install-nssm.ps1 -ProjectDir E:\Project\AC_FS32

.NOTES
    必须以管理员身份运行 PowerShell。
    卸载: nssm remove ZhiXunRobot confirm
#>

[CmdletBinding()]
param(
    [string]$ProjectDir = (Get-Location).Path,
    [string]$ServiceName = "ZhiXunRobot",
    [string]$UvPath = ""
)

$ErrorActionPreference = "Stop"

# ---- 必须管理员权限 ----
$current = [Security.Principal.WindowsIdentity]::GetCurrent()
$principal = New-Object Security.Principal.WindowsPrincipal($current)
if (-not $principal.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)) {
    Write-Error "请以管理员身份运行 PowerShell"
    exit 1
}

# ---- 检查 NSSM ----
$nssm = Get-Command nssm -ErrorAction SilentlyContinue
if (-not $nssm) {
    Write-Error "未找到 nssm.exe; 请先从 https://nssm.cc/download 下载并加入 PATH"
    exit 1
}
Write-Host "[OK] NSSM 已安装: $($nssm.Source)"

# ---- 解析 uv 路径 ----
if (-not $UvPath) {
    $uvCmd = Get-Command uv -ErrorAction SilentlyContinue
    if (-not $uvCmd) {
        Write-Error "未找到 uv; 请先安装 uv 或显式传入 -UvPath"
        exit 1
    }
    $UvPath = $uvCmd.Source
}
Write-Host "[OK] uv: $UvPath"

# ---- 解析项目目录 ----
$ProjectDir = (Resolve-Path $ProjectDir).Path
if (-not (Test-Path (Join-Path $ProjectDir "src\main.py"))) {
    Write-Error "$ProjectDir 下未找到 src\main.py"
    exit 1
}
Write-Host "[OK] ProjectDir: $ProjectDir"

# ---- 日志目录 ----
$LogDir = Join-Path $ProjectDir "logs\service"
if (-not (Test-Path $LogDir)) { New-Item -ItemType Directory -Path $LogDir | Out-Null }

# ---- 如果服务已存在则先移除 ----
$existing = sc.exe query $ServiceName 2>$null
if ($LASTEXITCODE -eq 0) {
    Write-Host "[*] 发现已存在的服务 $ServiceName, 先移除"
    & nssm stop   $ServiceName confirm | Out-Null
    & nssm remove $ServiceName confirm | Out-Null
}

Write-Host "[*] 注册服务 $ServiceName"
& nssm install $ServiceName $UvPath "run python src/main.py"

# ---- 服务参数 ----
& nssm set $ServiceName AppDirectory      $ProjectDir
& nssm set $ServiceName AppEnvironmentExtra "PYTHONUNBUFFERED=1" "AC_FS32_PROFILE=production"
& nssm set $ServiceName Description       "AC_FS32 ZhiXun Robot Main Controller"
& nssm set $ServiceName Start             SERVICE_AUTO_START
& nssm set $ServiceName ObjectName        LocalSystem

# ---- 重启策略 (等价于 systemd Restart=always, RestartSec=5) ----
& nssm set $ServiceName AppExit            Default Restart
& nssm set $ServiceName AppRestartDelay    5000
# 防止崩溃死循环: 启动后 1.5s 内退出视为失败
& nssm set $ServiceName AppThrottle        1500
& nssm set $ServiceName AppStopMethodSkip  0
# 给主控 15 秒优雅停车 (CTRL+C -> WM_CLOSE -> Terminate)
& nssm set $ServiceName AppStopMethodConsole 15000
& nssm set $ServiceName AppStopMethodWindow  5000
& nssm set $ServiceName AppStopMethodThreads 5000
& nssm set $ServiceName AppKillProcessTree  1

# ---- 日志重定向 ----
& nssm set $ServiceName AppStdout         (Join-Path $LogDir "stdout.log")
& nssm set $ServiceName AppStderr         (Join-Path $LogDir "stderr.log")
& nssm set $ServiceName AppRotateFiles    1
& nssm set $ServiceName AppRotateOnline   1
& nssm set $ServiceName AppRotateBytes    10485760   # 10 MB 滚动

Write-Host "[*] 启动服务"
& nssm start $ServiceName

Write-Host ""
Write-Host "==> 安装完成"
Write-Host "    状态:   sc query $ServiceName"
Write-Host "    日志:   Get-Content '$LogDir\stdout.log' -Wait -Tail 50"
Write-Host "    停止:   nssm stop $ServiceName"
Write-Host "    卸载:   nssm remove $ServiceName confirm"
