@echo off
REM ===========================================================================
REM  Lanzador de Swarm Python para Windows.
REM  La primera vez busca Python (tambien el de Laragon) e instala pygame;
REM  despues abre el juego directamente.
REM    jugar.bat           abre el juego
REM    jugar.bat consola   abre el juego mostrando los mensajes (para ver errores)
REM ===========================================================================
setlocal
cd /d "%~dp0"
title Swarm Python
set "MODE=%~1"

REM --- 1. Entorno virtual ya preparado --------------------------------------
set "RUN=.venv\Scripts\python.exe"
if exist "%RUN%" "%RUN%" -c "import pygame" >nul 2>&1 && goto :run

REM --- 2. Buscar Python ------------------------------------------------------
call tools\find_python.bat
if not defined PY goto :nopython
echo Usando Python: %PY%
set "RUN=%PY%"

REM --- 3. Ya instalado en la carpeta .pylib del juego -----------------------
if exist ".pylib\pygame" goto :run

echo.
echo Preparando Swarm Python por primera vez (solo tarda la primera vez)...

REM --- 4. Intentar entorno virtual ------------------------------------------
echo Creando entorno de Python...
"%PY%" -m venv .venv >nul 2>&1
if not exist ".venv\Scripts\python.exe" goto :no_venv
echo Instalando pygame (puede tardar un minuto)...
".venv\Scripts\python.exe" -m pip install --disable-pip-version-check -q -r requirements.txt
set "RUN=.venv\Scripts\python.exe"
"%RUN%" -c "import pygame" >nul 2>&1 && goto :run
rmdir /s /q .venv >nul 2>&1
set "RUN=%PY%"

:no_venv
REM --- 5. Sin venv: instalar pygame en la carpeta .pylib del juego ----------
REM     (Python "embebido", como el de algunas versiones de Laragon)
"%PY%" -m pip --version >nul 2>&1 || "%PY%" -m ensurepip --default-pip >nul 2>&1
"%PY%" -m pip --version >nul 2>&1 && goto :pip_ok
echo Este Python no trae pip. Descargando pip solo para el juego...
powershell -NoProfile -ExecutionPolicy Bypass -Command "[Net.ServicePointManager]::SecurityProtocol='Tls12'; Invoke-WebRequest -UseBasicParsing https://bootstrap.pypa.io/get-pip.py -OutFile $env:TEMP\get-pip.py"
if not exist "%TEMP%\get-pip.py" goto :nopip
"%PY%" "%TEMP%\get-pip.py" -q --no-warn-script-location --target .pip
"%PY%" -c "import sys; sys.path.insert(0, '.pip'); from pip._internal.cli.main import main; sys.exit(main(['install', '-q', '--disable-pip-version-check', '--target', '.pylib', '-r', 'requirements.txt']))"
goto :check_pylib

:pip_ok
echo Instalando pygame en la carpeta del juego (puede tardar un minuto)...
"%PY%" -m pip install --disable-pip-version-check -q --target .pylib -r requirements.txt

:check_pylib
if exist ".pylib\pygame" goto :run

:nopip
echo.
echo No se pudo instalar pygame con:
echo     %PY%
echo Comprueba la conexion a Internet o instala pygame a mano con:
echo     "%PY%" -m pip install pygame-ce
goto :fail

:run
if /i not "%MODE%"=="consola" goto :run_window
"%RUN%" main.py %2 %3 %4
pause
exit /b

:run_window
REM pythonw.exe abre el juego sin la ventana negra de consola
set "RUNW=%RUN:python.exe=pythonw.exe%"
if not exist "%RUNW%" set "RUNW=%RUN%"
start "" "%RUNW%" main.py %2 %3 %4
exit /b 0

:nopython
echo.
echo No se ha encontrado Python 3.9 o superior.
echo.
echo  - Si tienes Python en Laragon u otra carpeta, crea un archivo llamado
echo    python_path.txt junto a este .bat con la ruta completa, por ejemplo:
echo        C:\laragon\bin\python\python-3.13\python.exe
echo  - O instala Python desde https://www.python.org
echo    marcando "Add python.exe to PATH" durante la instalacion.
goto :fail

:fail
echo.
pause
exit /b 1