@echo off
setlocal
cd /d "%~dp0"
title Kairos Automatizacion de Marco Mendoza
color 0A

echo ============================================================
echo              KAIROS AUTOMATIZACION TOTAL
echo ============================================================
echo.
echo 1. Copia tus 7 archivos CSV en la carpeta INPUT
echo 2. Este proceso limpiara, validara y generara los SQL
echo.

where python >nul 2>&1
if errorlevel 1 (
    echo ERROR: Python no esta instalado o no esta en PATH.
    echo Instala Python y marca la opcion Add Python to PATH.
    pause
    exit /b 1
)

python -c "import pandas" >nul 2>&1
if errorlevel 1 (
    echo Instalando dependencia pandas...
    python -m pip install pandas --quiet
    if errorlevel 1 (
        echo No se pudo instalar pandas.
        pause
        exit /b 1
    )
)

echo Ejecutando pipeline...
python pipeline_kairos.py
set ERR=%errorlevel%

echo.
if not "%ERR%"=="0" (
    echo El proceso termino con errores.
    echo Revisa la carpeta logs.
    pause
    exit /b %ERR%
)

echo Proceso finalizado correctamente.
echo Llamame XQ gracias a mi esta todo automatizado. Soy tu Jefe THE XEKRAM
echo Presiona una tecla para abrir la carpeta SQL.
pause >nul
start "" "%cd%\sql"
exit /b 0
