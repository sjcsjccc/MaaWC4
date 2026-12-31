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

$rosterCandidates = @()
$catCandidates = @()
if ($dirs.ResDir) {
    $rosterCandidates += Join-PathSegments @($dirs.ResDir, 'image', 'generals', 'roster.json')
    $catCandidates += Join-PathSegments @($dirs.ResDir, 'image', 'elite', 'catalog.json')
}
$rosterCandidates += @(
    (Join-PathSegments @('resource', 'base', 'image', 'generals', 'roster.json')),
    (Join-PathSegments @('assets', 'resource', 'base', 'image', 'generals', 'roster.json'))
)
$catCandidates += @(
    (Join-PathSegments @('resource', 'base', 'image', 'elite', 'catalog.json')),
    (Join-PathSegments @('assets', 'resource', 'base', 'image', 'elite', 'catalog.json'))
)

$rp = $rosterCandidates | Where-Object { $_ -and (Test-Path -LiteralPath $_) } | Select-Object -First 1
$cp = $catCandidates | Where-Object { $_ -and (Test-Path -LiteralPath $_) } | Select-Object -First 1

$roster = if ($rp) { @(Get-Content -LiteralPath $rp -Raw -Encoding UTF8 | ConvertFrom-Json) } else { @() }
$cat = if ($cp) { @(Get-Content -LiteralPath $cp -Raw -Encoding UTF8 | ConvertFrom-Json) } else { @() }
$skillMeta = Load-SkillMeta -ResDir $dirs.ResDir

$validGenIds = [System.Collections.Generic.HashSet[string]]::new()
foreach ($e in $roster) {
    if ($e.id) { [void]$validGenIds.Add([string]$e.id) }
}
$validEliteIds = [System.Collections.Generic.HashSet[string]]::new()
foreach ($e in $cat) {
    if ($e.id) { [void]$validEliteIds.Add([string]$e.id) }
}

$doneLines = Read-DoneLinesSinceMarker -LogPath $logPath -MarkerName 'WC4_ScanBoxStartMarker'
$detailsById = Parse-GeneralDetailsFromLines -DoneLines $doneLines -SkillMeta $skillMeta

$gIds = [System.Collections.Generic.HashSet[string]]::new()
$eLevels = @{}
$d1 = $null
$d2 = $null

foreach ($ln in $doneLines) {
    if ($ln -notlike '*PipelineTask node done*' -or $ln -like '*CommandAction*') { continue }
    if ($null -eq $d1 -and $ln -cmatch '"name":"WC4_ScanBoxHqD1_([1-9])"') {
        $d1 = [int]$Matches[1]
        continue
    }
    if ($null -ne $d1 -and $null -eq $d2 -and $ln -cmatch '"name":"WC4_ScanBoxHqD2_([0-9])"') {
        $d2 = [int]$Matches[1]
        continue
    }
    if ($ln -cmatch '"name":"WC4_ScanGen_([a-z0-9_]+)"') {
        $gid = $Matches[1]
        if ($validGenIds.Count -eq 0 -or $validGenIds.Contains($gid)) {
            [void]$gIds.Add($gid)
        }
        continue
    }
    if ($ln -cmatch '"name":"WC4_ScanElite_([a-z0-9_]+)_Lv([1-9]|1[0-2]|Unknown)"') {
        $u = $Matches[1]
        if ($validEliteIds.Count -gt 0 -and -not $validEliteIds.Contains($u)) { continue }
        $lv = if ($Matches[2] -eq 'Unknown') { -1 } else { [int]$Matches[2] }
        if (-not $eLevels.ContainsKey($u) -or $lv -gt $eLevels[$u]) {
            $eLevels[$u] = $lv
        }
    }
}

$hqLv = if ($null -ne $d1) {
    if ($null -ne $d2) { $d1 * 10 + $d2 } else { $d1 }
} else {
    $null
}

$byTier = [ordered]@{ gold = @(); silver = @(); bronze = @() }
$byRole = [ordered]@{ tank = @(); artillery = @(); infantry = @(); navy = @(); air = @() }
$gens = @()
$mergedDetails = 0
foreach ($e in $roster) {
    $eid = [string]$e.id
    if ($gIds.Contains($eid)) {
        if ($byTier.Contains([string]$e.tier)) { $byTier[[string]$e.tier] += $e.name }
        if ($byRole.Contains([string]$e.default_role)) { $byRole[[string]$e.default_role] += $e.name }
        $gEntry = [ordered]@{
            id           = $e.id
            name         = $e.name
            tier         = $e.tier
            default_role = $e.default_role
            template     = $e.template
        }
        if ($detailsById.ContainsKey($eid)) {
            $det = $detailsById[$eid]
            $gEntry['actual_stars'] = $det.stars
            $gEntry['actual_skills'] = $det.skills
            $mergedDetails++
        }
        $gens += $gEntry
    }
}

