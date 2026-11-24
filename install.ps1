#Requires -Version 5.1
<#
.SYNOPSIS
    把這個 repo 裡的 Claude Code 設定接到本機的 ~/.claude。

.DESCRIPTION
    skills、rules、hooks 和每個專案的 memory 目錄都改成指向 repo 的 junction，
    所以在 Claude Code 裡新增/修改 skill、rule 或 memory 就等於改 repo，
    只要 git commit / push 就同步得出去，不需要再跑一次這支腳本。

    settings.json 是單一檔案（檔案 symlink 在 Windows 需要管理員權限），
    所以用複製的。改過 settings.json 之後要手動複製回 repo，或再跑一次
    這支腳本的反向動作。

    既有的目錄一律先備份成 <名稱>.bak.<時間戳> 才會被取代，不會直接刪。

.EXAMPLE
    .\install.ps1 -DryRun
    先看會做什麼，不實際動作。

.EXAMPLE
    .\install.ps1
#>
[CmdletBinding()]
param(
    [string]$ClaudeHome = (Join-Path $env:USERPROFILE '.claude'),
    [switch]$DryRun
)

$ErrorActionPreference = 'Stop'
$RepoRoot = $PSScriptRoot
$stamp = Get-Date -Format 'yyyyMMdd-HHmmss'

if ($DryRun) { Write-Host "[DryRun] 只列出動作，不實際修改`n" -ForegroundColor Yellow }

if (-not (Test-Path $ClaudeHome)) {
    throw "找不到 $ClaudeHome —— 請先在這台機器登入過 Claude Code 一次再跑這支腳本。"
}

