@echo off
rem Crea el entorno virtual .venv e instala las dependencias (necesita internet solo esta vez).
setlocal
cd /d "%~dp0"

rem Busca un Python 3.10 o superior que funcione de verdad. Sin Python instalado,
rem Windows trae un "python" falso que solo abre la Microsoft Store: por eso se
rem comprueba ejecutandolo y no solo mirando si existe.
set "CHECK=import sys; raise SystemExit(0 if sys.version_info >= (3, 10) else 1)"
set "PY=python"
%PY% -c "%CHECK%" >nul 2>nul
if %errorlevel% equ 0 goto :havepython
set "PY=py -3"
%PY% -c "%CHECK%" >nul 2>nul
if %errorlevel% equ 0 goto :havepython
goto :nopython

:havepython
if not exist ".venv\Scripts\python.exe" goto :makevenv
".venv\Scripts\python.exe" -c "%CHECK%" >nul 2>nul
if %errorlevel% equ 0 goto :deps
echo La carpeta .venv no sirve en este equipo, se vuelve a crear.

:makevenv
echo Creando el entorno virtual en .venv ...
%PY% -m venv --clear .venv
if %errorlevel% neq 0 goto :fail

:deps
echo Instalando dependencias, puede tardar un par de minutos ...
".venv\Scripts\python.exe" -m pip install --disable-pip-version-check -r requirements.txt
if %errorlevel% neq 0 goto :fail
echo.
echo Listo. Abre el overlay con iniciar.bat
pause
exit /b 0

:nopython
echo No encuentro Python 3.10 o superior en este equipo.
echo.
echo 1. Descargalo de https://www.python.org/downloads/
echo 2. En la primera pantalla del instalador marca "Add python.exe to PATH".
echo 3. Cuando termine, vuelve a ejecutar instalar.bat
pause
exit /b 1

:fail
echo.
echo La instalacion ha fallado. Revisa el mensaje de arriba.
echo Lo mas habitual es no tener conexion a internet en este momento.
pause
exit /b 1
