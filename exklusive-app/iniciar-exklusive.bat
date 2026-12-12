@echo off
start "Exklusive - API" cmd /k call "%~dp0iniciar-backend.bat"
start "Exklusive - React" cmd /k call "%~dp0iniciar-frontend.bat"
echo Cuando ambos servidores esten listos, abre http://127.0.0.1:5173
