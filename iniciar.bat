@echo off
rem Abre el overlay con consola: en ella se ve cada cambio de zona (nombre e id interno).
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" goto :noinstall
".venv\Scripts\python.exe" -m poe_overlay %*
if errorlevel 1 pause
exit /b %errorlevel%

:noinstall
echo Falta instalar. Ejecuta primero instalar.bat
pause
exit /b 1
