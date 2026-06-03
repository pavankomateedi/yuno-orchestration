# Launch Yuno locally: FastAPI backend + Vite frontend in separate windows.
# Prereqs (one-time): backend venv created & `pip install -e .[dev,server]`,
# and `pnpm install` in frontend/. See README.md.
$ErrorActionPreference = "Stop"
$root = $PSScriptRoot

Write-Host "Starting Yuno backend on http://127.0.0.1:8000 ..."
Start-Process powershell -ArgumentList @(
  "-NoExit", "-Command",
  "Set-Location '$root/backend'; ./.venv/Scripts/python.exe -m yuno.api"
)

Write-Host "Starting Yuno frontend on http://127.0.0.1:5173 ..."
Start-Process powershell -ArgumentList @(
  "-NoExit", "-Command",
  "Set-Location '$root/frontend'; pnpm dev"
)

Write-Host "Both launched. Open http://127.0.0.1:5173"
