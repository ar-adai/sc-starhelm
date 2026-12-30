#requires -Version 5.1
<#
.SYNOPSIS
Sign StarHelm release executables with an Authenticode code-signing certificate.

.DESCRIPTION
Signs each *.exe found in -Path (files or directories recursively), adds an RFC
3161 timestamp and verifies the result.  Use a trusted code-signing certificate
(OV or EV).  A self-signed certificate only proves local integrity; it does NOT
remove SmartScreen or Chinese security-software warnings for other players.

.EXAMPLE
.\tools\sign_release.ps1 -Path 'build\batch_dist\星寻者·星枢' -PfxPath 'C:\secure\starhelm.pfx'

.EXAMPLE
.\tools\sign_release.ps1 -Thumbprint 'ABC...' -Path 'build\batch_dist\星寻者·星枢\星寻者·星枢.exe','installer\dist_setup\星寻者·星枢安装向导\星寻者·星枢安装向导.exe'
#>
[CmdletBinding()]
param(
    [Parameter(Mandatory = $true)][string[]]$Path,
    [string]$PfxPath = '',
    [securestring]$PfxPassword,
    [string]$Thumbprint = '',
    [string]$TimestampUrl = 'http://timestamp.digicert.com'
)

$ErrorActionPreference = 'Stop'
$files = @()
foreach ($p in $Path) {
    if (Test-Path -LiteralPath $p -PathType Container) {
        $files += Get-ChildItem -LiteralPath $p -Recurse -File -Filter '*.exe'
    } elsif (Test-Path -LiteralPath $p -PathType Leaf) {
        $files += Get-Item -LiteralPath $p
    } else {
        throw "Path not found: $p"
    }
}
$files = @($files | Sort-Object FullName -Unique)
if ($files.Count -eq 0) { throw 'No executable files selected.' }

if ($PfxPath) {
    if (-not $PfxPassword) { $PfxPassword = Read-Host 'PFX password' -AsSecureString }
    $imported = Import-PfxCertificate -FilePath $PfxPath -CertStoreLocation 'Cert:\CurrentUser\My' -Password $PfxPassword
    $Thumbprint = $imported.Thumbprint
}
if (-not $Thumbprint) {
    throw 'Provide -PfxPath or -Thumbprint for a code-signing certificate.'
}
$cert = Get-ChildItem -Path "Cert:\CurrentUser\My\$Thumbprint" -ErrorAction SilentlyContinue |
    Select-Object -First 1
if (-not $cert) {
    $cert = Get-ChildItem -Path "Cert:\LocalMachine\My\$Thumbprint" -ErrorAction SilentlyContinue |
        Select-Object -First 1
}
if (-not $cert) { throw "Code-signing certificate not found: $Thumbprint" }
if (-not $cert.HasPrivateKey) { throw 'The selected certificate has no private key.' }
if ($cert.NotAfter -lt (Get-Date)) { throw 'The selected code-signing certificate has expired.' }

$failed = 0
foreach ($f in $files) {
    $sig = Set-AuthenticodeSignature -FilePath $f.FullName -Certificate $cert `
        -TimestampServer $TimestampUrl -HashAlgorithm SHA256
    $status = [string]$sig.Status
    Write-Output ("{0}  status={1}  signer={2}" -f $f.FullName, $status, $sig.SignerCertificate.Subject)
    if ($status -ne 'Valid') {
        Write-Warning ("Signature verification did not return Valid for {0}: {1}" -f $f.Name, $sig.StatusMessage)
        $failed += 1
    }
}
if ($failed -gt 0) { exit 2 }
Write-Output "SIGNED_OK files=$($files.Count) thumbprint=$Thumbprint"
