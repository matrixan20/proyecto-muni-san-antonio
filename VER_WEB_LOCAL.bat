@echo off
chcp 65001 >nul
cd /d "%~dp0"
echo ============================================================
echo   VISTA PREVIA LOCAL - TURISMO SAN ANTONIO 2026-2027
echo ============================================================
echo.
echo Levantando servidor local en http://localhost:8000/rutas.html
echo (Tambien puedes abrir http://localhost:8000/index.html)
echo.
echo Para cerrar el servidor, cierra esta ventana o presiona Ctrl+C.
echo.
start "" /b cmd /c "timeout /t 1 /nobreak >nul && start http://localhost:8000/rutas.html"
python -m http.server 8000 --directory web
