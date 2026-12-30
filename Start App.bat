@echo off
setlocal
title Social Media App - keep this window open
cd /d "%~dp0"
if not defined PORT set PORT=8501

rem Already running? Just open the page.
netstat -ano | "%SystemRoot%\System32\findstr.exe" /r /c:":%PORT% .*LISTENING" >nul
if errorlevel 1 goto findpython
echo The app is already running. Opening it in your browser...
start "" "http://localhost:%PORT%"
exit /b

:findpython
set "PY="
python -c "import streamlit, mysql.connector" >nul 2>nul
if not errorlevel 1 set "PY=python"
if defined PY goto ready
py -3 -c "import streamlit, mysql.connector" >nul 2>nul
if not errorlevel 1 set "PY=py -3"
if defined PY goto ready
set PY="%LOCALAPPDATA%\Programs\Python\Python312\python.exe"
%PY% -c "import streamlit, mysql.connector" >nul 2>nul
if not errorlevel 1 goto ready
echo The app is not set up yet. Run Setup.bat first.
pause
exit /b 1

:ready
netstat -ano | "%SystemRoot%\System32\findstr.exe" /r /c:":3306 .*LISTENING" >nul
if errorlevel 1 echo WARNING: MySQL is not running. Open Services and start MySQL.

rem The AI assistant page needs Ollama.
tasklist | "%SystemRoot%\System32\find.exe" /i "ollama.exe" >nul
if not errorlevel 1 goto run
set "OLLAMAAPP="
if exist "D:\Ollama\ollama app.exe" set "OLLAMAAPP=D:\Ollama\ollama app.exe"
if exist "%LOCALAPPDATA%\Programs\Ollama\ollama app.exe" set "OLLAMAAPP=%LOCALAPPDATA%\Programs\Ollama\ollama app.exe"
if defined OLLAMAAPP start "" "%OLLAMAAPP%"

:run
echo Starting the app. Keep this window open. Close it to stop the app.
%PY% -m streamlit run app\app.py --server.address localhost --server.port %PORT%
echo.
echo The app has stopped.
pause
