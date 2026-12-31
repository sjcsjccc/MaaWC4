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

$rosterPath = @()
if ($dirs.ResDir) { $rosterPath += Join-PathSegments @($dirs.ResDir, 'image', 'generals', 'roster.json') }
$rosterPath += @(
    (Join-PathSegments @('resource', 'base', 'image', 'generals', 'roster.json')),
    (Join-PathSegments @('assets', 'resource', 'base', 'image', 'generals', 'roster.json'))
)
$rp = $rosterPath | Where-Object { $_ -and (Test-Path -LiteralPath $_) } | Select-Object -First 1

$roster = if ($rp) { @(Get-Content -LiteralPath $rp -Raw -Encoding UTF8 | ConvertFrom-Json) } else { @() }
$validIds = [System.Collections.Generic.HashSet[string]]::new()
foreach ($e in $roster) {
    if ($e.id) { [void]$validIds.Add([string]$e.id) }
}

$doneLines = Read-DoneLinesSinceMarker -LogPath $logPath -MarkerName 'WC4_ScanGenAnchorRecruit'
$ids = [System.Collections.Generic.HashSet[string]]::new()
foreach ($ln in $doneLines) {
    if ($ln -notlike '*PipelineTask node done*' -or $ln -like '*CommandAction*') { continue }
    if ($ln -cmatch '"name":"WC4_ScanGen_([a-z0-9_]+)"') {
        $gid = $Matches[1]
        if ($validIds.Count -eq 0 -or $validIds.Contains($gid)) {
            [void]$ids.Add($gid)
        }
    }
}

$byTier = [ordered]@{ gold = @(); silver = @(); bronze = @() }
$byRole = [ordered]@{ tank = @(); artillery = @(); infantry = @(); navy = @(); air = @() }
$gens = @()
foreach ($e in $roster) {
    if ($ids.Contains([string]$e.id)) {
        if ($byTier.Contains([string]$e.tier)) { $byTier[[string]$e.tier] += $e.name }
        if ($byRole.Contains([string]$e.default_role)) { $byRole[[string]$e.default_role] += $e.name }
        $gens += [ordered]@{
            id           = $e.id
            name         = $e.name
            tier         = $e.tier
            default_role = $e.default_role
            template     = $e.template
        }
    }
}

if ($gens.Count -eq 0 -and -not ($doneLines -cmatch '"name":"WC4_ScanGenFinish"')) {
    throw 'No completed general scan. Previous report kept.'
}
$payload = [ordered]@{
    scanned_at    = (Get-Date -Format 'yyyy-MM-ddTHH:mm:ssK')
    total_catalog = $roster.Count
    owned_count   = $gens.Count
    by_tier       = $byTier
    by_role       = $byRole
    generals      = $gens
}

$outPath = Join-Path $dirs.OutDir 'owned_generals.json'
Write-Utf8NoBom -Path $outPath -Content (($payload | ConvertTo-Json -Depth 12) + "`n")
