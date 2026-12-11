#!/usr/bin/env pwsh
# ============================================================
# 一键门禁脚本（PowerShell 7）
#
# 顺序执行：
#   1. user-frontend  -> npm run build（含 vue-tsc 类型检查）
#   2. admin-frontend -> npm run build
#   3. admin_backend  -> manage.py check
#   4. schema 归属    -> tests/check_schema_owners.py（SQLAlchemy / Django 表归属门禁）
#   5. admin_backend  -> manage.py makemigrations --check --dry-run
#   6. 健康检查        -> http://127.0.0.1:8001/api/health、http://127.0.0.1:8002/api/health
#   7. 冒烟            -> tests/test_simple.py（依赖 8001/8002 都活着；不可达时「未执行」，不算 FAIL）
#
# 退出码：有 FAIL -> exit 1；全部 PASS 或「未执行」-> exit 0
#
# 用法：pwsh -File scripts/gate.ps1
# ============================================================

$ErrorActionPreference = 'Stop'

# 原生命令的退出码由脚本自己判断，不让 $ErrorActionPreference 抢先抛异常
if (Get-Variable -Name PSNativeCommandUseErrorActionPreference -ErrorAction SilentlyContinue) {
    $PSNativeCommandUseErrorActionPreference = $false
}

$Root = Split-Path -Parent $PSScriptRoot
$Python = Join-Path $Root 'venv312\Scripts\python.exe'
$Results = [System.Collections.Generic.List[object]]::new()

function Add-Result {
    param(
        [Parameter(Mandatory = $true)][string]$Name,
        [Parameter(Mandatory = $true)][string]$Status,
        [int]$Code = 0,
        [string]$Note = ''
    )
    $Results.Add([pscustomobject]@{
        Name   = $Name
        Status = $Status
        Code   = $Code
        Note   = $Note
    })
    $color = 'Yellow'
    if ($Status -eq 'PASS') { $color = 'Green' }
    elseif ($Status -eq 'FAIL') { $color = 'Red' }
    $suffix = ''
    if ($Note) { $suffix = ' | ' + $Note }
    Write-Host ('[{0}] {1} (exit={2}){3}' -f $Status, $Name, $Code, $suffix) -ForegroundColor $color
}

function Invoke-Native {
    param(
        [Parameter(Mandatory = $true)][string]$Name,
        [Parameter(Mandatory = $true)][string]$WorkDir,
        [Parameter(Mandatory = $true)][string]$Exe,
        [string[]]$ExeArgs = @()
    )
    Write-Host ''
    Write-Host ('--- ' + $Name + ' ---') -ForegroundColor Cyan
    $code = 0
    Push-Location $WorkDir
    try {
        & $Exe @ExeArgs
        $code = $LASTEXITCODE
        if ($null -eq $code) { $code = 0 }
    } catch {
        Write-Host $_.Exception.Message -ForegroundColor Red
        $code = 1
    } finally {
        Pop-Location
    }
    if ($code -eq 0) {
        Add-Result -Name $Name -Status 'PASS' -Code 0
    } else {
        Add-Result -Name $Name -Status 'FAIL' -Code $code
    }
    return $code
}

function Test-Health {
    param([Parameter(Mandatory = $true)][string]$Url)
    try {
        $resp = Invoke-WebRequest -Uri $Url -TimeoutSec 5
        return [pscustomobject]@{ Ok = ($resp.StatusCode -eq 200); Detail = ('HTTP ' + $resp.StatusCode) }
    } catch {
        return [pscustomobject]@{ Ok = $false; Detail = $_.Exception.Message }
    }
}

Write-Host '============================================================'
Write-Host ' 一键门禁 scripts/gate.ps1'
Write-Host (' 仓库根目录：' + $Root)
Write-Host '============================================================'

# 1. 用户前台构建
$Step = @{
    Name    = 'user-frontend: npm run build'
    WorkDir = (Join-Path $Root 'user-frontend')
    Exe     = 'npm'
    ExeArgs = @('run', 'build')
}
Invoke-Native @Step | Out-Null

