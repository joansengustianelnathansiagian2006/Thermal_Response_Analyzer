param(
    [string]$Workspace = (Join-Path $env:USERPROFILE 'zephyrproject')
)
$ErrorActionPreference = 'Stop'
$westPath = Join-Path $Workspace '.venv\Scripts'
$sourcePath = Join-Path $Workspace 'zephyr'
$sdkPath = Join-Path $Workspace 'zephyr-sdk-1.0.1'
foreach ($required in @((Join-Path $westPath 'west.exe'),
                        (Join-Path $Workspace '.west\config'),
                        (Join-Path $sourcePath 'west.yml'),
                        (Join-Path $sdkPath 'sdk_version'))) {
    if (-not (Test-Path -LiteralPath $required)) {
        throw "Environment belum lengkap: $required"
    }
}
$env:PATH = $westPath + ';' + $env:PATH
$env:ZEPHYR_BASE = $sourcePath
$env:ZEPHYR_SDK_INSTALL_DIR = $sdkPath
$env:ZEPHYR_TOOLCHAIN_VARIANT = 'zephyr'
$env:PYTHONUTF8 = '1'
Write-Output 'Environment Zephyr untuk proses PowerShell ini sudah dipilih; target board belum ditetapkan.'
