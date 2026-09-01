# 依 manifest 驗證一個發行資料夾：每個檔案的 SHA-256 與大小都要對得上
param([Parameter(Mandatory)][string]$Folder)

$mf = Get-ChildItem -LiteralPath $Folder -Filter "manifest_*.json" | Select-Object -First 1
if (-not $mf) { Write-Host "找不到 manifest" -ForegroundColor Red; exit 2 }
$m = Get-Content -LiteralPath $mf.FullName -Raw -Encoding UTF8 | ConvertFrom-Json

Write-Host "APP        : $($m.release.app_version)   (從映像檔 $($m.app.version.address) 反讀)"
Write-Host "Bootloader : $($m.bootloader_version_string)   $($m.bootloader.name)"
Write-Host "toolchain  : arm-gcc $($m.toolchain.arm_gcc)  組態 $($m.toolchain.config)"
Write-Host "映像建置於 : $($m.provenance.image_built_utc)  UTC"
Write-Host "bootloader 離保留區還剩 : $($m.bootloader.headroom_bytes) bytes"
Write-Host ""

$bad = 0
foreach ($f in $m.release.files) {
    $p = Join-Path $Folder $f.name
    if (-not (Test-Path -LiteralPath $p)) {
        Write-Host ("  缺檔  {0}" -f $f.name) -ForegroundColor Red; $bad++; continue
    }
    $item = Get-Item -LiteralPath $p
    $h = (Get-FileHash -LiteralPath $p -Algorithm SHA256).Hash.ToLower()
    $okHash = ($h -eq $f.sha256)
    $okSize = ($item.Length -eq $f.size_bytes)
    if ($okHash -and $okSize) {
        Write-Host ("  OK    {0}" -f $f.name) -ForegroundColor Green
    } else {
        $why = @(); if (-not $okHash) { $why += "SHA-256 不符" }; if (-not $okSize) { $why += "大小不符" }
        Write-Host ("  壞掉  {0}  ({1})" -f $f.name, ($why -join "、")) -ForegroundColor Red
        $bad++
    }
}
Write-Host ""
if ($bad) { Write-Host "$bad 個檔案有問題" -ForegroundColor Red; exit 1 }
Write-Host "全部 $($m.release.files.Count) 個檔案與 manifest 相符" -ForegroundColor Green
