param(
    [string]$ResDir = ""
)

$ErrorActionPreference = 'Stop'
. (Join-Path $PSScriptRoot '_common.ps1')

$dirs = Resolve-MaaDirs -InputResDir $ResDir
$logPath = Find-MaafwLog -OutDir $dirs.OutDir
if (-not $logPath) {
    [Console]::Error.WriteLine('maafw.log not found')
    exit 1
}

$catCandidates = @()
if ($dirs.ResDir) { $catCandidates += Join-PathSegments @($dirs.ResDir, 'image', 'elite', 'catalog.json') }
$catCandidates += @(
    (Join-PathSegments @('resource', 'base', 'image', 'elite', 'catalog.json')),
    (Join-PathSegments @('assets', 'resource', 'base', 'image', 'elite', 'catalog.json'))
)
$cp = $catCandidates | Where-Object { $_ -and (Test-Path -LiteralPath $_) } | Select-Object -First 1

$cat = if ($cp) { @(Get-Content -LiteralPath $cp -Raw -Encoding UTF8 | ConvertFrom-Json) } else { @() }
$validIds = [System.Collections.Generic.HashSet[string]]::new()
foreach ($e in $cat) {
    if ($e.id) { [void]$validIds.Add([string]$e.id) }
}

$doneLines = Read-DoneLinesSinceMarker -LogPath $logPath -MarkerName 'WC4_ScanEliteAnchor'
$levels = @{}
foreach ($ln in $doneLines) {
    if ($ln -notlike '*PipelineTask node done*' -or $ln -like '*CommandAction*') { continue }
    if ($ln -cmatch '"name":"WC4_ScanElite_([a-z0-9_]+)_Lv([1-9]|1[0-2]|Unknown)"') {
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

if ($unlocked.Count -eq 0 -and -not ($doneLines -cmatch '"name":"WC4_ScanEliteFinish"')) {
    throw 'No completed elite scan. Previous report kept.'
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
Write-Utf8NoBom -Path $outPath -Content (($payload | ConvertTo-Json -Depth 12) + "`n")
