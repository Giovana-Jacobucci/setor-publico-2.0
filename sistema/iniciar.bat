@echo off
setlocal
title SIGDEI - Inicializador local

set "BASE=%~dp0"
set "PYTHON=%BASE%..\.venv\Scripts\python.exe"
set "PG_CTL=%LOCALAPPDATA%\Programs\PostgreSQL\16\pgsql\bin\pg_ctl.exe"
set "PG_DATA=%LOCALAPPDATA%\Programs\PostgreSQL\16\data"

if exist "%PG_CTL%" (
    if exist "%PG_DATA%" (
        "%PG_CTL%" -D "%PG_DATA%" status >nul 2>&1
        if errorlevel 1 (
            echo Iniciando servidor local PostgreSQL 16...
            "%PG_CTL%" -D "%PG_DATA%" -l "%PG_DATA%\postgresql.log" start
        )
    )
)

if not exist "%PYTHON%" (
    where py >nul 2>&1
    if not errorlevel 1 (
        set "PYTHON=py"
    ) else (
        set "PYTHON=python"
    )
)

start "SIGDEI - BACKEND" cmd /k ""%PYTHON%" "%BASE%backend\manage.py" runserver 0.0.0.0:8000"
start "SIGDEI - FRONTEND" cmd /k ""%PYTHON%" -m http.server 5500 --bind 0.0.0.0 --directory "%BASE%frontend""
timeout /t 3 /nobreak >nul
start "" "http://127.0.0.1:5500/index.html"
