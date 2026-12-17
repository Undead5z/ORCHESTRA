$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot
if (!(Test-Path backend/.venv/Scripts/python.exe) -or !(Test-Path frontend/node_modules/.bin/vite.cmd) -or !(Get-Command npm.cmd -ErrorAction SilentlyContinue)) {
    throw 'Install the backend and frontend dependencies once using README.md.'
}
function Test-OrchestraEndpoint([string]$Url) {
    try { return (Invoke-WebRequest -UseBasicParsing -Uri $Url -TimeoutSec 3).StatusCode -eq 200 }
    catch { return $false }
}
function Wait-OrchestraEndpoint([string]$Url) {
    for ($i = 0; $i -lt 30; $i++) {
        if (Test-OrchestraEndpoint $Url) { return }
        Start-Sleep -Seconds 1
    }
    throw "No response from $Url. Check the server terminal and port availability."
}
$api = 'http://127.0.0.1:8000/api/health'
$site = 'http://localhost:5173'
if (!(Test-OrchestraEndpoint $api)) {
    Start-Process -FilePath cmd.exe -WorkingDirectory "$PSScriptRoot\backend" -ArgumentList '/k .venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000'
    Wait-OrchestraEndpoint $api
}
$health = Invoke-RestMethod -Uri "$api/llm" -TimeoutSec 15
if ($health.provider -ne 'ollama' -or !$health.configured) {
    Write-Warning 'Select LLM_PROVIDER=ollama in backend/.env. Start Ollama, run ollama pull qwen2.5:7b if missing, and refresh Settings.'
} else { Write-Host "Ollama ready ($($health.model))" }
if (!(Test-OrchestraEndpoint $site)) {
    Start-Process -FilePath cmd.exe -WorkingDirectory "$PSScriptRoot\frontend" -ArgumentList '/k npm.cmd run dev -- --host localhost --port 5173 --strictPort'
    Wait-OrchestraEndpoint $site
}
Write-Host "Open $site in your browser. Use Ctrl+C in each server terminal to stop."
