@echo off
rem Opcional: genera dist\PoE2Overlay.exe (un solo archivo, sin consola) con PyInstaller.
setlocal
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" goto :noinstall

echo Instalando PyInstaller en .venv ...
".venv\Scripts\python.exe" -m pip install --disable-pip-version-check --quiet pyinstaller
if errorlevel 1 goto :fail

echo Generando el .exe, tarda un par de minutos ...
".venv\Scripts\python.exe" -m PyInstaller --noconfirm --clean --onefile --windowed --name PoE2Overlay --distpath dist --workpath build --specpath build iniciar_overlay.py
if errorlevel 1 goto :fail

rem El .exe busca config.yaml y la ruta en su misma carpeta. No se pisan si ya existen.
if not exist "dist\config.yaml" copy /y "config.yaml" "dist\" >nul
if not exist "dist\ruta_ejemplo.yaml" copy /y "ruta_ejemplo.yaml" "dist\" >nul
if not exist "dist\guia_nivel.yaml" copy /y "guia_nivel.yaml" "dist\" >nul

echo.
echo Listo: dist\PoE2Overlay.exe
echo Junto a el estan config.yaml, ruta_ejemplo.yaml y guia_nivel.yaml: el .exe usa los de su propia carpeta.
if not defined NO_PAUSE pause
exit /b 0

:noinstall
echo Falta instalar. Ejecuta primero instalar.bat
if not defined NO_PAUSE pause
exit /b 1

:fail
echo.
echo No se ha podido generar el .exe. Revisa el mensaje de arriba.
if not defined NO_PAUSE pause
exit /b 1
