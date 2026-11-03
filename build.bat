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
pause
exit /b 0
:error
echo.
echo Ha fallado la construccion.
pause
exit /b 1
