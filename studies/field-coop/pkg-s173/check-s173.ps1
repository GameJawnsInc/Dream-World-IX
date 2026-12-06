# check-s173.ps1 -- the s173 co-op package (Memoria v2026.11.09): a READ-ONLY compare of this machine's FF9 folder with the package.
#
# Run it on BOTH machines (the desktop and the laptop), with FF9 closed, from the package folder:
#   powershell -NoProfile -ExecutionPolicy Bypass -File .\check-s173.ps1
# If FF9 is not in the default Steam folder, name it:
#   powershell -NoProfile -ExecutionPolicy Bypass -File .\check-s173.ps1 -Game "D:\SteamLibrary\steamapps\common\FINAL FANTASY IX"
#
# It changes nothing. Four parts:
#   0. the package itself: every file in memoria\ and mods\ against its two lists (a bad unzip or copy shows here)
#   1. this install's Memoria files (the engine included) against the package's memoria\, and a line naming the engine
#   2. the four mod folders, file by file
#   3. the folders listed in Memoria.ini [Mod] FolderNames, and world-map files hiding in other mod folders
# The co-op version check and the world fingerprint both need the two machines to match, so every line must say OK on
# BOTH machines. The last line sums it up.
param([string]$Game = 'C:\Program Files (x86)\Steam\steamapps\common\FINAL FANTASY IX')
$ErrorActionPreference = 'Stop'
$pkg = $PSScriptRoot
$script:bad = 0
$folders = @('FF9CustomMap-world', 'FF9CustomMap-schema', 'FF9CustomMap-msgs', 'FF9Coop')
# engines this check can name (the Assembly-CSharp.dll sha256 of each)
$KNOWN = @{
    'd9530aa92def8fd473ede770dfa1c7e18f2495faa0d11dc5451785049c76c17d' = 's172 on Memoria v2026.11.09 (an earlier build, before the s173 stamp)';
    '4b106fd0ca87afb6326e82844cca78383b11cc25289096b9e60464ee1b99c4ff' = 's168 on the OLD Memoria (the previous package)';
    '12be3220520813a6dd4bc365b38a1f257eefe7819552b4f290bcefc9b0464096' = 's167 on the OLD Memoria';
    'b24e0123ac93960c78a841a12cb30587756c422e2f0b4fc406dd3bd51fc128e7' = 's166 on the OLD Memoria'
}
function Say([bool]$ok, [string]$text) {
    if ($ok) { Write-Output ('OK       ' + $text) } else { Write-Output ('DIFFERS  ' + $text); $script:bad++ }
}
function FileSha([string]$p) {
    return (Get-FileHash -LiteralPath $p -Algorithm SHA256).Hash.ToLower()
}
function ReadList([string]$name) {
    $h = @{}
    foreach ($line in Get-Content -LiteralPath (Join-Path $pkg $name) -Encoding UTF8) {
        $i = $line.IndexOf(' *')
        if ($i -lt 0) { continue }
        $h[$line.Substring($i + 2)] = $line.Substring(0, $i)
    }
    return $h
}
function Finish {
    if ($script:bad -eq 0) {
        Write-Output 'ALL OK: this machine matches the s173 package.'
        exit 0
    }
    Write-Output ([string]$script:bad + ' check(s) DIFFER: fix those lines before playing (see the README, step 0).')
    exit 1
}
if (-not (Test-Path -LiteralPath (Join-Path $Game 'x64\FF9_Data\Managed'))) {
    Write-Output ('No FF9 install at "' + $Game + '" -- pass -Game "<your FINAL FANTASY IX folder>"')
    exit 2
}
$Game = (Resolve-Path -LiteralPath $Game).ProviderPath
Write-Output ('Checking ' + $Game + ' against the package in ' + $pkg)

