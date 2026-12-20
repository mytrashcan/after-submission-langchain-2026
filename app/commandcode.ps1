param([switch]$Setup,[switch]$Evaluate,[switch]$Watch,[string]$Notice,[string]$Model='deepseek/deepseek-v4-flash')
$ErrorActionPreference='Stop'
$dir=Join-Path $env:LOCALAPPDATA 'LangChain9326'
$file=Join-Path $dir 'commandcode.dpapi'
if ($Setup) {
    $secret=Read-Host 'Paste Command Code API key (hidden), then press Enter' -AsSecureString
    if (!$secret.Length) {throw 'Empty key. Nothing saved.'}
    New-Item -ItemType Directory -Force -Path $dir | Out-Null
    ConvertFrom-SecureString $secret | Set-Content -LiteralPath $file -Encoding ASCII
    Write-Host 'Saved for this Windows account. No API call made.'
    exit 0
}
if (!$env:CMD_API_KEY) {
    if (!(Test-Path -LiteralPath $file)) {throw 'Run Setup-CommandCode.cmd first.'}
    $secret=Get-Content -LiteralPath $file | ConvertTo-SecureString
    $env:CMD_API_KEY=[Net.NetworkCredential]::new('', $secret).Password
}
$env:AGENT_PROVIDER='commandcode'
$env:OPENAI_MODEL=$Model
$env:LANGSMITH_TRACING='false'
$env:LANGCHAIN_TRACING_V2='false'
if ($Watch) {
    & (Join-Path $PSScriptRoot '.venv\Scripts\python.exe') (Join-Path $PSScriptRoot 'watch.py')
} elseif ($Notice) {
    & (Join-Path $PSScriptRoot '.venv\Scripts\python.exe') (Join-Path $PSScriptRoot 'inbox.py') $Notice
} elseif ($Evaluate) {
    Push-Location $PSScriptRoot
    try { & (Join-Path $PSScriptRoot '.venv\Scripts\python.exe') -m evaluation.evaluate } finally { Pop-Location }
} else {
    & (Join-Path $PSScriptRoot '.venv\Scripts\python.exe') (Join-Path $PSScriptRoot 'demo.py') --live
}
exit $LASTEXITCODE

