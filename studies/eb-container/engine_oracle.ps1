param([string]$Managed, [string]$Vectors, [string]$Out)
# Run the ENGINE's own script loader on the bytes a case names, and write down what it holds afterwards.
# No game is launched: a built Assembly-CSharp.dll is loaded and three managed methods are called --
# EventEngineUtils.GetFileMode (public) and EventEngineUtils.SetupEventData (private static; it calls
# ReadEventDataHeader and ObjTable.ReadData). Nothing is written but $Out (and the engine logger's file,
# beside the process: the caller runs this in a temp directory).
$ErrorActionPreference = 'Stop'
[void][Reflection.Assembly]::LoadFrom((Join-Path $Managed 'Memoria.Prime.dll'))
$asm = [Reflection.Assembly]::LoadFrom((Join-Path $Managed 'Assembly-CSharp.dll'))
$utils = $asm.GetType('EventEngineUtils', $true)
$any = [Reflection.BindingFlags]'Public,NonPublic,Static'
$setup = $utils.GetMethod('SetupEventData', $any)
$mode = $utils.GetMethod('GetFileMode', $any)
if ($null -eq $setup -or $null -eq $mode) { throw 'this Assembly-CSharp.dll has no EventEngineUtils.SetupEventData / GetFileMode: it is not Memoria v2026.11.09 or later' }
$pCount = $utils.GetProperty('EntryCount', $any)
$pTable = $utils.GetProperty('EntryTable', $any)
$pData = $utils.GetProperty('EntryData', $any)
$pIndex = $utils.GetProperty('EntryIndexing', $any)

function Get-Inner($e) { while ($e.InnerException) { $e = $e.InnerException }; $e.GetType().Name + ': ' + $e.Message }

$cases = Get-Content -Raw -Encoding UTF8 $Vectors | ConvertFrom-Json
$res = New-Object System.Collections.ArrayList
foreach ($c in $cases) {
    $list = [System.Collections.Generic.List[byte[]]]::new()      # ::new(), not New-Object: no PSObject wrapper to trip Invoke
    $modes = New-Object System.Collections.ArrayList
    $err = $null
    $rows = New-Object System.Collections.ArrayList
    $indexing = New-Object System.Collections.ArrayList
    $count = -1
    try {
        foreach ($b64 in $c.files) {
            [byte[]]$bytes = [Convert]::FromBase64String([string]$b64)
            $list.Add($bytes)
            [void]$modes.Add([int]$mode.Invoke($null, [object[]](, $bytes)))
        }
        [void]$setup.Invoke($null, [object[]](, $list))
        $count = [int]$pCount.GetValue($null, $null)
        $table = $pTable.GetValue($null, $null)
        $data = $pData.GetValue($null, $null)
        for ($i = 0; $i -lt $table.Count; $i++) {
            $t = $table[$i]
            [void]$rows.Add([pscustomobject]@{
                memoria_id = [int]$t.memoria_id; player_link = [int]$t.player_link; append_mode = [int]$t.append_mode
                ofs = [int]$t.ofs; size = [int]$t.size; varn = [int]$t.varn; flags = [int]$t.flags; pad = [int]$t.pad
                mod_index = [int]$t.mod_index; data = [Convert]::ToBase64String([byte[]]$data[$i])
            })
        }
        foreach ($ix in $pIndex.GetValue($null, $null)) { [void]$indexing.Add([string]::Join(',', [int[]]$ix)) }
    } catch { $err = Get-Inner $_.Exception }
    [void]$res.Add([pscustomobject]@{ name = $c.name; modes = $modes; count = $count; rows = $rows; indexing = $indexing; err = $err })
}
$doc = [pscustomobject]@{ assembly = $asm.Location; cases = $res }
$doc | ConvertTo-Json -Depth 6 -Compress | Out-File -Encoding utf8 $Out
"ran $($res.Count) cases through $($asm.Location)"