# 0. the package itself
Write-Output '-- 0. the package itself (memoria and mods against their lists)'
$absent = @(@('MEMORIA-MANIFEST.txt', 'FOLDERS-MANIFEST.txt') | Where-Object { -not (Test-Path -LiteralPath (Join-Path $pkg $_)) })
foreach ($m in $absent) { Say $false ('package ' + $m + ' is missing') }
if ($absent.Count -gt 0) { Finish }
$mem = ReadList 'MEMORIA-MANIFEST.txt'
$mods = ReadList 'FOLDERS-MANIFEST.txt'
foreach ($set in @(@('memoria', $mem), @('mods', $mods))) {
    $dir = $set[0]; $list = $set[1]; $nbad = 0; $shown = @()
    foreach ($rel in $list.Keys) {
        $p = Join-Path $pkg ($dir + '\' + $rel.Replace('/', '\'))
        $ok = $false
        if (Test-Path -LiteralPath $p) { $ok = ((FileSha $p) -eq $list[$rel]) }
        if (-not $ok) { $nbad++; if ($shown.Count -lt 3) { $shown += $rel } }
    }
    Say ($nbad -eq 0) ('package ' + $dir + ': ' + $list.Count + ' files, ' + $nbad + ' missing or damaged')
    foreach ($s in $shown) { Write-Output ('           e.g. ' + $s) }
}
if ($script:bad -gt 0) {
    Write-Output 'The package itself is damaged: unzip it again before anything else.'
    Finish
}
$engineSha = $mem['x64/FF9_Data/Managed/Assembly-CSharp.dll']
function EngineName([string]$sha) {
    if ($sha -eq '') { return 'none (no Assembly-CSharp.dll)' }
    if ($sha -eq $engineSha) { return 's173 on Memoria v2026.11.09 (the package)' }
    if ($KNOWN.ContainsKey($sha)) { return $KNOWN[$sha] }
    return ('other ' + $sha.Substring(0, 16))
}

# 1. the Memoria install set
Write-Output '-- 1. the Memoria files (the engine DLLs included)'
$cur = @{}
foreach ($arch in @('x64', 'x86')) {
    $p = Join-Path $Game ($arch + '\FF9_Data\Managed\Assembly-CSharp.dll')
    $cur[$arch] = ''
    if (Test-Path -LiteralPath $p) { $cur[$arch] = FileSha $p }
}
Write-Output ('         engine in this install now: ' + (EngineName $cur['x64']))
Say ($cur['x64'] -eq $engineSha -and $cur['x86'] -eq $engineSha) ('x64 and x86 Assembly-CSharp.dll are the package''s engine (x64 ' + (EngineName $cur['x64']) + ', x86 ' + (EngineName $cur['x86']) + ')')
$missing = 0; $differ = 0; $shown = @()
foreach ($rel in ($mem.Keys | Sort-Object)) {
    $p = Join-Path $Game ($rel.Replace('/', '\'))
    if (-not (Test-Path -LiteralPath $p)) { $missing++; if ($shown.Count -lt 5) { $shown += ('missing ' + $rel) }; continue }
    if ((FileSha $p) -ne $mem[$rel]) { $differ++; if ($shown.Count -lt 5) { $shown += ('differs ' + $rel) } }
}
Say (($missing + $differ) -eq 0) ('Memoria files: ' + $mem.Count + ' files, ' + $missing + ' missing, ' + $differ + ' differ')
foreach ($s in $shown) { Write-Output ('           e.g. ' + $s) }

# 2. the four mod folders, file by file; tool backups (.bak-) and .lock files are ignored
Write-Output ('-- 2. ' + ($folders -join ', '))
foreach ($f in $folders) {
    $root = Join-Path $Game $f
    $missing = 0; $differ = 0; $extra = 0; $n = 0; $shown = @()
    foreach ($rel in @($mods.Keys | Where-Object { $_.StartsWith($f + '/') })) {
        $n++
        $p = Join-Path $Game ($rel.Replace('/', '\'))
        if (-not (Test-Path -LiteralPath $p)) { $missing++; if ($shown.Count -lt 3) { $shown += ('missing ' + $rel) }; continue }
        if ((FileSha $p) -ne $mods[$rel]) { $differ++; if ($shown.Count -lt 3) { $shown += ('differs ' + $rel) } }
    }
    if (Test-Path -LiteralPath $root) {
        foreach ($file in @(Get-ChildItem -LiteralPath $root -Recurse -File -Force)) {
            if ($file.Name -like '*.bak-*' -or $file.Name -like '*.lock') { continue }
            $rel = $f + '/' + $file.FullName.Substring($root.Length + 1).Replace('\', '/')
            if (-not $mods.ContainsKey($rel)) { $extra++; if ($shown.Count -lt 3) { $shown += ('extra ' + $rel) } }
        }
    }
    Say (($missing + $differ + $extra) -eq 0) ($f + ': ' + $n + ' files, ' + $missing + ' missing, ' + $differ + ' differ, ' + $extra + ' extra')
    foreach ($s in $shown) { Write-Output ('           e.g. ' + $s) }
}

# 3. the folder list, and no OTHER mod folder holding a world-map file (it would make the two world maps differ)
Write-Output '-- 3. Memoria.ini [Mod] FolderNames: the package folders listed, and world-map files in the other mod folders'
$ini = Join-Path $Game 'Memoria.ini'
$fl = ''
if (Test-Path -LiteralPath $ini) {
    $m = Select-String -LiteralPath $ini -Pattern '^\s*FolderNames\s*=' | Select-Object -First 1
    if ($m) { $fl = $m.Line.Trim() }
}
Write-Output ('         Memoria.ini: ' + $fl)
$names = @([regex]::Matches($fl, '"([^"]+)"') | ForEach-Object { $_.Groups[1].Value })
foreach ($f in $folders) { Say ($names -contains $f) ($f + ' is listed in [Mod] FolderNames') }
foreach ($name in $names) {
    if ($folders -contains $name) { continue }
    $root = Join-Path $Game $name
    $stray = @()
    foreach ($sub in @('FF9_Data\WorldMap', 'StreamingAssets\Data\World',
                       'StreamingAssets\assets\resources\commonasset\eventengine\eventbinary\world')) {
        $d = Join-Path $root $sub
        if (Test-Path -LiteralPath $d) {
            foreach ($file in @(Get-ChildItem -LiteralPath $d -Recurse -File -Force)) {
                if ($file.Name -like '*.bak-*' -or $file.Name -like '*.lock') { continue }
                $stray += $file.FullName
            }
        }
    }
    Say ($stray.Count -eq 0) ($name + ': ' + $stray.Count + ' world-map file(s)')
    foreach ($s in @($stray | Select-Object -First 3)) { Write-Output ('           e.g. ' + $s) }
}
Finish
