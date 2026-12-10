@echo off
rem Abre el overlay sin ventana de consola. Para cerrarlo: icono "P2" junto al reloj, Salir.
cd /d "%~dp0"
if not exist ".venv\Scripts\pythonw.exe" goto :noinstall
start "" ".venv\Scripts\pythonw.exe" -m poe_overlay %*
exit /b 0

:noinstall
echo Falta instalar. Ejecuta primero instalar.bat
pause
exit /b 1
