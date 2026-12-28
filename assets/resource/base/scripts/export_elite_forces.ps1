param(
    [string]$ResDir = ""
)

$ErrorActionPreference = 'Stop'

function Resolve-MaaDirs {
    param([string]$InputResDir)
    $resolvedRes = if ($InputResDir) { $InputResDir -replace '/', '\' } else { '' }
    if (-not $resolvedRes) {
        if ($PSScriptRoot) {
            $resolvedRes = Split-Path -Path $PSScriptRoot -Parent
        }
    }
    $outDir = $null
    if ($resolvedRes) {
        $resRoot = Split-Path -Path $resolvedRes -Parent
        $baseRes = Join-Path $resRoot 'base'
        if (Test-Path -LiteralPath $baseRes) {
            $resolvedRes = $baseRes
        }
        $parent = Split-Path -Path $resRoot -Parent
        if ((Split-Path -Path $parent -Leaf) -eq 'assets') {
            $outDir = Split-Path -Path $parent -Parent
        } else {
            $outDir = $parent
        }
    }
    if (-not $outDir) {
        $outDir = (Get-Location).Path
    }
    return @{
        ResDir = $resolvedRes
        OutDir = $outDir
    }
}

function Find-MaafwLog {
    param([string]$OutDir)
    $candidates = @(
        (Join-Path $OutDir 'debug\maafw.log'),
        (Join-Path $OutDir 'debug\debug\maafw.log'),
        (Join-Path $OutDir 'gui\debug\maafw.log'),
        'debug\maafw.log',
        'debug\debug\maafw.log',
        '..\debug\maafw.log'
    )
    return $candidates |
        Where-Object { $_ -and (Test-Path -LiteralPath $_) } |
        ForEach-Object { Get-Item -LiteralPath $_ } |
        Sort-Object LastWriteTime -Descending |
        Select-Object -First 1 -ExpandProperty FullName
}

function Write-Utf8NoBom {
    param([string]$Path, [string]$Content)
    $enc = New-Object System.Text.UTF8Encoding($false)
    [System.IO.File]::WriteAllText($Path, $Content, $enc)
}

$dirs = Resolve-MaaDirs -InputResDir $ResDir
$logPath = Find-MaafwLog -OutDir $dirs.OutDir
$catCandidates = @()
if ($dirs.ResDir) { $catCandidates += Join-Path $dirs.ResDir 'image\elite\catalog.json' }
$catCandidates += @('resource\base\image\elite\catalog.json', 'assets\resource\base\image\elite\catalog.json')
$cp = $catCandidates | Where-Object { $_ -and (Test-Path -LiteralPath $_) } | Select-Object -First 1

$cat = if ($cp) { Get-Content -LiteralPath $cp -Raw -Encoding UTF8 | ConvertFrom-Json } else { @() }
$validIds = [System.Collections.Generic.HashSet[string]]::new()
foreach ($e in $cat) {
    if ($e.id) { [void]$validIds.Add([string]$e.id) }
}

$levels = @{}
if (-not $logPath) {
    [Console]::Error.WriteLine('maafw.log not found')
    exit 1
}
$lines = Get-Content -LiteralPath $logPath -Encoding UTF8
$start = 0
for ($i = $lines.Count - 1; $i -ge 0; $i--) {
    $ln = $lines[$i]
    if ($ln -like '*PipelineTask node done*' -and $ln -notlike '*CommandAction*' -and $ln -like '*"name":"WC4_ScanEliteAnchor"*') {
        $start = $i
        break
    }
}
for ($i = $start; $i -lt $lines.Count; $i++) {
    $ln = $lines[$i]
    if ($ln -notlike '*PipelineTask node done*') { continue }
    if ($ln -match '"name":"WC4_ScanElite_([a-z0-9_]+)_Lv([0-9]+|Unknown)"') {
        $u = $Matches[1]
        if ($validIds.Count -gt 0 -and -not $validIds.Contains($u)) { continue }
        $lv = if ($Matches[2] -eq 'Unknown') { -1 } else { [int]$Matches[2] }
        if (-not $levels.ContainsKey($u) -or $lv -gt $levels[$u]) {
            $levels[$u] = $lv
        }
    }
}

$byCat = [ordered]@{ infantry = @(); armor = @(); artillery = @(); navy = @(); air = @() }
$unlocked = @()
$allUnits = @()
foreach ($e in $cat) {
    $eid = [string]$e.id
    $isU = $levels.ContainsKey($eid)
    $lv = if ($isU) { $levels[$eid] } else { 0 }
    $allUnits += [ordered]@{
        id          = $e.id
        name        = $e.name
        category    = $e.category
        category_cn = $e.category_cn
        unlocked    = $isU
        level       = $lv
    }
    if ($isU) {
        $unlocked += [ordered]@{
            id          = $e.id
            name        = $e.name
            category    = $e.category
            category_cn = $e.category_cn
            level       = $lv
        }
        if ($byCat.Contains([string]$e.category)) {
            $byCat[[string]$e.category] += [ordered]@{
                id    = $e.id
                name  = $e.name
                level = $lv
            }
        }
    }
}

$payload = [ordered]@{
    scanned_at     = (Get-Date -Format 'yyyy-MM-ddTHH:mm:ssK')
    total_catalog  = $cat.Count
    unlocked_count = $unlocked.Count
    locked_count   = ($cat.Count - $unlocked.Count)
    by_category    = $byCat
    unlocked_units = $unlocked
    units          = $allUnits
}

$outPath = Join-Path $dirs.OutDir 'elite_forces.json'
Write-Utf8NoBom -Path $outPath -Content (($payload | ConvertTo-Json -Depth 6) + "`n")
