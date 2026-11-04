@echo off
REM ---------------------------------------------------------------------------
REM  Busca un Python 3.9+ que funcione y deja su ruta en la variable PY.
REM  Orden: variable SWARM_PYTHON, archivo python_path.txt, ruta recordada,
REM  lanzador "py", "python" del PATH (ignora el acceso directo falso de la
REM  Microsoft Store), Laragon, instalaciones normales de python.org y Anaconda.
REM  Uso:  call tools\find_python.bat   (desde la carpeta del juego)
REM ---------------------------------------------------------------------------
set "PY="

if defined SWARM_PYTHON call :try "%SWARM_PYTHON%"
if not defined PY if exist "python_path.txt" (
    set /p _CAND=<"python_path.txt"
    call :try "%%_CAND%%"
)
if not defined PY if exist ".python_path" (
    set /p _CAND=<".python_path"
    call :try "%%_CAND%%"
)

if not defined PY (
    for /f "delims=" %%P in ('py -3 -c "import sys; print(sys.executable)" 2^>nul') do call :try "%%P"
)
if not defined PY (
    for /f "delims=" %%P in ('where python 2^>nul') do call :try "%%P"
)
if not defined PY (
    for /f "delims=" %%P in ('where python3 2^>nul') do call :try "%%P"
)

REM Laragon (cualquier unidad) y otras ubicaciones habituales
if not defined PY for %%U in (C D E F) do (
    for /d %%D in ("%%U:\laragon\bin\python\python-*") do call :try "%%D\python.exe"
)
if not defined PY for /d %%D in ("%LOCALAPPDATA%\Programs\Python\Python3*") do call :try "%%D\python.exe"
if not defined PY for /d %%D in ("%ProgramFiles%\Python3*") do call :try "%%D\python.exe"
if not defined PY for /d %%D in ("C:\Python3*") do call :try "%%D\python.exe"
if not defined PY call :try "%USERPROFILE%\anaconda3\python.exe"
if not defined PY call :try "%USERPROFILE%\miniconda3\python.exe"

if not defined PY exit /b 1
REM se recuerda para la proxima vez (fuera de bloques por si la ruta tiene parentesis)
> ".python_path" echo(%PY%
exit /b 0

:try
REM Acepta el candidato solo si existe y es Python 3.9 o superior que realmente arranca
if defined PY exit /b 0
if "%~1"=="" exit /b 0
if not exist "%~1" exit /b 0
echo %~1 | find /i "WindowsApps" >nul && exit /b 0
"%~1" -c "import sys; sys.exit(0 if sys.version_info >= (3, 9) else 1)" >nul 2>&1 || exit /b 0
set "PY=%~f1"
exit /b 0
