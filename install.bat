@echo off
setlocal EnableExtensions EnableDelayedExpansion
set "SCRIPT_DIR=%~dp0"
set "ROOT=%LOCALAPPDATA%\Programs\InfoTelix"
set "BIN=%LOCALAPPDATA%\InfoTelix-bin"
set "FLAG=%TEMP%\infotelix_step.flag"
set "LOG=%TEMP%\infotelix_install.log"
if /I "%~1"=="--task" goto :run_task

rem ---------- Couleurs et animation (console Windows 10+) ----------
for /F %%a in ('echo prompt $E ^| cmd') do set "ESC=%%a"
for /F %%a in ('copy /Z "%~f0" nul') do set "CR=%%a"
set "YEL=!ESC![93m" & set "GRN=!ESC![92m" & set "CYA=!ESC![96m" & set "RED=!ESC![91m" & set "GRY=!ESC![90m" & set "RST=!ESC![0m"
set "FR=|/-\"
set "TOTAL=7" & set "CURRENT=0"
del "%LOG%" >nul 2>nul

rem ---------- Banniere ----------
echo !ESC![2J
echo.
if exist "%SCRIPT_DIR%logo.txt" (
  set "N=0"
  for /F "usebackq delims=" %%L in ("%SCRIPT_DIR%logo.txt") do (
    set "COL=!CYA!"
    if !N! LEQ 2 set "COL=!YEL!"
    if !N! EQU 3 set "COL=!GRN!"
    if !N! EQU 0 set "COL=!GRY!"
    set "LINE=%%L"
    echo !COL!!LINE!!RST!
    set /a N+=1
    ping -n 1 -w 70 192.0.2.1 >nul 2>&1
  )
) else (
  echo !YEL!INFO TELIX CLI!RST!
)
echo.
echo   Installation du client Minitel / Videotex
echo.

rem ---------- Verifications ----------
set "PYCMD="
where py >nul 2>nul && set "PYCMD=py -3"
if not defined PYCMD where python >nul 2>nul && set "PYCMD=python"
if not defined PYCMD (
  echo !RED!ERREUR : Python 3.9 ou superieur est requis.!RST!
  echo Telechargez-le sur https://www.python.org/downloads/
  goto :end_fail
)
if not exist "%SCRIPT_DIR%pyproject.toml" (
  echo !RED!ERREUR : pyproject.toml introuvable. Extrayez tout le ZIP avant de lancer install.bat.!RST!
  goto :end_fail
)

rem ---------- Etapes ----------
call :step "Verification de Python"                         task_python   || goto :fail
call :step "Copie des fichiers"                             task_copy     || goto :fail
call :step "Creation de l'environnement virtuel (venv)"     task_venv     || goto :fail
call :step "Mise a jour de pip"                             task_pip      || goto :fail
call :step "Installation d'Info Telix et des dependances"   task_install  || goto :fail
call :step "Creation de la commande infotelix"              task_launcher || goto :fail
call :step "Verification de l'installation"                 task_check    || goto :fail

echo.
set /p ANSWER=  Creer un raccourci sur le bureau ? (Oui/Non) 
if /I "%ANSWER%"=="Oui" powershell -NoProfile -ExecutionPolicy Bypass -Command "$s=(New-Object -ComObject WScript.Shell).CreateShortcut([Environment]::GetFolderPath('Desktop')+'\Info Telix.lnk'); $s.TargetPath='%BIN%\infotelix.cmd'; $s.WorkingDirectory='%ROOT%'; $s.Save()"
if /I "%ANSWER%"=="O" powershell -NoProfile -ExecutionPolicy Bypass -Command "$s=(New-Object -ComObject WScript.Shell).CreateShortcut([Environment]::GetFolderPath('Desktop')+'\Info Telix.lnk'); $s.TargetPath='%BIN%\infotelix.cmd'; $s.WorkingDirectory='%ROOT%'; $s.Save()"

echo.
echo !CYA!      +---------------------+!RST!
echo !CYA!      : +-----------------+ :!RST!
echo !CYA!      : :  3615 INFOTELIX : :!RST!
echo !CYA!      : :  _              : :!RST!
echo !CYA!      : +-----------------+ :!RST!
echo !CYA!      +---------------------+!RST!
echo.
echo   !GRN!Installation terminee.!RST! Ouvrez un nouveau terminal puis tapez !YEL!infotelix!RST!
echo.
pause
exit /b 0

:fail
echo.
echo !RED!Echec de l'installation. Dernieres lignes du journal ^(%LOG%^) :!RST!
powershell -NoProfile -Command "Get-Content -Tail 15 '%LOG%'"
:end_fail
echo.
pause
exit /b 1

rem =====================================================================
rem  :step "libelle" nom_tache  -> lance la tache en arriere-plan + spinner
rem =====================================================================
:step
set /a CURRENT+=1
set "LABEL=%~1"
del "%FLAG%" >nul 2>nul
start "" /b cmd /c ""%~f0" --task %~2 >>"%LOG%" 2>&1"
set /a I=0
:wait
if exist "%FLAG%" goto :waitdone
set /a K=I %% 4
for %%k in (!K!) do <nul set /p "=  !YEL!!FR:~%%k,1!!RST! !LABEL!!CR!"
set /a I+=1
ping -n 1 -w 100 192.0.2.1 >nul 2>&1
goto :wait
:waitdone
set "RC=1"
set /p RC=<"%FLAG%"
<nul set /p "=!ESC![2K!CR!"
if "!RC!"=="0" (
  echo   !GRN![OK]!RST! !LABEL!
) else (
  echo   !RED![ECHEC]!RST! !LABEL!
  exit /b 1
)
set /a FILLED=CURRENT*28/TOTAL
set "BAR="
for /L %%i in (1,1,28) do (
  if %%i LEQ !FILLED! (set "BAR=!BAR!#") else (set "BAR=!BAR!-")
)
echo   !CYA![!BAR!]!RST! !CURRENT!/!TOTAL!
exit /b 0

rem =====================================================================
rem  Taches (executees dans un processus enfant)
rem =====================================================================
:run_task
call :%~2
>"%FLAG%" echo !errorlevel!
exit /b

:task_python
%PYCMD% --version
exit /b %errorlevel%

:task_copy
if not exist "%ROOT%" mkdir "%ROOT%"
xcopy "%SCRIPT_DIR%*" "%ROOT%\" /E /I /Y >nul
exit /b %errorlevel%

:task_venv
%PYCMD% -m venv "%ROOT%\venv"
exit /b %errorlevel%

:task_pip
"%ROOT%\venv\Scripts\python.exe" -m pip install --upgrade pip
exit /b %errorlevel%

:task_install
"%ROOT%\venv\Scripts\python.exe" -m pip install "%ROOT%"
exit /b %errorlevel%

:task_launcher
if not exist "%BIN%" mkdir "%BIN%"
(
  echo @echo off
  echo "%ROOT%\venv\Scripts\infotelix.exe" %%*
) > "%BIN%\infotelix.cmd"
powershell -NoProfile -ExecutionPolicy Bypass -Command "$p=[Environment]::GetEnvironmentVariable('Path','User'); if (($p -split ';') -notcontains '%BIN%') { [Environment]::SetEnvironmentVariable('Path', (($p.TrimEnd(';') + ';%BIN%').Trim(';')), 'User') }"
exit /b %errorlevel%

:task_check
"%ROOT%\venv\Scripts\infotelix.exe" --version
exit /b %errorlevel%