$byCat = [ordered]@{ infantry = @(); armor = @(); artillery = @(); navy = @(); air = @() }
$unlocked = @()
$allUnits = @()
foreach ($e in $cat) {
    $eid = [string]$e.id
    $isU = $eLevels.ContainsKey($eid)
    $lv = if ($isU) { $eLevels[$eid] } else { 0 }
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

if ($null -eq $hqLv -and $gens.Count -eq 0 -and $unlocked.Count -eq 0) {
    throw 'No valid Box data. Previous reports kept.'
}
$ts = Get-Date -Format 'yyyy-MM-ddTHH:mm:ssK'
$payload = [ordered]@{
    schema_version = 1
    game           = 'World Conqueror 4'
    scanned_at     = $ts
    account        = [ordered]@{
        hq_level  = $hqLv
        resources = [ordered]@{}
    }
    summary        = [ordered]@{
        hq_level                   = $hqLv
        owned_generals             = $gens.Count
        total_generals_catalog     = $roster.Count
        unlocked_elite_forces      = $unlocked.Count
        total_elite_forces_catalog = $cat.Count
    }
    generals       = [ordered]@{
        total_catalog = $roster.Count
        owned_count   = $gens.Count
        by_tier       = $byTier
        by_role       = $byRole
        list          = $gens
    }
    elite_forces   = [ordered]@{
        total_catalog  = $cat.Count
        unlocked_count = $unlocked.Count
        locked_count   = ($cat.Count - $unlocked.Count)
        by_category    = $byCat
        unlocked_units = $unlocked
        units          = $allUnits
    }
}
if ($mergedDetails -gt 0) {
    $payload['actual_details_scanned_at'] = $ts
    $payload['actual_details_count'] = $mergedDetails
}

$jsonContent = ($payload | ConvertTo-Json -Depth 12) + "`n"

$hqText = if ($null -ne $hqLv) { 'Lv.' + $hqLv } else { '未知' }
$roleMap = [ordered]@{ tank = '坦克'; artillery = '火炮'; infantry = '步兵'; navy = '海军'; air = '空军' }
$tierMap = [ordered]@{ gold = '金将'; silver = '银将'; bronze = '铜将' }
$catMap = [ordered]@{ infantry = '步兵'; armor = '装甲'; artillery = '火炮'; navy = '舰船'; air = '空军' }

$md = @(
    '# 《世界征服者4》账号 Box 总览',
    '',
    ('- **扫描时间**: `' + $ts + '`'),
    ('- **指挥官等级**: ' + $hqText),
    ('- **已有将领**: ' + $gens.Count + ' / ' + $roster.Count),
    ('- **已解锁精英部队**: ' + $unlocked.Count + ' / ' + $cat.Count),
    '',
    '## 一、已有将领（按兵种）',
    ''
)
foreach ($rk in $roleMap.Keys) {
    $arr = $byRole[$rk]
    $j = if ($arr.Count -gt 0) { $arr -join '、' } else { '无' }
    $md += ('- **' + $roleMap[$rk] + ' (' + $arr.Count + ')**: ' + $j)
}
$md += @('', '### 按品级分布', '')
foreach ($tk in $tierMap.Keys) {
    $arr = $byTier[$tk]
    $j = if ($arr.Count -gt 0) { $arr -join '、' } else { '无' }
    $md += ('- **' + $tierMap[$tk] + ' (' + $arr.Count + ')**: ' + $j)
}
$md += @('', '## 二、已解锁精英部队（按兵种与等级）', '')
foreach ($ck in $catMap.Keys) {
    $arr = $byCat[$ck]
    $j = if ($arr.Count -gt 0) {
        ($arr | ForEach-Object { $_.name + ' Lv.' + $(if ($_.level -gt 0) { $_.level } else { '?' }) }) -join '、'
    } else {
        '无'
    }
    $md += ('- **' + $catMap[$ck] + ' (' + $arr.Count + ')**: ' + $j)
}

if ($mergedDetails -gt 0) {
    $md += @(
        '',
        '### 将领星级与技能明细（含实机扫描）',
        '',
        '| 将领 | 品级 | 兵种 | 星级（步/装/炮/海/空/行） | 技能 |',
        '| --- | --- | --- | --- | --- |'
    )
    foreach ($g in $gens) {
        if (-not $g.Contains('actual_stars')) { continue }
        $st = $g['actual_stars']
        $starStr = "$($st['infantry'].current)/$($st['armor'].current)/$($st['artillery'].current)/$($st['navy'].current)/$($st['air'].current)/$($st['marching'].current)"
        $skParts = @()
        foreach ($sk in @($g['actual_skills'])) {
            $label = if ($sk['name_cn']) { $sk['name_cn'] } elseif ($sk['title_en']) { $sk['title_en'] } else { '未知技能' }
            $lv = $sk['level']
            $tags = @()
            if ($sk['is_customizable']) { $tags += '红' }
            if ($sk['medal_boosted']) { $tags += '加成' }
            if ($lv -eq 5 -and -not $sk['upgradeable']) { $tags += '满级' }
            $tagStr = if ($tags.Count -gt 0) { '(' + ($tags -join '/') + ')' } else { '' }
            $lvStr = if ($lv) { " Lv.$lv" } else { '' }
            $skParts += ($label + $lvStr + $tagStr)
        }
        $skFmt = if ($skParts.Count -gt 0) { $skParts -join '、' } else { '-' }
        $tierLabel = if ($tierMap.Contains([string]$g['tier'])) { $tierMap[[string]$g['tier']] } else { [string]$g['tier'] }
        $roleLabel = if ($roleMap.Contains([string]$g['default_role'])) { $roleMap[[string]$g['default_role']] } else { [string]$g['default_role'] }
        $md += "| $($g['name']) | $tierLabel | $roleLabel | $starStr | $skFmt |"
    }
}

$jsonOut = Join-Path $dirs.OutDir 'account_box.json'
$mdOut = Join-Path $dirs.OutDir 'account_box.md'
Write-Utf8NoBomPair -FirstPath $jsonOut -FirstContent $jsonContent -SecondPath $mdOut -SecondContent (($md -join "`n") + "`n")
