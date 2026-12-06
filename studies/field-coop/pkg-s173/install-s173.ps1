# install-s173.ps1 -- put the s173 co-op package (Memoria v2026.11.09) on THIS machine, with a backup, or take it back off.
#
# Run it with FF9 and the Memoria launcher closed, from the package folder:
#   powershell -NoProfile -ExecutionPolicy Bypass -File .\install-s173.ps1
# If FF9 is not in the default Steam folder, name it:
#   powershell -NoProfile -ExecutionPolicy Bypass -File .\install-s173.ps1 -Game "D:\SteamLibrary\steamapps\common\FINAL FANTASY IX"
# To put the machine back exactly as it was, name the backup folder the install printed:
#   powershell -NoProfile -ExecutionPolicy Bypass -File .\install-s173.ps1 -Restore "C:\Users\<you>\Desktop\FF9-backup-before-s173-<time>"
#
# What the install does, in this order:
#   1. checks the package itself (every file against its list) and stops if anything is damaged
#   2. makes a backup folder on the Desktop: every Memoria file it will replace, the four mod folders as they are,
#      Memoria.ini, and a copy of the save folder; and RESTORE-LIST.txt, written before anything in the game folder changes
#   3. replaces the four mod folders with the package's, and copies the package's Memoria files over the game folder
#   4. checks every file it wrote
# If any copy fails, it puts back everything it had changed, from the backup, and says so.
# It never touches Memoria.ini, Settings.ini or the saves (the backup only copies them).
param(
    [string]$Game = 'C:\Program Files (x86)\Steam\steamapps\common\FINAL FANTASY IX',
    [string]$Restore = '',
    [string]$BackupRoot = ''    # where the backup folder goes (default: the Desktop)
)
$ErrorActionPreference = 'Stop'
$pkg = $PSScriptRoot
$folders = @('FF9CustomMap-world', 'FF9CustomMap-schema', 'FF9CustomMap-msgs', 'FF9Coop')
$saves = Join-Path $env:USERPROFILE 'AppData\LocalLow\SquareEnix\FINAL FANTASY IX'
if ($env:FF9PKG_SAVES) { $saves = $env:FF9PKG_SAVES }    # a test seam only: the save folder the backup copies

function FileSha([string]$p) { return (Get-FileHash -LiteralPath $p -Algorithm SHA256).Hash.ToLower() }
function ReadList([string]$path) {
    $h = @{}
    foreach ($line in Get-Content -LiteralPath $path -Encoding UTF8) {
        $i = $line.IndexOf(' *')
        if ($i -lt 0) { continue }
        $h[$line.Substring($i + 2)] = $line.Substring(0, $i)
    }
    return $h
}
function CopyFile([string]$src, [string]$dst) {
    $d = Split-Path -Parent $dst
    if (-not (Test-Path -LiteralPath $d)) { New-Item -ItemType Directory -Path $d -Force | Out-Null }
    [System.IO.File]::Copy($src, $dst, $true)
}
function CopyTree([string]$src, [string]$dst) {
    # a whole folder, file by file (works across drives; keeps empty folders out of it)
    if (-not (Test-Path -LiteralPath $dst)) { New-Item -ItemType Directory -Path $dst -Force | Out-Null }
    $n = 0
    foreach ($file in @(Get-ChildItem -LiteralPath $src -Recurse -File -Force)) {
        CopyFile $file.FullName (Join-Path $dst $file.FullName.Substring($src.Length + 1))
        $n++
    }
    return $n
}
function GameIsRunning {
    $p = @(Get-Process -ErrorAction SilentlyContinue | Where-Object { $_.ProcessName -match '^(FF9|FF9_Launcher|Memoria\.Launcher)$' })
    return ($p.Count -gt 0)
}
function Stop-Here([string]$why) { Write-Output ('STOPPED: ' + $why); exit 1 }

if (-not (Test-Path -LiteralPath (Join-Path $Game 'x64\FF9.exe'))) {
    Stop-Here ('no FF9 install at "' + $Game + '" -- pass -Game "<your FINAL FANTASY IX folder>"')
}
$Game = (Resolve-Path -LiteralPath $Game).ProviderPath
if (GameIsRunning) { Stop-Here 'FF9 or the Memoria launcher is running: close it, then run this again.' }

