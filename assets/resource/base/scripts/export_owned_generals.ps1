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
$rosterPath = @()
if ($dirs.ResDir) { $rosterPath += Join-Path $dirs.ResDir 'image\generals\roster.json' }
$rosterPath += @('resource\base\image\generals\roster.json', 'assets\resource\base\image\generals\roster.json')
$rp = $rosterPath | Where-Object { $_ -and (Test-Path -LiteralPath $_) } | Select-Object -First 1

$roster = if ($rp) { Get-Content -LiteralPath $rp -Raw -Encoding UTF8 | ConvertFrom-Json } else { @() }
$validIds = [System.Collections.Generic.HashSet[string]]::new()
foreach ($e in $roster) {
    if ($e.id) { [void]$validIds.Add([string]$e.id) }
}

$ids = [System.Collections.Generic.HashSet[string]]::new()
if (-not $logPath) {
    [Console]::Error.WriteLine('maafw.log not found')
    exit 1
}
$lines = Get-Content -LiteralPath $logPath -Encoding UTF8
$start = 0
for ($i = $lines.Count - 1; $i -ge 0; $i--) {
    $ln = $lines[$i]
    if ($ln -like '*PipelineTask node done*' -and $ln -notlike '*CommandAction*' -and $ln -like '*"name":"WC4_ScanGenAnchorRecruit"*') {
        $start = $i
        break
    }
}
for ($i = $start; $i -lt $lines.Count; $i++) {
    $ln = $lines[$i]
    if ($ln -notlike '*PipelineTask node done*') { continue }
    if ($ln -match '"name":"WC4_ScanGen_([a-z0-9_]+)"') {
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

$payload = [ordered]@{
    scanned_at    = (Get-Date -Format 'yyyy-MM-ddTHH:mm:ssK')
    total_catalog = $roster.Count
    owned_count   = $gens.Count
    by_tier       = $byTier
    by_role       = $byRole
    generals      = $gens
}

$outPath = Join-Path $dirs.OutDir 'owned_generals.json'
Write-Utf8NoBom -Path $outPath -Content (($payload | ConvertTo-Json -Depth 6) + "`n")