function Set-ClaudeJunction {
    param([string]$Link, [string]$Target)

    if (-not (Test-Path -LiteralPath $Target)) {
        Write-Warning "  target 不存在，略過: $Target"
        return
    }

    $restoreFrom = $null
    $item = Get-Item -LiteralPath $Link -Force -ErrorAction SilentlyContinue
    if ($item) {
        if ($item.LinkType -in @('Junction', 'SymbolicLink')) {
            $cur = @($item.Target)[0]
            if ($cur -eq $Target) {
                Write-Host "  已連結，略過: $Link"
                return
            }
            Write-Host "  移除舊連結: $Link -> $cur"
            if (-not $DryRun) { $item.Delete() }
        }
        else {
            $bak = "$Link.bak.$stamp"
            Write-Host "  備份既有目錄: $Link" -ForegroundColor Yellow
            Write-Host "            -> $bak" -ForegroundColor Yellow
            if (-not $DryRun) { Move-Item -LiteralPath $Link -Destination $bak }
            $restoreFrom = $bak
        }
    }

    $parent = Split-Path $Link -Parent
    if (-not (Test-Path -LiteralPath $parent)) {
        if (-not $DryRun) { New-Item -ItemType Directory -Force -Path $parent | Out-Null }
    }

    Write-Host "  連結: $Link -> $Target" -ForegroundColor Green
    if (-not $DryRun) { New-Item -ItemType Junction -Path $Link -Target $Target | Out-Null }

    # 備份裡有、但 repo 裡沒有的檔案，補回 repo 工作目錄。
    # 這些就是被 .gitignore 擋掉的本機專屬檔（AES 金鑰、GitLab PAT），
    # 不補的話一接上 junction 就等於在這台機器上消失了。
    if ($restoreFrom -and (Test-Path -LiteralPath $restoreFrom)) {
        $prefix = $restoreFrom.TrimEnd('\').Length + 1
        foreach ($f in Get-ChildItem -LiteralPath $restoreFrom -Recurse -File -Force) {
            if ($f.FullName -match '\\__pycache__\\') { continue }
            $rel = $f.FullName.Substring($prefix)
            $dst = Join-Path $Target $rel
            if (Test-Path -LiteralPath $dst) { continue }
            Write-Host "  保留本機專屬檔: $rel" -ForegroundColor Cyan
            if (-not $DryRun) {
                New-Item -ItemType Directory -Force -Path (Split-Path $dst -Parent) | Out-Null
                Copy-Item -LiteralPath $f.FullName -Destination $dst
            }
        }
    }
}

# --- 1. settings.json ------------------------------------------------------
Write-Host "[1/5] settings.json"
$srcSettings = Join-Path $RepoRoot 'settings.json'
$dstSettings = Join-Path $ClaudeHome 'settings.json'
if (Test-Path -LiteralPath $srcSettings) {
    if (Test-Path -LiteralPath $dstSettings) {
        $same = (Get-FileHash $srcSettings).Hash -eq (Get-FileHash $dstSettings).Hash
        if ($same) {
            Write-Host "  內容相同，略過"
        }
        else {
            $bak = "$dstSettings.bak.$stamp"
            Write-Host "  備份: $bak" -ForegroundColor Yellow
            if (-not $DryRun) { Copy-Item -LiteralPath $dstSettings -Destination $bak }
            Write-Host "  覆蓋: $dstSettings" -ForegroundColor Green
            if (-not $DryRun) { Copy-Item -LiteralPath $srcSettings -Destination $dstSettings -Force }
        }
    }
    else {
        Write-Host "  複製: $dstSettings" -ForegroundColor Green
        if (-not $DryRun) { Copy-Item -LiteralPath $srcSettings -Destination $dstSettings }
    }
}

# --- 2. skills -------------------------------------------------------------
Write-Host "`n[2/5] skills"
Set-ClaudeJunction -Link (Join-Path $ClaudeHome 'skills') -Target (Join-Path $RepoRoot 'skills')

# --- 3. 各專案的 memory ----------------------------------------------------
Write-Host "`n[3/5] memory"
$memRoot = Join-Path $RepoRoot 'memory'
if (Test-Path -LiteralPath $memRoot) {
    foreach ($slug in Get-ChildItem -LiteralPath $memRoot -Directory) {
        $link = Join-Path $ClaudeHome "projects\$($slug.Name)\memory"
        Set-ClaudeJunction -Link $link -Target $slug.FullName
    }
}

# --- 4. 所有專案共用的規則 -------------------------------------------------
# ~/.claude/rules/ 裡的 .md 每次對話開始都會讀，作用跟 ~/.claude/CLAUDE.md 相同。
# CLAUDE.md 是單一檔案，不能用 junction，所以共用的規則放這裡
Write-Host "`n[4/5] rules"
Set-ClaudeJunction -Link (Join-Path $ClaudeHome 'rules') -Target (Join-Path $RepoRoot 'rules')
$oldClaudeMd = Join-Path $ClaudeHome 'CLAUDE.md'
if (Test-Path -LiteralPath $oldClaudeMd) {
    Write-Warning "  $oldClaudeMd 還在。共用的規則已改放 rules\，內容重複的話請刪掉或改名，免得同一份規則讀兩次"
}
# subagent 的定義（寫測試、寫正式程式、fw-review 的角色），分工見 rules\coding-rules-skill.md
Set-ClaudeJunction -Link (Join-Path $ClaudeHome 'agents') -Target (Join-Path $RepoRoot 'agents')

# --- 5. 所有專案共用的 hook 程式 -------------------------------------------
# settings.json 的 hook 設定指向 ~/.claude/hooks/，設定本身要照 README 手動加
Write-Host "`n[5/5] hooks"
Set-ClaudeJunction -Link (Join-Path $ClaudeHome 'hooks') -Target (Join-Path $RepoRoot 'hooks')

# --- 6. git push 一次推 GitLab 與 GitHub -------------------------------------
# push 網址存在 .git/config，不會跟著 repo 同步，所以每台機器各跑一次這支腳本來設定。
# 規則見 rules\claude-config-github-mirror.md；已設好的不重設
Write-Host "`n[額外] git remote"
$pushUrls = @('git@10.10.2.6:louis/claude-config.git', 'https://github.com/linyihyann/claude-config.git')
$currentUrls = @(& git -C $RepoRoot config --get-all remote.origin.pushurl 2>$null)
if (($currentUrls -join "`n") -eq ($pushUrls -join "`n")) {
    Write-Host '  origin 的 push 網址已設定，略過'
}
else {
    Write-Host "  設定 origin 的 push 網址: $($pushUrls -join ' , ')"
    if (-not $DryRun) {
        & git -C $RepoRoot config --unset-all remote.origin.pushurl 2>$null
        foreach ($u in $pushUrls) { & git -C $RepoRoot config --add remote.origin.pushurl $u }
    }
}
# 推 GitHub 時 git 預設的憑證庫認不得這台的憑證，改用 Windows 憑證庫；不關閉 sslVerify
if ((& git -C $RepoRoot config --get http.sslBackend 2>$null) -ne 'schannel') {
    Write-Host '  設定 http.sslBackend=schannel'
    if (-not $DryRun) { & git -C $RepoRoot config http.sslBackend schannel }
}

# --- 收尾提醒 --------------------------------------------------------------
Write-Host "`n完成。" -ForegroundColor Green
Write-Host @"

還有兩個檔案不在 repo 裡（含機敏內容，刻意排除），要手動補：

  1. skills\release-package\keys\AES_function.h
     韌體 AES 金鑰。release-package skill 會先在專案底下找 AES_function.h，
     找不到才用這個 fallback。從 N442 的 C:\Users\02172\.claude\skills\
     release-package\keys\ 複製過來，或確認專案裡本來就有。

  2. Cubtek_CMC 專案的 memory\gitlab-api-token.md
     GitLab PAT。從 N442 對應的 memory 目錄複製。

memory 目錄名是專案「絕對路徑」編碼出來的 slug。這台機器的專案路徑必須跟
N442 一樣（D:\01. Project\...），memory 才會被 Claude Code 認到。
"@
