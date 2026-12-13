@echo off
REM Abre Terra Intel en el navegador. Si es la primera vez, ejecuta antes instalar.bat.
cd /d "%~dp0"
if not exist .venv (
    call instalar.bat || exit /b 1
)
call .venv\Scripts\activate
python main.py --navegador
