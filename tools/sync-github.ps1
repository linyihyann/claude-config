#Requires -Version 7
<#
.SYNOPSIS
    MR 合併到 GitLab 的 main 之後，讓 GitHub 跟上。

.DESCRIPTION
    做三件事：
    1. 從 GitLab（origin）取回 main，本機 main 快轉到 origin/main
    2. 把 main 推到 origin 的兩個 push 網址（GitLab 已是最新，GitHub 前進）
    3. 刪掉 GitHub 上已經合併進 origin/main、GitLab 上已不存在的分支

    規則與原因見 rules\claude-config-github-mirror.md。
    不用 force push；GitHub 的 main 不是 origin/main 的祖先時停下來，不處理。

.EXAMPLE
    .\tools\sync-github.ps1 -DryRun
    先看會做什麼，不實際動作。
#>
[CmdletBinding()]
param([switch]$DryRun)

$ErrorActionPreference = 'Stop'
$Repo = Split-Path -Parent $PSScriptRoot
$GitHub = 'https://github.com/linyihyann/claude-config.git'

function Invoke-Git {
    param([Parameter(ValueFromRemainingArguments)][string[]]$GitArgs)
    $out = & git -C $Repo @GitArgs 2>&1
    if ($LASTEXITCODE -ne 0) { throw "git $($GitArgs -join ' ') 失敗：`n$out" }
    $out
}

function Get-RemoteHeads {
    param([string]$Url)
    $map = @{}
    foreach ($line in (Invoke-Git ls-remote --heads $Url)) {
        $sha, $ref = ("$line" -split "`t")
        $map[$ref -replace '^refs/heads/', ''] = $sha
    }
    $map
}

if ($DryRun) { Write-Host "[DryRun] 只列出動作，不實際修改`n" -ForegroundColor Yellow }

if (Invoke-Git status --porcelain) {
    Write-Warning '工作樹有未 commit 的變更，快轉 main 可能失敗；不影響後面的推送。'
}

# --- 1. 取回 GitLab 的 main ---------------------------------------------------
Write-Host '1. 取回 GitLab 的 main'
Invoke-Git fetch origin --prune | Out-Null
$current = (Invoke-Git branch --show-current) -join ''
if (-not $DryRun) {
    if ($current -eq 'main') { Invoke-Git merge --ff-only origin/main | Out-Null }
    else { Invoke-Git fetch origin main:main | Out-Null }
}
Write-Host "   origin/main = $((Invoke-Git rev-parse origin/main) -join '')"

# --- 2. 推 main 到兩個網址 -------------------------------------------------------
Write-Host '2. 推 main 到 GitLab 與 GitHub'
$gh = Get-RemoteHeads $GitHub
if ($gh.ContainsKey('main')) {
    & git -C $Repo merge-base --is-ancestor $gh['main'] origin/main 2>$null
    if ($LASTEXITCODE -ne 0) {
        # GitHub 的 main 本機可能還沒有這個 commit，先取回再判斷一次
        Invoke-Git fetch $GitHub 'refs/heads/main:refs/remotes/github/main' | Out-Null
        & git -C $Repo merge-base --is-ancestor $gh['main'] origin/main 2>$null
        if ($LASTEXITCODE -ne 0) {
            throw 'GitHub 的 main 不是 GitLab main 的祖先，不 force push，請先問使用者。'
        }
    }
}
if ($DryRun) { Invoke-Git push --dry-run origin 'refs/remotes/origin/main:refs/heads/main' | Out-Host }
else { Invoke-Git push origin 'refs/remotes/origin/main:refs/heads/main' | Out-Host }

# --- 3. 刪 GitHub 上已合併、GitLab 已不存在的分支 ---------------------------------
Write-Host '3. 清 GitHub 上多餘的分支'
$gl = Get-RemoteHeads 'origin'
$gh = Get-RemoteHeads $GitHub
$extra = @($gh.Keys | Where-Object { $_ -ne 'main' -and -not $gl.ContainsKey($_) })
if ($extra.Count -eq 0) { Write-Host '   沒有需要刪的分支' }
else { Invoke-Git fetch $GitHub '+refs/heads/*:refs/remotes/github/*' | Out-Null }
foreach ($b in $extra) {
    & git -C $Repo merge-base --is-ancestor $gh[$b] origin/main 2>$null
    if ($LASTEXITCODE -ne 0) {
        Write-Warning "   略過 $b：還有 commit 不在 origin/main，可能是 GitLab 那邊沒推成功"
        continue
    }
    Write-Host "   刪除 GitHub 的 $b"
    if (-not $DryRun) { Invoke-Git push $GitHub --delete $b | Out-Null }
}

Write-Host "`n完成：" -NoNewline
Write-Host " GitLab main = $((Invoke-Git rev-parse origin/main) -join '')"
Write-Host "      GitHub main = $((Get-RemoteHeads $GitHub)['main'])"
