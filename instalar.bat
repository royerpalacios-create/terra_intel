@echo off
chcp 65001 >nul
REM ═══ Terra Intel · instalador para Windows ═══
REM Doble clic: comprueba Python, crea el entorno, instala las librerías y deja un acceso directo en el Escritorio.
cd /d "%~dp0"
echo.
echo  Terra Intel - instalacion
echo  =========================
where python >nul 2>nul
if errorlevel 1 (
    echo  No encuentro Python. Instala Python 3.11 o 3.12 desde https://www.python.org/downloads/
    echo  y marca la casilla "Add Python to PATH". Luego vuelve a ejecutar este archivo.
    pause
    exit /b 1
)
python -c "import sys; sys.exit(0 if (3, 10) <= sys.version_info[:2] <= (3, 12) else 1)"
if errorlevel 1 (
    echo  Tu version de Python no es compatible. Usa Python 3.11 o 3.12.
    python --version
    pause
    exit /b 1
)
if not exist .venv (
    echo  [1/3] Creando el entorno .venv ...
    python -m venv .venv || goto error
)
call .venv\Scripts\activate
echo  [2/3] Instalando librerias (la primera vez tarda varios minutos) ...
python -m pip install --upgrade pip >nul
pip install torch --index-url https://download.pytorch.org/whl/cpu || goto error
pip install -r requirements.txt || goto error
echo  [3/3] Creando el acceso directo "Terra Intel" en el Escritorio ...
powershell -NoProfile -ExecutionPolicy Bypass -Command ^
  "$s=(New-Object -COM WScript.Shell).CreateShortcut([Environment]::GetFolderPath('Desktop')+'\Terra Intel.lnk');" ^
  "$s.TargetPath='%~dp0ejecutar.bat'; $s.WorkingDirectory='%~dp0'; $s.IconLocation='%~dp0assets\terra_intel.ico';" ^
  "$s.WindowStyle=7; $s.Save()"
echo.
echo  Listo. Abre Terra Intel con el acceso directo del Escritorio o con ejecutar.bat
pause
exit /b 0
:error
echo.
echo  Algo fallo durante la instalacion. Haz una captura de esta ventana y enviala.
pause
exit /b 1
