# Shared PowerShell 5.1 / 7 helpers for MaaWC4 log-based JSON & Markdown exporters.

function Resolve-MaaDirs {
    param([string]$InputResDir)
    $sep = [System.IO.Path]::DirectorySeparatorChar
    $resolvedRes = if ($InputResDir) { ($InputResDir -replace '[/\\]', $sep).TrimEnd($sep) } else { '' }
    if (-not $resolvedRes) {
        if ($PSScriptRoot) {
            $resolvedRes = Split-Path -Path $PSScriptRoot -Parent
        }
    }
    $outDir = $null
    if ($resolvedRes) {
        if (-not [System.IO.Path]::IsPathRooted($resolvedRes)) {
            $resolvedRes = [System.IO.Path]::GetFullPath((Join-Path (Get-Location).Path $resolvedRes))
        }
        $resRoot = Split-Path -Path $resolvedRes -Parent
        if ($resRoot) {
            $baseRes = Join-Path $resRoot 'base'
            if (Test-Path -LiteralPath $baseRes) {
                $resolvedRes = $baseRes
            }
            $parent = Split-Path -Path $resRoot -Parent
            if ($parent) {
                if ((Split-Path -Path $parent -Leaf) -eq 'assets') {
                    $outDir = Split-Path -Path $parent -Parent
                } else {
                    $outDir = $parent
                }
            }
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

function Join-PathSegments {
    param([string[]]$Parts)
    return [System.IO.Path]::Combine($Parts)
}

function Find-MaafwLog {
    param([string]$OutDir)
    $candidates = @(
        (Join-PathSegments @($OutDir, 'debug', 'maafw.log')),
        (Join-PathSegments @($OutDir, 'debug', 'debug', 'maafw.log')),
        (Join-PathSegments @($OutDir, 'gui', 'debug', 'maafw.log')),
        (Join-PathSegments @('debug', 'maafw.log')),
        (Join-PathSegments @('debug', 'debug', 'maafw.log')),
        (Join-PathSegments @('..', 'debug', 'maafw.log'))
    )
    return $candidates |
        Where-Object { $_ -and (Test-Path -LiteralPath $_) } |
        ForEach-Object { Get-Item -LiteralPath $_ } |
        Sort-Object LastWriteTime -Descending |
        Select-Object -First 1 -ExpandProperty FullName
}

function Write-Utf8NoBom {
    param([string]$Path, [string]$Content)
    $parent = Split-Path -Path $Path -Parent
    if ($parent -and -not (Test-Path -LiteralPath $parent)) {
        [void](New-Item -ItemType Directory -Path $parent -Force)
    }
    $enc = New-Object System.Text.UTF8Encoding($false)
    $tmp = "$Path.$PID.tmp"
    try {
        [System.IO.File]::WriteAllText($tmp, $Content, $enc)
        Move-Item -LiteralPath $tmp -Destination $Path -Force
    } catch {
        if (Test-Path -LiteralPath $tmp) {
            Remove-Item -LiteralPath $tmp -Force -ErrorAction SilentlyContinue
        }
        throw
    }
}

function Write-Utf8NoBomPair {
    param(
        [string]$FirstPath,
        [string]$FirstContent,
        [string]$SecondPath,
        [string]$SecondContent
    )
    foreach ($p in @($FirstPath, $SecondPath)) {
        if (Test-Path -LiteralPath $p -PathType Container) {
            throw "Output target is a directory: $p"
        }
        $parent = Split-Path -Path $p -Parent
        if ($parent -and -not (Test-Path -LiteralPath $parent)) {
            [void](New-Item -ItemType Directory -Path $parent -Force)
        }
    }
    $enc = New-Object System.Text.UTF8Encoding($false)
    $tmp1 = "$FirstPath.$PID.tmp"
    $tmp2 = "$SecondPath.$PID.tmp"
    $bak1 = "$FirstPath.$PID.bak"
    $hadFirst = $false
    $replacedFirst = $false
    try {
        [System.IO.File]::WriteAllText($tmp1, $FirstContent, $enc)
        [System.IO.File]::WriteAllText($tmp2, $SecondContent, $enc)
        if (Test-Path -LiteralPath $FirstPath -PathType Leaf) {
            Move-Item -LiteralPath $FirstPath -Destination $bak1 -Force
            $hadFirst = $true
        }
        Move-Item -LiteralPath $tmp1 -Destination $FirstPath -Force
        $replacedFirst = $true
        Move-Item -LiteralPath $tmp2 -Destination $SecondPath -Force
        if ($hadFirst -and (Test-Path -LiteralPath $bak1)) {
            Remove-Item -LiteralPath $bak1 -Force -ErrorAction SilentlyContinue
        }
    } catch {
        foreach ($tmp in @($tmp1, $tmp2)) {
            if (Test-Path -LiteralPath $tmp) {
                Remove-Item -LiteralPath $tmp -Force -ErrorAction SilentlyContinue
            }
        }
        if ($hadFirst -and (Test-Path -LiteralPath $bak1)) {
            try {
                Move-Item -LiteralPath $bak1 -Destination $FirstPath -Force
            } catch {
                [Console]::Error.WriteLine("WARNING: partial write rollback failed for $FirstPath")
            }
        } elseif ($replacedFirst -and (Test-Path -LiteralPath $FirstPath)) {
            Remove-Item -LiteralPath $FirstPath -Force -ErrorAction SilentlyContinue
        }
        throw
    }
}

function Read-DoneLinesSinceMarker {
    param(
        [string]$LogPath,
        [string]$MarkerName
    )
    $enc = [System.Text.Encoding]::UTF8
    $startLine = -1
    $inBox = $false
    $phase = 0
    $phases = @{ WC4_ScanGenAnchorRecruit = 1; WC4_GD_Entry = 2; WC4_ScanEliteAnchor = 3 }

    # Pass 1: streaming scan (FileShare.ReadWrite so active maafw.log locks never fail)
    $fs = [System.IO.FileStream]::new(
        $LogPath,
        [System.IO.FileMode]::Open,
        [System.IO.FileAccess]::Read,
        [System.IO.FileShare]::ReadWrite
    )
    try {
        $sr = [System.IO.StreamReader]::new($fs, $enc, $true)
        try {
            $idx = 0
            while ($null -ne ($ln = $sr.ReadLine())) {
                if ($ln.Contains('PipelineTask node done') -and -not $ln.Contains('CommandAction') -and
                    $ln -cmatch '"name":"(WC4_[^"]+)"') {
                    $node = $Matches[1]
                    # Task entry nodes and out-of-order phases supersede even an unfinished Box.
                    if ($node -in @('WC4_ScanAccountBox','WC4_ScanOwnedGenerals','WC4_ScanEliteForces','WC4_ScanBoxStartMarker')) {
                        $inBox = $node -eq 'WC4_ScanBoxStartMarker'
                        $phase = 0
                        $startLine = -1
                    } elseif ($node -eq 'WC4_ScanBoxFinish') {
                        $inBox = $false
                        $phase = 0
                    } elseif ($node -eq 'WC4_ScanGenDetailsSkipped') {
                        $phase = if ($inBox) { 2 } else { 0 }
                    } elseif ($phases.ContainsKey($node)) {
                        $nextPhase = $phases[$node]
                        if (-not ($inBox -and $nextPhase -gt $phase) -and -not ($phase -eq 1 -and $nextPhase -eq 2)) {
                            $startLine = -1
                            $inBox = $false
                        }
                        $phase = $nextPhase
                    } elseif ($phase -eq 0 -and $node -cmatch '^WC4_ScanGen_([a-z0-9_]+)$') {
                        $phase = 1
                    } elseif ($node -cmatch '^WC4_ScanElite_([a-z0-9_]+)_Lv([1-9]|1[0-2]|Unknown)$') {
                        $phase = 3
                    }
                    if ($node -eq $MarkerName) { $startLine = $idx }
                }
                $idx++
            }
        } finally {
            $sr.Dispose()
        }
    } finally {
        $fs.Dispose()
    }

    if ($startLine -lt 0) { throw "No $MarkerName in the latest scan. Previous reports kept." }
    $endLine = $idx
    # Only read the range seen in pass 1, even if another task has since started.
    $result = [System.Collections.Generic.List[string]]::new()
    $fs2 = [System.IO.FileStream]::new(
        $LogPath,
        [System.IO.FileMode]::Open,
        [System.IO.FileAccess]::Read,
        [System.IO.FileShare]::ReadWrite
    )
    try {
        $sr2 = [System.IO.StreamReader]::new($fs2, $enc, $true)
        try {
            $idx = 0
            while ($idx -lt $endLine -and $null -ne ($ln = $sr2.ReadLine())) {
                if ($idx -ge $startLine -and $ln.Contains('PipelineTask node done') -and -not $ln.Contains('CommandAction')) {
                    $result.Add($ln)
                }
                $idx++
            }
        } finally {
            $sr2.Dispose()
        }
    } finally {
        $fs2.Dispose()
    }

    return ,$result
}

function Load-SkillMeta {
    param([string]$ResDir)
    $candidates = @()
    if ($ResDir) { $candidates += Join-PathSegments @($ResDir, 'image', 'hq', 'skills', 'catalog.json') }
    $candidates += @(
        (Join-PathSegments @('resource', 'base', 'image', 'hq', 'skills', 'catalog.json')),
        (Join-PathSegments @('assets', 'resource', 'base', 'image', 'hq', 'skills', 'catalog.json'))
    )
    $skPath = $candidates | Where-Object { $_ -and (Test-Path -LiteralPath $_) } | Select-Object -First 1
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
    return $skillMeta
}

function Parse-GeneralDetailsFromLines {
    param(
        [System.Collections.Generic.List[string]]$DoneLines,
        [hashtable]$SkillMeta
    )
    $detailsById = @{}
    $cur = $null

    function Flush-GDRecord {
        param($rec)
        if (-not $rec -or -not $rec.id) { return }
        $skillsList = @()
        foreach ($s in 1..5) {
            $slot = $rec.slots[$s]
            if ($slot -and $slot.present) {
                $meta = if ($slot.id -and $SkillMeta.ContainsKey($slot.id)) { $SkillMeta[$slot.id] } else { $null }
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

    foreach ($ln in $DoneLines) {
        if ($ln -notlike '*PipelineTask node done*' -or $ln -like '*CommandAction*') { continue }
        if ($ln -cnotmatch '"name":"(WC4_GD_[A-Za-z0-9_]+)"') { continue }
        $node = $Matches[1]

        if ($node -ceq 'WC4_GD_Start') {
            Flush-GDRecord $cur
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
        if ($node -ceq 'WC4_GD_Done') {
            Flush-GDRecord $cur
            $cur = $null
            continue
        }
        if (-not $cur) { continue }

        if ($node -cmatch '^WC4_GD_Face(?:T[1-3])?_([a-z0-9_]+)$') {
            $cur.id = $Matches[1]
        } elseif ($node -cmatch '^WC4_GD_Star_(infantry|armor|artillery|navy|air|marching)_([1-6])$') {
            $br = $Matches[1]
            $lv = [int]$Matches[2]
            if ($lv -gt $cur.stars[$br].current) {
                $cur.stars[$br].current = $lv
            }
        } elseif ($node -cmatch '^WC4_GD_S([1-5])_Present$') {
            $cur.slots[[int]$Matches[1]].present = $true
        } elseif ($node -cmatch '^WC4_GD_S([1-5])_Custom$') {
            $cur.slots[[int]$Matches[1]].custom = $true
        } elseif ($node -cmatch '^WC4_GD_S([1-5])_Boost$') {
            $cur.slots[[int]$Matches[1]].boost = $true
        } elseif ($node -cmatch '^WC4_GD_S([1-5])_Upg$') {
            $cur.slots[[int]$Matches[1]].upg = $true
        } elseif ($node -cmatch '^WC4_GD_S([1-5])_Lv_([1-5])$') {
            $cur.slots[[int]$Matches[1]].level = [int]$Matches[2]
        } elseif ($node -cmatch '^WC4_GD_S([1-5])_Sk[RB]_([a-z0-9_]+)$') {
            $cur.slots[[int]$Matches[1]].id = $Matches[2]
        }
    }
    Flush-GDRecord $cur
    return $detailsById
}
