@echo off
setlocal
title Get a YouTube channel
cd /d "%~dp0"
echo ============================================
echo   Get the videos and comments of a YouTube channel
echo ============================================
echo.
if not exist "youtube_key.txt" goto nokey

rem Find Python the same way as Start App.bat
set "PY="
python -c "import requests, mysql.connector" >nul 2>nul
if not errorlevel 1 set "PY=python"
if defined PY goto ready
py -3 -c "import requests, mysql.connector" >nul 2>nul
if not errorlevel 1 set "PY=py -3"
if defined PY goto ready
set PY="%LOCALAPPDATA%\Programs\Python\Python312\python.exe"
%PY% -c "import requests, mysql.connector" >nul 2>nul
if not errorlevel 1 goto ready
echo The app is not set up yet. Run Setup.bat first.
goto failed

:ready
echo The new channel REPLACES the channel that is in the app now.
echo Your sample data does not change. Saved Gemini labels are kept.
echo Close this window to cancel.
echo.
echo [1/3] Download
%PY% tools\get_youtube.py
if errorlevel 1 goto failed

echo.
echo [2/3] Save in the database
%PY% tools\import_csv.py my_data\youtube --real --replace --save
if errorlevel 1 goto failed

echo.
echo [3/3] Label the comments with Gemini (optional)
echo Best for Khmer or mixed comments. It can take several minutes.
echo It sends the comment texts to Google, without usernames.
echo Comments that already have a saved label are not sent again.
echo Without Gemini, the English word lists are used.
set "ANSWER="
set /p "ANSWER=Use Gemini? Type Y for yes, or press Enter to skip: "
if /i not "%ANSWER%"=="Y" goto done
%PY% tools\label_gemini.py
if errorlevel 1 echo Gemini was not used. The videos and comments are saved.

:done
echo.
echo Finished. Open the app and choose "YouTube (real)" under Data.
echo If the app is already open, refresh the page.
pause
exit /b 0

:nokey
echo youtube_key.txt was not found in this folder.
echo See "Use real YouTube data" in README.md to get a free key.
:failed
echo.
echo It did NOT finish. Read the message above.
pause
exit /b 1