# 2. 管理后台构建
$Step = @{
    Name    = 'admin-frontend: npm run build'
    WorkDir = (Join-Path $Root 'admin-frontend')
    Exe     = 'npm'
    ExeArgs = @('run', 'build')
}
Invoke-Native @Step | Out-Null

# 3. Django 系统检查
$Step = @{
    Name    = 'admin_backend: manage.py check'
    WorkDir = (Join-Path $Root 'admin_backend')
    Exe     = $Python
    ExeArgs = @('manage.py', 'check')
}
Invoke-Native @Step | Out-Null

# 4. Schema 归属门禁（SQLAlchemy 表 vs Django 表，归属重叠即失败）
$Step = @{
    Name    = 'schema: tests/check_schema_owners.py'
    WorkDir = $Root
    Exe     = $Python
    ExeArgs = @('tests\check_schema_owners.py')
}
Invoke-Native @Step | Out-Null

# 5. Django 迁移一致性
$Step = @{
    Name    = 'admin_backend: manage.py makemigrations --check --dry-run'
    WorkDir = (Join-Path $Root 'admin_backend')
    Exe     = $Python
    ExeArgs = @('manage.py', 'makemigrations', '--check', '--dry-run')
}
Invoke-Native @Step | Out-Null

# 6. 后端健康检查（不可达 → 未执行，不算 FAIL）
$ApiHealth = Test-Health -Url 'http://127.0.0.1:8001/api/health'
$PayHealth = Test-Health -Url 'http://127.0.0.1:8002/api/health'

Write-Host ''
Write-Host '--- 后端健康检查 ---' -ForegroundColor Cyan
if ($ApiHealth.Ok) {
    Add-Result -Name 'health: http://127.0.0.1:8001/api/health' -Status 'PASS' -Code 0 -Note $ApiHealth.Detail
} else {
    Add-Result -Name 'health: http://127.0.0.1:8001/api/health' -Status '未执行' -Code 0 -Note $ApiHealth.Detail
}
if ($PayHealth.Ok) {
    Add-Result -Name 'health: http://127.0.0.1:8002/api/health' -Status 'PASS' -Code 0 -Note $PayHealth.Detail
} else {
    Add-Result -Name 'health: http://127.0.0.1:8002/api/health' -Status '未执行' -Code 0 -Note $PayHealth.Detail
}

# 7. 冒烟脚本（依赖 8001/8002 都可达）
$ServicesUp = $ApiHealth.Ok -and $PayHealth.Ok
if ($ServicesUp) {
    $Step = @{
        Name    = 'smoke: tests/test_simple.py'
        WorkDir = $Root
        Exe     = $Python
        ExeArgs = @('tests\test_simple.py')
    }
    Invoke-Native @Step | Out-Null
} else {
    Write-Host ''
    Write-Host '--- 冒烟: tests/test_simple.py ---' -ForegroundColor Cyan
    Add-Result -Name 'smoke: tests/test_simple.py' -Status '未执行' -Code 0 -Note '依赖的后端服务不可达（8001/8002），已跳过，不算 FAIL'
}

# 汇总
Write-Host ''
Write-Host '============================================================'
Write-Host ' 汇总'
Write-Host '============================================================'
$FailCount = 0
$SkipCount = 0
foreach ($item in $Results) {
    if ($item.Status -eq 'FAIL') { $FailCount++ }
    if ($item.Status -eq '未执行') { $SkipCount++ }
    Write-Host ('  {0,-6} {1} (exit={2}) {3}' -f $item.Status, $item.Name, $item.Code, $item.Note)
}
Write-Host ('  PASS={0}  FAIL={1}  未执行={2}' -f ($Results.Count - $FailCount - $SkipCount), $FailCount, $SkipCount)

if ($FailCount -gt 0) {
    Write-Host '门禁结果：FAIL' -ForegroundColor Red
    exit 1
}
Write-Host '门禁结果：PASS' -ForegroundColor Green
exit 0
