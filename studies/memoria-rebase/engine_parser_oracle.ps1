param([string]$Managed, [string]$Vectors, [string]$Out)
# Load the ENGINE's own parsers from a built Assembly-CSharp.dll and run them on the strings the kit wrote.
# No game is launched: only managed code is called (the set types, the BattlePatch value parser, the list-cell parser).
$ErrorActionPreference = 'Stop'
[void][Reflection.Assembly]::LoadFrom((Join-Path $Managed 'Memoria.Prime.dll'))
$asm = [Reflection.Assembly]::LoadFrom((Join-Path $Managed 'Assembly-CSharp.dll'))
$elemSet = $asm.GetType('Memoria.Data.ElementSet', $true)
$catSet = $asm.GetType('Memoria.Data.EnemyCategorySet', $true)
$statusEntry = $asm.GetType('Memoria.Data.BattleStatusEntry', $true)
$static = [Reflection.BindingFlags]'Public,Static'
$elemTry = $elemSet.GetMethod('TryParse', $static)
$catTry = $catSet.GetMethod('TryParse', $static)
$listParse = $statusEntry.GetMethod('ParseElementList', $static)

$rows = Get-Content -Raw -Encoding UTF8 $Vectors | ConvertFrom-Json
$res = New-Object System.Collections.ArrayList
foreach ($v in $rows) {
    $got = $null; $err = $null
    try {
        if ($v.kind -eq 'bp-element' -or $v.kind -eq 'bp-element-number') {
            $a = @([string]$v.text, $null)
            if ($elemTry.Invoke($null, $a)) { $got = [int]$a[1].ToEffectElement() } else { $err = 'TryParse returned false' }
        } elseif ($v.kind -eq 'bp-category') {
            $a = @([string]$v.text, $null)
            if ($catTry.Invoke($null, $a)) { $got = [int]$a[1].ToEnemyCategory() } else { $err = 'TryParse returned false' }
        } elseif ($v.kind -eq 'csv-element') {
            $got = [int]$listParse.Invoke($null, @([string]$v.text)).ToEffectElement()
        } else { $err = 'unknown kind' }
    } catch {
        $e = $_.Exception; while ($e.InnerException) { $e = $e.InnerException }
        $err = $e.GetType().Name + ': ' + $e.Message
    }
    [void]$res.Add([pscustomobject]@{ kind = $v.kind; mask = $v.mask; text = $v.text; got = $got; err = $err })
}
$doc = [pscustomobject]@{ assembly = $asm.Location; rows = $res }
$doc | ConvertTo-Json -Depth 4 -Compress | Out-File -Encoding utf8 $Out
"parsed $($res.Count) strings with $($asm.Location)"
