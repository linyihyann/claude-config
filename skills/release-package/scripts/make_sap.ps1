<#
INCOMPLETE -- DOES NOT CURRENTLY PRODUCE AN IMAGE. DO NOT USE FOR A RELEASE.

Attempt to drive PEmicro's CreateImage.exe to produce a Cyclone .SAP image.
It is kept only as a record of what was tried; the release flow does not call
it, and must not until this works and its output has been proven equal to a
hand-made image.

CreateImage.exe is GUI-only -- PEmicro ships no command-line image creator
(CycloneControlConsole.exe only talks to Cyclone hardware, and
sap_convert_console.exe only upgrades an existing image's format).

What works:
  * the app launches and its controls are reachable by class + caption
    (the Delphi "control IDs" are window handles and change every launch, so
    never target those)
  * File-menu command IDs are stable: Load Cyclone Configuration = 2,
    Save Image To Disk = 6
  * loading a .cfg populates the programming sequence (CM/SS/EN/PM/VC),
    though the app also restores it from the previous session anyway
  * clicking 'Disk Only' opens the "Save Image to File" dialog, and the typed
    path is accepted -- the dialog closes cleanly

What fails:
  * after the save dialog closes, no file is written and no error is shown.

Ruled out, each by experiment:
  * path encoding -- an ASCII-only srec, config and output behave identically
  * blocking on modals -- all clicks are Posted, never Sent (a Send on
    'Disk Only' deadlocks against the modal it opens)
  * text not reaching the fields -- SetWindowText, SendMessage WM_CHAR and
    AttachThreadInput+SetFocus+WM_CHAR all set the description correctly
  * the app crashing -- it stays alive with both windows for 25s afterwards
  * a non-interactive desktop -- the session is WinSta0, session 1, same as
    explorer, and can open the input desktop
  * real hardware input (SetCursorPos + mouse_event + SendKeys) -- worse, not
    better: SetForegroundWindow does not take effect from a background console,
    so the keystrokes never reach the app and could land in another window.
    Do not re-try this approach from a non-foreground process.

So the app accepts every input, closes the save dialog cleanly, stays running,
and simply writes nothing. Whatever it is validating is not visible from the
window tree. The next thing worth trying is an API trace (Process Monitor on
CreateFile) to see what path it actually attempts, if anything.

Usage:
    make_sap.ps1 -Config <cfg> -Output <sap> [-Describe <text>] [-TimeoutSec 120]

Exit codes: 0 ok, 1 bad arguments/exe, 2 timed out, 3 image not produced.
#>
[CmdletBinding()]
param(
  [Parameter(Mandatory = $true)][string]$Config,
  [Parameter(Mandatory = $true)][string]$Output,
  [string]$Exe = "C:\PEMicro\cyclone\imageCreation\CreateImage.exe",
  [int]$TimeoutSec = 120,
  [string]$Describe = "",
  [switch]$KeepOpen
)

$ErrorActionPreference = "Stop"

if (-not (Test-Path -LiteralPath $Exe))    { Write-Error "CreateImage.exe not found: $Exe"; exit 1 }
if (-not (Test-Path -LiteralPath $Config)) { Write-Error "config not found: $Config"; exit 1 }
$Config = (Resolve-Path -LiteralPath $Config).Path
$outDir = Split-Path -Parent $Output
if ($outDir -and -not (Test-Path -LiteralPath $outDir)) { New-Item -ItemType Directory -Path $outDir -Force | Out-Null }

Add-Type @"
using System;
using System.Text;
using System.Collections.Generic;
using System.Runtime.InteropServices;
public class SapUI {
  public delegate bool EnumProc(IntPtr h, IntPtr l);
  [DllImport("user32.dll")] public static extern bool EnumWindows(EnumProc cb, IntPtr l);
  [DllImport("user32.dll")] public static extern bool EnumChildWindows(IntPtr p, EnumProc cb, IntPtr l);
  [DllImport("user32.dll")] public static extern uint GetWindowThreadProcessId(IntPtr h, out uint pid);
  [DllImport("user32.dll", CharSet=CharSet.Unicode)] public static extern int GetClassNameW(IntPtr h, StringBuilder s, int n);
  [DllImport("user32.dll", CharSet=CharSet.Unicode)] public static extern int GetWindowTextW(IntPtr h, StringBuilder s, int n);
  [DllImport("user32.dll", CharSet=CharSet.Unicode)] public static extern bool SetWindowTextW(IntPtr h, string s);
  [DllImport("user32.dll")] public static extern bool IsWindowVisible(IntPtr h);
  [DllImport("user32.dll")] public static extern IntPtr SendMessageW(IntPtr h, uint msg, IntPtr w, IntPtr l);
  [DllImport("user32.dll")] public static extern bool PostMessageW(IntPtr h, uint msg, IntPtr w, IntPtr l);
  [DllImport("user32.dll")] public static extern bool SetForegroundWindow(IntPtr h);
  [DllImport("user32.dll")] public static extern int GetDlgCtrlID(IntPtr h);
  [DllImport("user32.dll")] public static extern bool GetWindowRect(IntPtr h, out RECT r);
  [StructLayout(LayoutKind.Sequential)] public struct RECT { public int L,T,R,B; }

  public static string Cls(IntPtr h){ var s=new StringBuilder(256); GetClassNameW(h,s,256); return s.ToString(); }
  public static string Txt(IntPtr h){ var s=new StringBuilder(1024); GetWindowTextW(h,s,1024); return s.ToString(); }

  public static List<IntPtr> TopWindows(uint pid) {
    var o = new List<IntPtr>();
    EnumWindows((h,l) => {
      uint p; GetWindowThreadProcessId(h, out p);
      if (p == pid && IsWindowVisible(h)) o.Add(h);
      return true;
    }, IntPtr.Zero);
    return o;
  }
  public static List<IntPtr> Children(IntPtr parent) {
    var o = new List<IntPtr>();
    EnumChildWindows(parent, (h,l) => { o.Add(h); return true; }, IntPtr.Zero);
    return o;
  }
}
"@

$WM_COMMAND = 0x0111
$BM_CLICK   = 0x00F5

function Get-Windows { [SapUI]::TopWindows([uint32]$proc.Id) }

function Find-Window([string]$class, [string]$titleLike, [int]$timeoutSec = 20) {
  $deadline = (Get-Date).AddSeconds($timeoutSec)
  while ((Get-Date) -lt $deadline) {
    foreach ($h in Get-Windows) {
      $c = [SapUI]::Cls($h); $t = [SapUI]::Txt($h)
      if (($class -eq "" -or $c -eq $class) -and ($titleLike -eq "" -or $t -like $titleLike)) { return $h }
    }
    Start-Sleep -Milliseconds 200
  }
  return [IntPtr]::Zero
}

function Set-DialogFile([IntPtr]$dlg, [string]$path) {
  # Classic Win32 file dialog (#32770): the filename box is an Edit with control
  # id 1148 (inside a ComboBoxEx32) and the accept button has id 1.
  $edits = @(); $buttons = @()
  foreach ($c in [SapUI]::Children($dlg)) {
    switch ([SapUI]::Cls($c)) {
      "Edit"   { $edits += $c }
      "Button" { $buttons += $c }
    }
  }
  if ($edits.Count -eq 0) { return $false }
  $target = $edits | Where-Object { [SapUI]::GetDlgCtrlID($_) -in 1148, 1152 } | Select-Object -First 1
  if (-not $target) { $target = $edits[0] }

  # Type the path one character at a time. SetWindowText does NOT work here:
  # the filename box is an Edit hosted inside a ComboBoxEx32, and setting the
  # inner Edit's text leaves the combo -- which is what the dialog reads on OK
  # -- still empty, so the dialog closes having accepted nothing and the app
  # silently writes no file. Real WM_CHARs go through the combo properly.
  [SapUI]::SendMessageW($target, 0x000C, [IntPtr]::Zero, [IntPtr]::Zero) | Out-Null  # clear
  foreach ($ch in $path.ToCharArray()) {
    [SapUI]::SendMessageW($target, 0x0102, [IntPtr][int][char]$ch, [IntPtr]1) | Out-Null
  }
  Start-Sleep -Milliseconds 500
  $typed = [SapUI]::Txt($target)
  if ($typed -ne $path) {
    Write-Warning "filename box reads '$typed', expected '$path'"
  }

  # Click the accept button itself. Always Post, never Send: a Send blocks until
  # whatever the click opens has been dismissed, which deadlocks this script
  # against a modal dialog.
  $ok = $buttons | Where-Object { [SapUI]::GetDlgCtrlID($_) -eq 1 } | Select-Object -First 1
  if ($ok) {
    [SapUI]::PostMessageW($ok, $BM_CLICK, [IntPtr]::Zero, [IntPtr]::Zero) | Out-Null
  } else {
    [SapUI]::PostMessageW($dlg, $WM_COMMAND, [IntPtr]1, [IntPtr]::Zero) | Out-Null
  }
  return $true
}

function Find-Control([IntPtr]$parent, [string]$class, [string]$text) {
  foreach ($c in [SapUI]::Children($parent)) {
    if ([SapUI]::Cls($c) -eq $class -and ($text -eq "" -or [SapUI]::Txt($c) -eq $text)) { return $c }
  }
  return [IntPtr]::Zero
}

function Wait-WindowGone([IntPtr]$h, [int]$sec = 15) {
  $deadline = (Get-Date).AddSeconds($sec)
  while ((Get-Date) -lt $deadline) {
    if (-not ([SapUI]::TopWindows([uint32]$proc.Id) -contains $h)) { return $true }
    Start-Sleep -Milliseconds 200
  }
  return $false
}

function Dismiss-Popups([int]$rounds = 6) {
  for ($i = 0; $i -lt $rounds; $i++) {
    $found = $false
    foreach ($h in Get-Windows) {
      if ($h -eq $main) { continue }
      $c = [SapUI]::Cls($h)
      if ($c -eq "#32770" -or $c -like "TMessage*" -or $c -eq "TAboutBox") {
        $t = [SapUI]::Txt($h)
        # Report it. Swallowing these silently once hid a corrupted config for
        # a long debugging session: the app was saying so in a message box the
        # whole time.
        $body = @()
        foreach ($c2 in [SapUI]::Children($h)) {
          $bt = [SapUI]::Txt($c2)
          if ($bt -and [SapUI]::Cls($c2) -notmatch "Button") { $body += $bt }
        }
        Write-Host ("  popup [{0}] '{1}'{2}" -f $c, $t,
                    $(if ($body) { " -- " + ($body -join " / ") } else { "" }))
        [SapUI]::SendMessageW($h, $WM_COMMAND, [IntPtr]1, [IntPtr]::Zero) | Out-Null
        $found = $true
        Start-Sleep -Milliseconds 400
      }
    }
    if (-not $found) { break }
  }
}

# ---------------------------------------------------------------- run ------
if (Test-Path -LiteralPath $Output) { Remove-Item -LiteralPath $Output -Force }

Write-Host "launching $(Split-Path -Leaf $Exe) ..."
$proc = Start-Process $Exe -PassThru
try {
  $main = Find-Window "TMainForm" "*Cyclone Image Creation*" 30
  if ($main -eq [IntPtr]::Zero) { Write-Error "main window did not appear"; exit 2 }
  Start-Sleep -Milliseconds 800
  [SapUI]::SetForegroundWindow($main) | Out-Null

  # --- File > Load Cyclone Configuration (id 2) ---------------------------
  Write-Host "loading configuration: $Config"
  [SapUI]::PostMessageW($main, $WM_COMMAND, [IntPtr]2, [IntPtr]::Zero) | Out-Null
  $dlg = Find-Window "#32770" "" 20
  if ($dlg -eq [IntPtr]::Zero) { Write-Error "open-configuration dialog did not appear"; exit 2 }
  if (-not (Set-DialogFile $dlg $Config)) { Write-Error "could not fill the open dialog"; exit 2 }
  if (-not (Wait-WindowGone $dlg 15)) {
    Write-Error "the open dialog did not close -- the configuration path was probably rejected"
    exit 2
  }
  Start-Sleep -Seconds 2
  Dismiss-Popups

  # --- set the image description ------------------------------------------
  # This is what the Cyclone shows when an operator picks the image, so it must
  # be the release name -- not the output filename, which is where a stray
  # suffix like "_myself" ends up baked into the image.
  if ($Describe -eq "") {
    $Describe = [System.IO.Path]::GetFileNameWithoutExtension($Output)
  }
  $descEdit = $null
  $descTop = [int]::MaxValue
  foreach ($c in [SapUI]::Children($main)) {
    if ([SapUI]::Cls($c) -eq "TEdit" -and [SapUI]::IsWindowVisible($c)) {
      $r = New-Object SapUI+RECT
      [SapUI]::GetWindowRect($c, [ref]$r) | Out-Null
      # the description box sits above the barcode box; take the higher one
      if (-not $descEdit -or $r.T -lt $descTop) { $descEdit = $c; $descTop = $r.T }
    }
  }
  if ($descEdit) {
    [SapUI]::SetWindowTextW($descEdit, $Describe) | Out-Null
    Write-Host "image description: $Describe"
  } else {
    Write-Warning "could not find the image description field"
  }

  # --- click 'Disk Only' ---------------------------------------------------
  $btn = Find-Control $main "TButton" "Disk Only"
  if ($btn -eq [IntPtr]::Zero) { Write-Error "'Disk Only' button not found"; exit 2 }
  Write-Host "saving image: $Output"
  [SapUI]::PostMessageW($btn, $BM_CLICK, [IntPtr]::Zero, [IntPtr]::Zero) | Out-Null

  $dlg2 = Find-Window "#32770" "" 25
  if ($dlg2 -eq [IntPtr]::Zero) { Write-Error "save-image dialog did not appear"; exit 2 }
  if (-not (Set-DialogFile $dlg2 $Output)) { Write-Error "could not fill the save dialog"; exit 2 }
  Wait-WindowGone $dlg2 20 | Out-Null

  # --- wait for the file ---------------------------------------------------
  # The image is written well after the dialog closes, and it appears at zero
  # length first. Waiting for a stable NON-ZERO size is the whole point: an
  # earlier version of this script checked once, saw 0 bytes, and wrongly
  # reported failure for an image that completed seconds later.
  $deadline = (Get-Date).AddSeconds($TimeoutSec)
  $stable = 0; $prev = -1
  while ((Get-Date) -lt $deadline) {
    if (Test-Path -LiteralPath $Output) {
      $len = (Get-Item -LiteralPath $Output).Length
      if ($len -gt 0 -and $len -eq $prev) {
        $stable++
        if ($stable -ge 3) { break }           # unchanged for ~1.5s
      } else {
        $stable = 0
      }
      $prev = $len
    }
    Start-Sleep -Milliseconds 500
  }
} finally {
  if (-not $KeepOpen) {
    Start-Sleep -Milliseconds 500
    try { if (-not $proc.HasExited) { $proc.Kill(); $proc.WaitForExit(5000) | Out-Null } } catch {}
  }
}

if (-not (Test-Path -LiteralPath $Output)) {
  Write-Error "no image was produced at $Output"
  exit 3
}
$len = (Get-Item -LiteralPath $Output).Length
# .NET rather than Get-FileHash: this runs under whichever powershell.exe the
# caller has, and Get-FileHash is not present in all of them.
try {
  $sha = [BitConverter]::ToString(
    [System.Security.Cryptography.SHA256]::Create().ComputeHash(
      [System.IO.File]::ReadAllBytes($Output))).Replace("-", "")
} catch { $sha = "(hash unavailable)" }
Write-Host ("produced {0} ({1} bytes)" -f (Split-Path -Leaf $Output), $len)
Write-Host ("sha256 {0}" -f $sha)
exit 0

