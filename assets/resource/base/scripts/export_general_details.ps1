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
if (-not $logPath) {
    [Console]::Error.WriteLine('maafw.log not found')
    exit 1
}

# Load skill Chinese names from catalog.json
$skCatalogCandidates = @()
if ($dirs.ResDir) { $skCatalogCandidates += Join-Path $dirs.ResDir 'image\hq\skills\catalog.json' }
$skCatalogCandidates += @('resource\base\image\hq\skills\catalog.json', 'assets\resource\base\image\hq\skills\catalog.json')
$skPath = $skCatalogCandidates | Where-Object { $_ -and (Test-Path -LiteralPath $_) } | Select-Object -First 1
$skillMeta = @{}
if ($skPath) {
    $skArr = Get-Content -LiteralPath $skPath -Raw -Encoding UTF8 | ConvertFrom-Json
    foreach ($it in $skArr) {
        if ($it.id) {
            $skillMeta[[string]$it.id] = @{
                title_en = [string]$it.title_en
                name_cn  = [string]$it.name_cn
            }
        }
    }
}

$lines = Get-Content -LiteralPath $logPath -Encoding UTF8
$start = 0
for ($i = $lines.Count - 1; $i -ge 0; $i--) {
    $ln = $lines[$i]
    if ($ln -like '*PipelineTask node done*' -and $ln -notlike '*CommandAction*' -and $ln -like '*"name":"WC4_GD_Entry"*') {
        $start = $i
        break
    }
}

$detailsById = @{}
$cur = $null

function Flush-CurrentRecord {
    param($rec)
    if (-not $rec) { return }
    if (-not $rec.id) { return }
    $skillsList = @()
    foreach ($s in 1..5) {
        $slot = $rec.slots[$s]
        if ($slot -and $slot.present) {
            $meta = if ($slot.id -and $skillMeta.ContainsKey($slot.id)) { $skillMeta[$slot.id] } else { $null }
            $skillsList += [ordered]@{
                slot            = $s
                id              = $slot.id
                title_en        = if ($meta) { $meta.title_en } else { $null }
                name_cn         = if ($meta) { $meta.name_cn } else { '未知技能' }
                level           = $slot.level
                is_customizable = [bool]$slot.custom
                medal_boosted   = [bool]$slot.boost
                upgradeable     = [bool]$slot.upg
            }
        }
    }
    $detailsById[[string]$rec.id] = [ordered]@{
        stars  = $rec.stars
        skills = $skillsList
    }
}

for ($i = $start; $i -lt $lines.Count; $i++) {
    $ln = $lines[$i]
    if ($ln -notlike '*PipelineTask node done*' -or $ln -like '*CommandAction*') { continue }
    if ($ln -notmatch '"name":"(WC4_GD_[A-Za-z0-9_]+)"') { continue }
    $node = $Matches[1]

    if ($node -eq 'WC4_GD_Start') {
        Flush-CurrentRecord $cur
        $slotsMap = @{}
        foreach ($s in 1..5) {
            $slotsMap[$s] = @{ present = $false; id = $null; level = $null; custom = $false; boost = $false; upg = $false }
        }
        $cur = @{
            id    = $null
            stars = [ordered]@{
                infantry  = @{ current = 0 }
                armor     = @{ current = 0 }
                artillery = @{ current = 0 }
                navy      = @{ current = 0 }
                air       = @{ current = 0 }
                marching  = @{ current = 0 }
            }
            slots = $slotsMap
        }
        continue
    }
    if ($node -eq 'WC4_GD_Done') {
        Flush-CurrentRecord $cur
        $cur = $null
        continue
    }
    if (-not $cur) { continue }

    if ($node -match '^WC4_GD_Face(?:T[1-3])?_([a-z0-9_]+)$') {
        $cur.id = $Matches[1]
    } elseif ($node -match '^WC4_GD_Star_(infantry|armor|artillery|navy|air|marching)_([1-6])$') {
        $br = $Matches[1]
        $lv = [int]$Matches[2]
        if ($lv -gt $cur.stars[$br].current) {
            $cur.stars[$br].current = $lv
        }
    } elseif ($node -match '^WC4_GD_S([1-5])_Present$') {
        $cur.slots[[int]$Matches[1]].present = $true
    } elseif ($node -match '^WC4_GD_S([1-5])_Custom$') {
        $cur.slots[[int]$Matches[1]].custom = $true
    } elseif ($node -match '^WC4_GD_S([1-5])_Boost$') {
        $cur.slots[[int]$Matches[1]].boost = $true
    } elseif ($node -match '^WC4_GD_S([1-5])_Upg$') {
        $cur.slots[[int]$Matches[1]].upg = $true
    } elseif ($node -match '^WC4_GD_S([1-5])_Lv_([1-5])$') {
        $cur.slots[[int]$Matches[1]].level = [int]$Matches[2]
    } elseif ($node -match '^WC4_GD_S([1-5])_Sk[RB]_([a-z0-9_]+)$') {
        $cur.slots[[int]$Matches[1]].id = $Matches[2]
    }
}
Flush-CurrentRecord $cur

$ownedPath = Join-Path $dirs.OutDir 'owned_generals.json'
if (-not (Test-Path -LiteralPath $ownedPath)) {
    Write-Output "owned_generals.json not found at $ownedPath; skipped merge."
    exit 0
}
$payload = Get-Content -LiteralPath $ownedPath -Raw -Encoding UTF8 | ConvertFrom-Json
$merged = 0
foreach ($g in $payload.generals) {
    $gid = [string]$g.id
    if ($detailsById.ContainsKey($gid)) {
        $det = $detailsById[$gid]
        if ($g.PSObject.Properties['actual_stars']) {
            $g.actual_stars = $det.stars
        } else {
            $g | Add-Member -NotePropertyName 'actual_stars' -NotePropertyValue $det.stars
        }
        if ($g.PSObject.Properties['actual_skills']) {
            $g.actual_skills = $det.skills
        } else {
            $g | Add-Member -NotePropertyName 'actual_skills' -NotePropertyValue $det.skills
        }
        $merged++
    }
}
$nowIso = (Get-Date).ToString('yyyy-MM-ddTHH:mm:sszzz')
if ($payload.PSObject.Properties['actual_details_scanned_at']) {
    $payload.actual_details_scanned_at = $nowIso
} else {
    $payload | Add-Member -NotePropertyName 'actual_details_scanned_at' -NotePropertyValue $nowIso
}
if ($payload.PSObject.Properties['actual_details_count']) {
    $payload.actual_details_count = $merged
} else {
    $payload | Add-Member -NotePropertyName 'actual_details_count' -NotePropertyValue $merged
}

Write-Utf8NoBom -Path $ownedPath -Content (($payload | ConvertTo-Json -Depth 12) + "`n")
Write-Output "Merged actual stars & skills for $merged general(s) into $ownedPath"
