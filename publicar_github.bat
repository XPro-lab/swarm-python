@echo off
REM Publica el proyecto en un repositorio PRIVADO de GitHub. Ejecutalo desde la terminal de VS Code:
REM     .\publicar_github.bat
REM Usa la cuenta de GitHub que ya tienes iniciada. Mas detalles en ACTUALIZACIONES.md.
setlocal
cd /d "%~dp0"

if exist clave_privada.txt (
    echo ERROR: clave_privada.txt esta en esta carpeta. Pegala en el secreto de GitHub y BORRALA antes de publicar.
    exit /b 1
)
git --version >nul 2>&1 || ( echo ERROR: Git no esta instalado. & exit /b 1 )

REM 1) Archivos de GitHub Actions: se dejaron en _pendiente_github y aqui van a su sitio
if exist _pendiente_github (
    if not exist .github\workflows mkdir .github\workflows
    copy /y _pendiente_github\workflows\*.yml .github\workflows\ >nul
    copy /y _pendiente_github\dependabot.yml .github\ >nul
    rmdir /s /q _pendiente_github
    echo Archivos de .github colocados.
)

REM 2) Repositorio local y commit
if not exist .git git init -b main
git add .
echo.
git status --short
echo.
set /p OK="Revisa la lista: se hara el commit de todo eso. Continuar? (s/n) "
if /i not "%OK%"=="s" ( echo Cancelado. & exit /b 1 )
> .git\_msg.txt echo Swarm Python: instalador, actualizaciones firmadas y seguridad
>> .git\_msg.txt echo.
>> .git\_msg.txt echo Co-Authored-By: Claude Sonnet 5.5 ^<noreply@anthropic.com^>
>> .git\_msg.txt echo Claude-Session: https://claude.ai/code/session_01547HNnW8wD6fh7XXr9sKsq
git commit -F .git\_msg.txt
del .git\_msg.txt >nul 2>&1
git branch -M main

REM 3) Subida a un repositorio PRIVADO
git remote get-url origin >nul 2>&1
if not errorlevel 1 (
    git push -u origin main
    exit /b %errorlevel%
)
where gh >nul 2>&1
if errorlevel 1 (
    echo.
    echo No tienes la CLI de GitHub ^(gh^). Crea un repositorio PRIVADO vacio en https://github.com/new
    echo con el nombre swarm-python, sin README, y luego ejecuta:
    echo     git remote add origin https://github.com/TU_USUARIO/swarm-python.git
    echo     git push -u origin main
    exit /b 0
)
gh auth status >nul 2>&1 || gh auth login
gh repo create swarm-python --private --source . --remote origin --push
exit /b %errorlevel%
