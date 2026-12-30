#requires -Version 5.1
<#
.SYNOPSIS
Inspect Authenticode signatures, version resources and SHA-256 of release files.

.DESCRIPTION
Without -RequireSigned this is a report.  With -RequireSigned it exits 2 if any
executable is unsigned/invalid; use that as a release gate.  It does NOT scan
with antivirus engines and cannot prove that 360 or SmartScreen will not warn.

.EXAMPLE
.\tools\check_release_security.ps1 -Path 'build\batch_dist\星巡者·星枢\星巡者·星枢.exe'

.EXAMPLE
.\tools\check_release_security.ps1 -RequireSigned -Path 'build\batch_dist\星巡者·星枢','installer\dist_setup\星巡者·星枢安装向导'
#>
[CmdletBinding()]
param(
    [Parameter(Mandatory = $true)][string[]]$Path,
    [switch]$RequireSigned,
    [switch]$Json
)

$ErrorActionPreference = 'Stop'
$files = @()
foreach ($p in $Path) {
    if (Test-Path -LiteralPath $p -PathType Container) {
        $files += Get-ChildItem -LiteralPath $p -Recurse -File |
            Where-Object { $_.Extension -eq '.exe' -or $_.Name -match 'installer-win64\.zip$|SHA256SUMS.*\.txt$|update-manifest\.json$' }
    } elseif (Test-Path -LiteralPath $p -PathType Leaf) {
        $files += Get-Item -LiteralPath $p
    } else {
        throw "Path not found: $p"
    }
}
$files = @($files | Sort-Object FullName -Unique)
if ($files.Count -eq 0) { throw 'No files selected.' }

$rows = foreach ($f in $files) {
    $sig = if ($f.Extension -eq '.exe') { Get-AuthenticodeSignature -LiteralPath $f.FullName } else { $null }
    [pscustomobject]@{
        Name = $f.Name
        FullName = $f.FullName
        Size = $f.Length
        SHA256 = (Get-FileHash -LiteralPath $f.FullName -Algorithm SHA256).Hash.ToLowerInvariant()
        Authenticode = if ($sig) { [string]$sig.Status } else { 'n/a (not an exe)' }
        Signer = if ($sig -and $sig.SignerCertificate) { $sig.SignerCertificate.Subject } else { '' }
        FileVersion = if ($f.Extension -eq '.exe') { $f.VersionInfo.FileVersion } else { '' }
        ProductVersion = if ($f.Extension -eq '.exe') { $f.VersionInfo.ProductVersion } else { '' }
        CompanyName = if ($f.Extension -eq '.exe') { $f.VersionInfo.CompanyName } else { '' }
    }
}

if ($Json) {
    $rows | ConvertTo-Json -Depth 4
} else {
    $rows | Format-List Name, Size, Authenticode, Signer, FileVersion, ProductVersion, CompanyName, SHA256
}

$exes = @($rows | Where-Object { $_.Authenticode -ne 'n/a (not an exe)' })
$invalid = @($exes | Where-Object { $_.Authenticode -ne 'Valid' })
if ($RequireSigned -and $invalid.Count -gt 0) {
    Write-Warning ("UNSIGNED_OR_INVALID=" + ($invalid.Name -join ', '))
    exit 2
}
Write-Output ("SECURITY_REPORT files={0} exes={1} invalid_or_unsigned={2}" -f $rows.Count, $exes.Count, $invalid.Count)
