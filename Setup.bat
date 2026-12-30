@echo off
setlocal
title Social Media App - Setup
cd /d "%~dp0"
echo ============================================
echo   Social Media App - first-time setup
echo ============================================
echo.
if not exist "app\app.py" goto notunzipped
if not exist "sql\1_DDL.sql" goto notunzipped

rem ---------- 1. Python ----------
echo [1/4] Checking Python...
call :findpython
if defined PY goto havepython
echo Python 3.11 or newer was not found. Installing Python 3.12...
winget install -e --id Python.Python.3.12 --scope user --accept-package-agreements --accept-source-agreements
call :findpython
if defined PY goto havepython
echo.
echo Could not install Python automatically. The download page will open.
echo Install it, tick "Add python.exe to PATH", then run Setup.bat again.
start "" "https://www.python.org/downloads/"
goto failed
:havepython
echo       OK

rem ---------- 2. Packages ----------
echo.
echo [2/4] Installing the Python packages...
%PY% -m pip install --disable-pip-version-check -q -r requirements.txt
if errorlevel 1 goto pipfailed
%PY% -c "import streamlit, pandas, mysql.connector, ollama, altair"
if errorlevel 1 goto pipfailed
echo       OK

rem ---------- 3. Database ----------
echo.
echo [3/4] Checking the database...
set "MYSQL="
for /d %%D in ("%ProgramFiles%\MySQL\MySQL Server *") do if exist "%%D\bin\mysql.exe" set "MYSQL=%%D\bin\mysql.exe"
if defined MYSQL goto havemysql
echo MySQL Server was not found. The download page will open.
echo Install MySQL Server 8, remember the root password you choose,
echo then run Setup.bat again.
start "" "https://dev.mysql.com/downloads/installer/"
goto failed
:havemysql
call :checkdb
if errorlevel 1 goto builddb
echo       OK, already set up. Your data was not changed.
goto ai

:builddb
echo.
echo The database needs to be created.
echo WARNING: if you already have a database named social_media,
echo it will be DELETED and rebuilt with the sample data.
set "ANSWER="
set /p "ANSWER=Type YES to continue: "
if /i not "%ANSWER%"=="YES" goto dbskipped
set "ALLSQL=%TEMP%\social_media_setup_%RANDOM%.sql"
type "sql\1_DDL.sql" > "%ALLSQL%"
echo.>> "%ALLSQL%"
type "sql\2_View_Procedure_Function_Trigger.sql" >> "%ALLSQL%"
echo.>> "%ALLSQL%"
type "sql\5_Future_Work.sql" >> "%ALLSQL%"
echo.>> "%ALLSQL%"
type "sql\readonly_user.sql" >> "%ALLSQL%"
echo.>> "%ALLSQL%"
type "sql\app_user.sql" >> "%ALLSQL%"
:askroot
echo.
echo Type your MySQL root password and press Enter. Nothing shows while you type.
"%MYSQL%" -h localhost -u root -p --default-character-set=utf8mb4 < "%ALLSQL%" > nul
if not errorlevel 1 goto dbbuilt
echo.
echo That did not work. Read the error above.
echo "Access denied" means a wrong password. "Can't connect" means MySQL is not running.
set "ANSWER="
set /p "ANSWER=Type R to try again, or press Enter to stop: "
if /i "%ANSWER%"=="R" goto askroot
del "%ALLSQL%"
goto failed
:dbbuilt
del "%ALLSQL%"
call :checkdb
if errorlevel 1 goto loginfailed
echo       OK
goto ai

rem ---------- 4. AI (optional) ----------
:ai
echo.
echo [4/4] AI assistant (optional)
echo It is a big download. The other pages work without it.
echo You can skip it if you will use a Gemini key instead. See README.txt.
set "ANSWER="
set /p "ANSWER=Set up the AI? Type Y for yes, or press Enter to skip: "
if /i not "%ANSWER%"=="Y" goto done
call :findollama
if not defined OLLAMA goto choosedrive
"%OLLAMA%" list 2>nul | "%SystemRoot%\System32\find.exe" "qwen2.5-coder:7b" >nul
if errorlevel 1 goto choosedrive
echo       OK, the AI model is already installed.
goto done

:choosedrive
set NEED=6
if not defined OLLAMA set NEED=10
call :freespace C CFREE
call :freespace D DFREE
echo.
echo Where should the AI be saved? It needs about %NEED% GB.
echo    C: drive - %CFREE% GB free
if defined DFREE echo    D: drive - %DFREE% GB free
if defined OLLAMA_MODELS echo    AI models are now saved in %OLLAMA_MODELS%
:askdrive
set "DRIVE="
if defined DFREE set /p "DRIVE=Type C or D, or press Enter to skip the AI: "
if not defined DFREE set /p "DRIVE=Type C, or press Enter to skip the AI: "
if not defined DRIVE goto done
set "DRIVE=%DRIVE:~0,1%"
if /i "%DRIVE%"=="C" goto driveC
if /i "%DRIVE%"=="D" if defined DFREE goto driveD
echo Please type one of the drives shown above.
goto askdrive
:driveC
set FREE=%CFREE%
set "NEWDIR=%USERPROFILE%\.ollama\models"
set "LOCATION="
goto checkspace
:driveD
set FREE=%DFREE%
set "NEWDIR=D:\OllamaModels"
set LOCATION=--location "D:\Ollama"
:checkspace
if %FREE% GEQ %NEED% goto setfolder
echo There is not enough free space on that drive. Choose another one.
goto askdrive

