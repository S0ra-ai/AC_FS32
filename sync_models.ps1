<#
.SYNOPSIS
    AC_FS32 模型同步脚本 (Windows → 树莓派)
.DESCRIPTION
    通过 scp 将本地模型文件同步到树莓派，避免在设备上重新下载
.EXAMPLE
    .\sync_models.ps1                                     # 默认同步到 pi@raspberry
    .\sync_models.ps1 -Host pi@192.168.1.100              # 自定义主机
    .\sync_models.ps1 -Host pi@192.168.1.100 -RemotePath /opt/AC_FS32/src/model  # 自定义路径
#>

param(
    [string]$HostTarget = "pi@raspberry",
    [string]$RemotePath = "~/Projects/AC_FS32/src/model"
)

$ErrorActionPreference = "Stop"

# --- 配置 ---
$ScriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$ModelDir = Join-Path $ScriptDir "src\model"
$ModelExtensions = @("*.onnx", "*.onnx.json", "*.pt", "*.tflite", "*.bin")

Write-Host "========================================" -ForegroundColor Cyan
Write-Host "  AC_FS32 模型同步 (Windows -> Pi)" -ForegroundColor Cyan
Write-Host "========================================" -ForegroundColor Cyan
Write-Host "  源目录: $ModelDir"
Write-Host "  目标:   ${HostTarget}:${RemotePath}"
Write-Host "========================================" -ForegroundColor Cyan

# --- 检查源目录 ---
if (-not (Test-Path $ModelDir)) {
    Write-Host "❌ 模型目录不存在: $ModelDir" -ForegroundColor Red
    exit 1
}

# --- 收集模型文件 ---
$files = @()
foreach ($ext in $ModelExtensions) {
    $files += Get-ChildItem -Path $ModelDir -Recurse -Filter $ext -File -ErrorAction SilentlyContinue
}

if ($files.Count -eq 0) {
    Write-Host ""
    Write-Host "⚠️  没有找到模型文件，请先下载模型到 src\model\" -ForegroundColor Yellow
    exit 0
}

# --- 列出文件 ---
Write-Host ""
Write-Host "📦 将要同步的模型文件:" -ForegroundColor Green
Write-Host "----------------------------------------"
$totalSize = 0
foreach ($f in $files) {
    $relPath = $f.FullName.Substring($ModelDir.Length + 1)
    $sizeMB = [math]::Round($f.Length / 1MB, 1)
    $totalSize += $f.Length
    Write-Host ("  {0,8} MB  {1}" -f $sizeMB, $relPath)
}
Write-Host "----------------------------------------"
Write-Host ("  总计: {0:F1} MB ({1} 个文件)" -f ($totalSize / 1MB), $files.Count)
Write-Host ""

# --- 确认 ---
$confirm = Read-Host "开始同步? [Y/n]"
if ($confirm -eq 'n') {
    Write-Host "已取消"
    exit 0
}

# --- 在远端创建目录结构 ---
Write-Host ""
Write-Host "🔧 创建远端目录..." -ForegroundColor Yellow
$subDirs = $files | ForEach-Object {
    $_.DirectoryName.Substring($ModelDir.Length).Replace('\', '/')
} | Sort-Object -Unique

foreach ($sub in $subDirs) {
    $remoteSub = "${RemotePath}${sub}"
    ssh $HostTarget "mkdir -p '$remoteSub'" 2>$null
}

# --- 逐文件 scp ---
Write-Host "🚀 正在同步..." -ForegroundColor Green
$success = 0
$failed = 0

foreach ($f in $files) {
    $relPath = $f.FullName.Substring($ModelDir.Length + 1).Replace('\', '/')
    $remoteDest = "${HostTarget}:${RemotePath}/${relPath}"
    
    Write-Host "  → $relPath ... " -NoNewline
    try {
        scp -q $f.FullName $remoteDest 2>&1 | Out-Null
        Write-Host "✅" -ForegroundColor Green
        $success++
    }
    catch {
        Write-Host "❌" -ForegroundColor Red
        Write-Host "    错误: $_" -ForegroundColor Red
        $failed++
    }
}

# --- 结果 ---
Write-Host ""
if ($failed -eq 0) {
    Write-Host "✅ 同步完成! ($success 个文件)" -ForegroundColor Green
} else {
    Write-Host "⚠️  同步完成: $success 成功, $failed 失败" -ForegroundColor Yellow
}