# ---------------------------------------------------------------- restore
# Do-Restore prints as it goes and leaves its verdict in $script:restored: a PowerShell function's printed lines ARE its
# return value, so it returns nothing (a returned $false beside them would read as true).
$script:restored = $false
function Do-Restore([string]$bk) {
    $script:restored = $false
    $listPath = Join-Path $bk 'RESTORE-LIST.txt'
    if (-not (Test-Path -LiteralPath $listPath)) { Write-Output ('no RESTORE-LIST.txt in "' + $bk + '"'); return }
    Write-Output ('Restoring ' + $Game + ' from ' + $bk)
    $failed = 0
    foreach ($line in Get-Content -LiteralPath $listPath -Encoding UTF8) {
        if ($line -notmatch '^(new|changed|folder|nofolder) \*(.+)$') { continue }
        $kind = $Matches[1]; $rel = $Matches[2]
        $dst = Join-Path $Game ($rel.Replace('/', '\'))
        try {
            if ($kind -eq 'new') {
                if (Test-Path -LiteralPath $dst) { Remove-Item -LiteralPath $dst -Force }
            } elseif ($kind -eq 'changed') {
                $pre = Join-Path $bk ('memoria\' + $rel.Replace('/', '\'))
                # a file the install never got to write is already its own pre-image: leave it
                if (-not (Test-Path -LiteralPath $dst) -or (FileSha $dst) -ne (FileSha $pre)) { CopyFile $pre $dst }
            } else {
                if (Test-Path -LiteralPath $dst) { Remove-Item -LiteralPath $dst -Recurse -Force }
                if ($kind -eq 'folder') { CopyTree (Join-Path $bk ('mods\' + $rel)) $dst | Out-Null }
            }
        } catch {
            $failed++
            Write-Output ('  could not restore ' + $rel + ': ' + $_.Exception.Message)
        }
    }
    if ($failed -gt 0) {
        Write-Output ('RESTORE INCOMPLETE: ' + $failed + ' item(s) failed (above). Close anything using the FF9 folder and run the restore again:')
        Write-Output ('  powershell -NoProfile -ExecutionPolicy Bypass -File .\install-s173.ps1 -Restore "' + $bk + '"')
        return
    }
    $script:restored = $true
    Write-Output 'RESTORED: the game folder is as it was before the install (Memoria.ini and the saves were never changed).'
}
if ($Restore -ne '') {
    Do-Restore $Restore
    if ($script:restored) { exit 0 }
    exit 1
}

# ---------------------------------------------------------------- install
Write-Output ('Installing the s173 package into ' + $Game)
Write-Output '1. checking the package itself...'
$mem = ReadList (Join-Path $pkg 'MEMORIA-MANIFEST.txt')
$mods = ReadList (Join-Path $pkg 'FOLDERS-MANIFEST.txt')
foreach ($set in @(@('memoria', $mem), @('mods', $mods))) {
    foreach ($rel in $set[1].Keys) {
        $p = Join-Path $pkg ($set[0] + '\' + $rel.Replace('/', '\'))
        if (-not (Test-Path -LiteralPath $p) -or (FileSha $p) -ne $set[1][$rel]) {
            Stop-Here ('the package is damaged (' + $set[0] + '/' + $rel + '): unzip it again. Nothing was changed.')
        }
    }
}
Write-Output ('   OK: ' + $mem.Count + ' Memoria files, ' + $mods.Count + ' mod-folder files')

$stamp = Get-Date -Format 'yyyyMMdd-HHmmss'
if ($BackupRoot -eq '') { $BackupRoot = [Environment]::GetFolderPath('Desktop') }
$bk = Join-Path $BackupRoot ('FF9-backup-before-s173-' + $stamp)
Write-Output ('2. backing up into ' + $bk)
New-Item -ItemType Directory -Path $bk -Force | Out-Null
$list = New-Object System.Collections.Generic.List[string]
$todo = New-Object System.Collections.Generic.List[string]
$same = 0
foreach ($rel in ($mem.Keys | Sort-Object)) {
    $dst = Join-Path $Game ($rel.Replace('/', '\'))
    if (-not (Test-Path -LiteralPath $dst)) { $list.Add('new *' + $rel); $todo.Add($rel); continue }
    if ((FileSha $dst) -eq $mem[$rel]) { $same++; continue }
    CopyFile $dst (Join-Path $bk ('memoria\' + $rel.Replace('/', '\')))
    $list.Add('changed *' + $rel); $todo.Add($rel)
}
foreach ($f in $folders) {
    $src = Join-Path $Game $f
    if (Test-Path -LiteralPath $src) {
        $n = CopyTree $src (Join-Path $bk ('mods\' + $f))
        $list.Add('folder *' + $f)
        Write-Output ('   ' + $f + ': ' + $n + ' files backed up')
    } else {
        $list.Add('nofolder *' + $f)
        Write-Output ('   ' + $f + ': not on this machine yet')
    }
}
$ini = Join-Path $Game 'Memoria.ini'
if (Test-Path -LiteralPath $ini) { CopyFile $ini (Join-Path $bk 'Memoria.ini') }
if (Test-Path -LiteralPath $saves) {
    $n = CopyTree $saves (Join-Path $bk 'saves')
    Write-Output ('   the save folder: ' + $n + ' files copied (a copy only; the install never touches saves)')
}
[System.IO.File]::WriteAllLines((Join-Path $bk 'RESTORE-LIST.txt'), $list.ToArray())
Write-Output ('   Memoria files: ' + $todo.Count + ' to write (' + $same + ' already the same)')

Write-Output '3. installing...'
try {
    foreach ($f in $folders) {
        $dst = Join-Path $Game $f
        if (Test-Path -LiteralPath $dst) { Remove-Item -LiteralPath $dst -Recurse -Force }
        $n = CopyTree (Join-Path $pkg ('mods\' + $f)) $dst
        Write-Output ('   ' + $f + ': ' + $n + ' files')
    }
    foreach ($rel in $todo) {
        CopyFile (Join-Path $pkg ('memoria\' + $rel.Replace('/', '\'))) (Join-Path $Game ($rel.Replace('/', '\')))
    }
    Write-Output ('   Memoria files: ' + $todo.Count + ' written')
} catch {
    Write-Output ('A COPY FAILED: ' + $_.Exception.Message)
    if ($_.Exception.ToString() -match 'UnauthorizedAccess|denied') {
        Write-Output '(Windows refused the write: run PowerShell as administrator, then run this again.)'
    }
    Write-Output 'Putting everything back from the backup...'
    Do-Restore $bk
    if ($script:restored) { Write-Output 'NOT INSTALLED: the machine is as it was.' }
    exit 1
}

Write-Output '4. checking what was written...'
$bad = 0
foreach ($rel in $mem.Keys) {
    $p = Join-Path $Game ($rel.Replace('/', '\'))
    if (-not (Test-Path -LiteralPath $p) -or (FileSha $p) -ne $mem[$rel]) { $bad++; Write-Output ('   differs: ' + $rel) }
}
foreach ($rel in $mods.Keys) {
    $p = Join-Path $Game ($rel.Replace('/', '\'))
    if (-not (Test-Path -LiteralPath $p) -or (FileSha $p) -ne $mods[$rel]) { $bad++; Write-Output ('   differs: ' + $rel) }
}
if ($bad -gt 0) {
    Write-Output ('INSTALL CHECK FAILED on ' + $bad + ' file(s). To put the machine back:')
    Write-Output ('  powershell -NoProfile -ExecutionPolicy Bypass -File .\install-s173.ps1 -Restore "' + $bk + '"')
    exit 1
}
Write-Output 'INSTALLED and checked. Next: run check-s173.ps1 (README, step 0).'
Write-Output ('The backup is ' + $bk + '. To undo the install:')
Write-Output ('  powershell -NoProfile -ExecutionPolicy Bypass -File .\install-s173.ps1 -Restore "' + $bk + '"')
exit 0
