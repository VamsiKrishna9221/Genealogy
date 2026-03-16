# Start both backend and frontend
Write-Host "Starting Genealogy App..." -ForegroundColor Cyan

# Start backend
Write-Host "Starting backend on port 3002..." -ForegroundColor Yellow
Start-Process powershell -ArgumentList "-NoExit", "-Command", "cd '$PSScriptRoot\backend'; python -m uvicorn app.main:app --host 0.0.0.0 --port 3002 --reload"

# Wait a moment for backend to initialize
Start-Sleep -Seconds 2

# Start frontend
Write-Host "Starting frontend on port 3001..." -ForegroundColor Yellow
Start-Process powershell -ArgumentList "-NoExit", "-Command", "cd '$PSScriptRoot\frontend-angular'; npm start"

Write-Host ""
Write-Host "Backend:  http://localhost:3002" -ForegroundColor Green
Write-Host "Frontend: http://localhost:3001" -ForegroundColor Green
Write-Host ""
Write-Host "Close the two opened terminals to stop the app." -ForegroundColor Gray
