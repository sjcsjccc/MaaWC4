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

$skillMeta = Load-SkillMeta -ResDir $dirs.ResDir
$doneLines = Read-DoneLinesSinceMarker -LogPath $logPath -MarkerName 'WC4_GD_Entry'
$detailsById = Parse-GeneralDetailsFromLines -DoneLines $doneLines -SkillMeta $skillMeta

$ownedPath = Join-Path $dirs.OutDir 'owned_generals.json'
if (-not (Test-Path -LiteralPath $ownedPath)) {
    throw "owned_generals.json not found at $ownedPath"
}
$payload = Get-Content -LiteralPath $ownedPath -Raw -Encoding UTF8 | ConvertFrom-Json
$merged = 0
foreach ($g in @($payload.generals)) {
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
if ($merged -eq 0) { throw 'No matching details. Previous report kept.' }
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
