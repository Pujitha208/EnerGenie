# Securely configure GEMINI_API_KEY in .env without echoing or logging secrets.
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

if ($PSVersionTable.PSVersion -ge [version]"7.1.0") {
    $apiKey = (Read-Host "Enter GEMINI_API_KEY (masked)" -MaskInput).Trim()
} else {
    Add-Type -AssemblyName System.Windows.Forms
    Add-Type -AssemblyName System.Drawing
    $form = New-Object System.Windows.Forms.Form
    $form.Text = "EnerGenie - Configure GEMINI_API_KEY"
    $form.Size = New-Object System.Drawing.Size(420, 150)
    $form.StartPosition = "CenterScreen"
    $form.TopMost = $true

    $label = New-Object System.Windows.Forms.Label
    $label.Location = New-Object System.Drawing.Point(15, 15)
    $label.Size = New-Object System.Drawing.Size(380, 20)
    $label.Text = "Paste GEMINI_API_KEY (masked):"
    $form.Controls.Add($label)

    $tb = New-Object System.Windows.Forms.TextBox
    $tb.Location = New-Object System.Drawing.Point(15, 40)
    $tb.Size = New-Object System.Drawing.Size(375, 25)
    $tb.UseSystemPasswordChar = $true
    $form.Controls.Add($tb)

    $ok = New-Object System.Windows.Forms.Button
    $ok.Location = New-Object System.Drawing.Point(290, 75)
    $ok.Size = New-Object System.Drawing.Size(100, 28)
    $ok.Text = "Save"
    $ok.DialogResult = [System.Windows.Forms.DialogResult]::OK
    $form.AcceptButton = $ok
    $form.Controls.Add($ok)

    if ($form.ShowDialog() -eq [System.Windows.Forms.DialogResult]::OK) {
        $apiKey = $tb.Text.Trim()
    } else {
        $apiKey = ""
    }
    $tb.Text = ""
    $form.Dispose()
}

if ([string]::IsNullOrWhiteSpace($apiKey)) {
    Write-Error "GEMINI_API_KEY cannot be empty."
}
if ($apiKey.Length -lt 20) {
    $len = $apiKey.Length
    $apiKey = $null
    Write-Error "GEMINI_API_KEY appears truncated (length: $len). Please paste the full key."
}

$lines = Get-Content $envPath -ErrorAction SilentlyContinue
if ($null -eq $lines) { $lines = @() }

$updated = @()
$hasKey = $false

foreach ($line in $lines) {
    if ($line -match "^\s*GEMINI_API_KEY=") {
        $updated += "GEMINI_API_KEY=$apiKey"
        $hasKey = $true
    } else {
        $updated += $line
    }
}

if (-not $hasKey) { $updated += "GEMINI_API_KEY=$apiKey" }

Set-Content -Path $envPath -Value $updated -Encoding UTF8
$savedLen = $apiKey.Length
$apiKey = $null
Write-Host "Successfully updated .env with GEMINI_API_KEY (length: $savedLen, empty: False, value not displayed)."
