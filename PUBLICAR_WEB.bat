@echo off
setlocal
chcp 65001 >nul
title Publicar en la Web Oficial - Oficina de Turismo San Antonio
cd /d "%~dp0"

where python >nul 2>&1
if errorlevel 1 (
    echo [ERROR] No se encontro Python instalado o disponible en el PATH del sistema.
    echo.
    echo Que hacer:
    echo   1. Instala Python 3 desde https://www.python.org/downloads/
    echo   2. Durante la instalacion marca la casilla "Add python.exe to PATH".
    echo   3. Si usas equipo municipal sin permisos, solicita apoyo a Informatica.
    echo.
    pause
    exit /b 1
)

python scripts\publicar_web.py %*
set "CODIGO_SALIDA=%ERRORLEVEL%"

echo.
pause
exit /b %CODIGO_SALIDA%
