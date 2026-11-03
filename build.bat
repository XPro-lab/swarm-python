@echo off
REM Crea el ejecutable en dist\SwarmPython (Windows). Busca Python igual que jugar.bat.
setlocal
cd /d "%~dp0"
call tools\find_python.bat
if not defined PY (
    echo No se ha encontrado Python. Mira las instrucciones de jugar.bat o INSTALACION.md.
    goto :error
)
echo Usando Python: %PY%
"%PY%" -m pip install --disable-pip-version-check -r requirements-dev.txt || goto :error
"%PY%" -m pytest -q || goto :error
"%PY%" -m PyInstaller --noconfirm swarm_python.spec || goto :error
"%PY%" tools\checksums.py dist\SwarmPython || goto :error
echo.
echo Listo: dist\SwarmPython\SwarmPython.exe
REM Instalador (opcional): necesita Inno Setup 6 (https://jrsoftware.org/isdl.php)
set "ISCC=%ProgramFiles(x86)%\Inno Setup 6\ISCC.exe"
if not exist "%ISCC%" set "ISCC=%LOCALAPPDATA%\Programs\Inno Setup 6\ISCC.exe"
if exist "%ISCC%" (
    for /f %%v in ('"%PY%" -c "import swarm;print(swarm.__version__)"') do set VER=%%v
    "%ISCC%" /DAppVersion=%VER% installer\swarm.iss || goto :error
    echo Instalador: dist\SwarmPython-Setup-%VER%.exe
) else (
    echo Inno Setup no esta instalado: se omite el instalador.
)
pause
exit /b 0
:error
echo.
echo Ha fallado la construccion.
pause
exit /b 1
