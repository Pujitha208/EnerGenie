# Securely configure WATSONX_API_KEY and WATSONX_PROJECT_ID in .env without echoing secrets.
$ErrorActionPreference = "Stop"
$envPath = Join-Path (Split-Path -Parent $PSScriptRoot) ".env"

if (-not (Test-Path $envPath)) {
    $examplePath = Join-Path (Split-Path -Parent $PSScriptRoot) ".env.example"
    if (Test-Path $examplePath) {
        Copy-Item $examplePath $envPath
    } else {
        New-Item -ItemType File -Path $envPath -Force | Out-Null
    }
}

$secKey = Read-Host "Enter WATSONX_API_KEY (hidden)" -AsSecureString
$bstr = [Runtime.InteropServices.Marshal]::SecureStringToBSTR($secKey)
$apiKey = [Runtime.InteropServices.Marshal]::PtrToStringAuto($bstr)
[Runtime.InteropServices.Marshal]::ZeroFreeBSTR($bstr)

if ([string]::IsNullOrWhiteSpace($apiKey)) {
    Write-Error "WATSONX_API_KEY cannot be empty."
}

$projectId = Read-Host "Enter WATSONX_PROJECT_ID"
if ([string]::IsNullOrWhiteSpace($projectId)) {
    $apiKey = $null
    Write-Error "WATSONX_PROJECT_ID cannot be empty."
}

$lines = Get-Content $envPath -ErrorAction SilentlyContinue
if ($null -eq $lines) { $lines = @() }

$updated = @()
$hasKey = $false
$hasProj = $false

foreach ($line in $lines) {
    if ($line -match "^\s*WATSONX_API_KEY=") {
        $updated += "WATSONX_API_KEY=$apiKey"
        $hasKey = $true
    } elseif ($line -match "^\s*WATSONX_PROJECT_ID=") {
        $updated += "WATSONX_PROJECT_ID=$projectId"
        $hasProj = $true
    } else {
        $updated += $line
    }
}

if (-not $hasKey) { $updated += "WATSONX_API_KEY=$apiKey" }
if (-not $hasProj) { $updated += "WATSONX_PROJECT_ID=$projectId" }

Set-Content -Path $envPath -Value $updated -Encoding UTF8
$apiKey = $null
Write-Host "Successfully updated .env with WATSONX_API_KEY and WATSONX_PROJECT_ID (values not displayed)."
