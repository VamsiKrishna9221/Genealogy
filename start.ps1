$RootDir = $PSScriptRoot
$BackendDir = Join-Path $RootDir "backend"
$FrontendDir = Join-Path $RootDir "frontend-angular"
$VenvDir = Join-Path $RootDir ".venv"
$PythonExe = Join-Path $VenvDir "Scripts\python.exe"

if (-not (Test-Path $PythonExe)) {
  python -m venv $VenvDir
}

& $PythonExe -m pip install -r (Join-Path $BackendDir "requirements.txt")

Start-Process powershell -ArgumentList "-NoExit", "-Command", "cd '$BackendDir'; & '$PythonExe' -m uvicorn app.main:app --host 0.0.0.0 --port 3002 --reload"

# Wait a moment for backend to initialize
Start-Sleep -Seconds 2
Start-Process powershell -ArgumentList "-NoExit", "-Command", "cd '$FrontendDir'; npx ng serve --host 0.0.0.0 --port 4200"
