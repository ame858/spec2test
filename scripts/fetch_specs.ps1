param(
  [string]$OutputDir = "_scratch/spec"
)

$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $PSScriptRoot
Set-Location $Root
New-Item -ItemType Directory -Force -Path $OutputDir | Out-Null

function Get-VerifiedSpec {
  param([string]$Url, [string]$Target, [string]$ExpectedSha256)
  if (-not (Test-Path -LiteralPath $Target)) {
    Write-Host "[download] $(Split-Path -Leaf $Target)"
    Invoke-WebRequest -Uri $Url -OutFile $Target -UserAgent "Mozilla/5.0"
  }
  $Actual = (Get-FileHash -Algorithm SHA256 -LiteralPath $Target).Hash.ToUpperInvariant()
  if ($Actual -ne $ExpectedSha256) {
    throw "SHA256 mismatch: $Target"
  }
  Write-Host "[ok] $(Split-Path -Leaf $Target) SHA256=$Actual"
}

Get-VerifiedSpec `
  -Url "https://www.etsi.org/deliver/etsi_ts/138500_138599/13852301/19.06.00_60/ts_13852301v190600p.pdf" `
  -Target (Join-Path $OutputDir "v19.pdf") `
  -ExpectedSha256 "A9EECE54BE6ADE9EE5EA94D8AFA98CA2FABA8633109CC59016360C80825B798E"

Get-VerifiedSpec `
  -Url "https://www.etsi.org/deliver/etsi_ts/138300_138399/138331/19.04.00_60/ts_138331v190400p.pdf" `
  -Target (Join-Path $OutputDir "t38331.pdf") `
  -ExpectedSha256 "D44A0CBAB5035B66BFB3395EE1982CE7247742B86E312FF1E92AC0C1A2BDBB1F"
