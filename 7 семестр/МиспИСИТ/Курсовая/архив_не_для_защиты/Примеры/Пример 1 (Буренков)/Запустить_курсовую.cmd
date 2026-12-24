@echo off
cd /d "%~dp0app"
if not exist .env.local (
  echo Configure app/.env.local using .env.example first.
  pause
  exit /b 1
)
if not exist node_modules call npm ci
call npm run dev
pause
