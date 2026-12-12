@echo off
setlocal
cd /d "%~dp0frontend"
call npm ci --no-audit --no-fund
if errorlevel 1 goto error
call npm run build
if errorlevel 1 goto error
call npm run dev
if errorlevel 1 goto error
exit /b 0
:error
echo Error al instalar, compilar o iniciar el frontend.
pause
exit /b 1
