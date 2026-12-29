@echo off
setlocal
chcp 65001 >nul
title Actualizar Catalogo Turistico - San Antonio 2026-2027
cd /d "%~dp0"

set "SIN_PUBLICAR=0"
if /I "%~1"=="--sin-publicar" set "SIN_PUBLICAR=1"

echo ============================================================
echo   ACTUALIZADOR DE CATALOGO - OFICINA DE TURISMO SAN ANTONIO
echo   Temporada 2026-2027
echo ============================================================
echo.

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

python --version >nul 2>&1
if errorlevel 1 (
    echo [ERROR] Python no respondio correctamente.
    echo Verifica la instalacion de Python 3 e intenta nuevamente.
    echo.
    pause
    exit /b 1
)

set "PASO_ACTUAL=Paso 1 de 3 - Optimizar catastro Excel (scripts\optimizar_catastro_pst.py)"
echo [1/3] Optimizando catastro de prestadores...
python scripts\optimizar_catastro_pst.py
if errorlevel 1 goto :error_ejecucion
echo.

set "PASO_ACTUAL=Paso 2 de 3 - Generar catalogo web (scripts\generar_catalogo_web.py)"
echo [2/3] Generando catalogo web publico (web\index.html)...
python scripts\generar_catalogo_web.py
if errorlevel 1 goto :error_ejecucion
echo.

set "PASO_ACTUAL=Paso 3 de 3 - Generar PDF y carruseles (scripts\generar_catalogo_pdf_ig.py)"
echo [3/3] Generando PDF interactivo y laminas de redes sociales...
python scripts\generar_catalogo_pdf_ig.py
if errorlevel 1 goto :error_ejecucion
echo.

echo ============================================================
echo   ACTUALIZACION COMPLETADA SIN ERRORES
echo ============================================================
echo.
echo Archivos actualizados:
echo   - Catalogo web publico : web\index.html
echo   - PDF interactivo      : salidas\Catalogo_Servicios_Turisticos_San_Antonio_2026_2027.pdf
echo   - Carruseles Instagram : salidas\instagram_carruseles\
echo   - Excel optimizado     : datos\CATASTRO_PST_2026_OPTIMIZADO.xlsx (solo uso interno)
echo.
echo Siguiente paso recomendado:
echo   1. Abre VER_WEB_LOCAL.bat para revisar el catalogo en tu navegador.
echo   2. Cuando estes conforme, usa PUBLICAR_WEB.bat para subir los cambios
echo      a la web oficial (protegido contra datos privados y choques).
echo.

if "%SIN_PUBLICAR%"=="1" (
    exit /b 0
)

set "RESP_PUB="
set /p "RESP_PUB=Deseas publicar estos cambios en la web oficial ahora? [S/N]: "
if /I "%RESP_PUB%"=="S" (
    echo.
    call "%~dp0PUBLICAR_WEB.bat"
    exit /b %ERRORLEVEL%
)
if /I "%RESP_PUB%"=="SI" (
    echo.
    call "%~dp0PUBLICAR_WEB.bat"
    exit /b %ERRORLEVEL%
)

echo.
echo Perfecto. Cuando quieras publicar, haz doble clic en PUBLICAR_WEB.bat.
pause
exit /b 0

:error_ejecucion
echo.
echo ============================================================
echo   PROCESO DETENIDO POR ERROR
echo ============================================================
echo.
echo Ocurrio un problema en: %PASO_ACTUAL%
echo.
echo Accion recomendada:
echo   - Cierra el archivo Excel si lo tienes abierto y vuelve a intentar.
echo   - Si el PDF anterior esta abierto, cierralo tambien antes de reintentar.
echo   - Revisa el mensaje tecnico mostrado arriba si el problema persiste.
echo.
pause
exit /b 1