:setfolder
set "RESTART="
set "CURRENT=%OLLAMA_MODELS%"
if not defined CURRENT set "CURRENT=%USERPROFILE%\.ollama\models"
if /i "%CURRENT%"=="%NEWDIR%" goto folderset
setx OLLAMA_MODELS "%NEWDIR%" >nul
set "OLLAMA_MODELS=%NEWDIR%"
set RESTART=1
if defined OLLAMA echo Note: AI models you downloaded before stay in %CURRENT%
:folderset
echo The AI model will be saved in %NEWDIR%
if defined OLLAMA goto restartollama
echo Installing Ollama. This is a big download, please wait...
winget install -e --id Ollama.Ollama %LOCATION% --accept-package-agreements --accept-source-agreements
call :findollama
if defined OLLAMA goto restartollama
echo Could not install Ollama automatically. The download page will open.
echo Install it, then run Setup.bat again.
start "" "https://ollama.com/download"
goto aifailed

:restartollama
rem Ollama only notices a new model folder after it restarts.
if not defined RESTART goto haveollama
taskkill /f /im "ollama app.exe" >nul 2>nul
taskkill /f /im "ollama.exe" >nul 2>nul
start "" "%OLLAMADIR%\ollama app.exe"
ping -n 4 127.0.0.1 >nul
:haveollama
set TRIES=0
:waitollama
"%OLLAMA%" list >nul 2>nul
if not errorlevel 1 goto pull
if %TRIES%==0 if exist "%OLLAMADIR%\ollama app.exe" start "" "%OLLAMADIR%\ollama app.exe"
set /a TRIES+=1
if %TRIES% GTR 20 goto aifailed
ping -n 3 127.0.0.1 >nul
goto waitollama
:pull
echo Downloading the AI model (4.7 GB). This can take a while...
"%OLLAMA%" pull qwen2.5-coder:7b
if errorlevel 1 goto aifailed
echo       OK

:done
echo.
echo ============================================
echo   Setup finished. Double-click "Start App.bat" to open the app.
echo ============================================
pause
exit /b 0

rem ---------- Problems ----------
:notunzipped
echo Some files are missing. Right-click the zip file, choose "Extract All",
echo then run Setup.bat from the extracted folder.
goto failed
:pipfailed
echo The Python packages could not be installed. Check your internet and try again.
goto failed
:dbskipped
echo Nothing was changed. The app cannot work until the database is created.
goto failed
:loginfailed
echo The database was built, but the app could not log in to it.
echo If the accounts "viewer" or "social_app" existed before, they kept their old
echo passwords. Delete both accounts in MySQL Workbench, then run Setup.bat again.
goto failed
:aifailed
echo.
echo The AI was not set up, but the Dashboard and Manage data pages will work.
echo Run Setup.bat again later to retry the AI.
goto done
:failed
echo.
echo Setup is NOT finished.
pause
exit /b 1

rem ---------- Helpers ----------
:findpython
set "PY="
set "VERTEST=import sys; sys.exit(sys.version_info[:2] < (3, 11))"
python -c "%VERTEST%" >nul 2>nul
if not errorlevel 1 set "PY=python"
if defined PY exit /b 0
py -3 -c "%VERTEST%" >nul 2>nul
if not errorlevel 1 set "PY=py -3"
if defined PY exit /b 0
if exist "%LOCALAPPDATA%\Programs\Python\Python312\python.exe" set PY="%LOCALAPPDATA%\Programs\Python\Python312\python.exe"
exit /b 0

:findollama
set "OLLAMA="
for %%F in (ollama.exe) do if not "%%~$PATH:F"=="" set "OLLAMA=%%~$PATH:F"
if not defined OLLAMA if exist "%LOCALAPPDATA%\Programs\Ollama\ollama.exe" set "OLLAMA=%LOCALAPPDATA%\Programs\Ollama\ollama.exe"
if not defined OLLAMA if exist "D:\Ollama\ollama.exe" set "OLLAMA=D:\Ollama\ollama.exe"
if defined OLLAMA for %%F in ("%OLLAMA%") do set "OLLAMADIR=%%~dpF."
exit /b 0

:freespace
rem Sets the variable %2 to the free GB on hard drive %1. Leaves it empty if there is no such drive.
set "%2="
for /f %%A in ('powershell -NoProfile -Command "$d=New-Object IO.DriveInfo '%1'; if ($d.DriveType -eq 'Fixed') {[math]::Floor($d.AvailableFreeSpace/1GB)}" 2^>nul') do set "%2=%%A"
exit /b 0

:checkdb
rem Both app accounts must log in and see the tables, view, function and procedure.
set "MYSQL_PWD=viewer123"
"%MYSQL%" -h localhost -u viewer social_media -e "SELECT COUNT(*), GetEngagement(1) FROM user_summary; CALL GetUserStats(1);" >nul 2>nul
if errorlevel 1 goto checkbad
set "MYSQL_PWD=ChooseNewPassword1!"
"%MYSQL%" -h localhost -u social_app social_media -e "SELECT COUNT(*) FROM users;" >nul 2>nul
if errorlevel 1 goto checkbad
set "MYSQL_PWD="
exit /b 0
:checkbad
set "MYSQL_PWD="
exit /b 1
