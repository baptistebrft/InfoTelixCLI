@echo off
setlocal EnableExtensions
set "SCRIPT_DIR=%~dp0"
set "ROOT=%LOCALAPPDATA%\Programs\InfoTelix"
set "BIN=%LOCALAPPDATA%\InfoTelix-bin"

where py >nul 2>nul
if errorlevel 1 (
  echo ERREUR : Python 3.9 ou superieur est requis.
  exit /b 1
)
if not exist "%SCRIPT_DIR%pyproject.toml" (
  echo ERREUR : pyproject.toml introuvable. Extrayez tout le ZIP avant de lancer install.bat.
  exit /b 1
)

if not exist "%ROOT%" mkdir "%ROOT%"
xcopy "%SCRIPT_DIR%*" "%ROOT%\" /E /I /Y >nul
py -3 -m venv "%ROOT%\venv"
if errorlevel 1 goto :fail
"%ROOT%\venv\Scripts\python.exe" -m pip install --upgrade pip
"%ROOT%\venv\Scripts\python.exe" -m pip install "%ROOT%"
if errorlevel 1 goto :fail

if not exist "%BIN%" mkdir "%BIN%"
(
  echo @echo off
  echo "%ROOT%\venv\Scripts\infotelix.exe" %%*
) > "%BIN%\infotelix.cmd"
powershell -NoProfile -ExecutionPolicy Bypass -Command "$p=[Environment]::GetEnvironmentVariable('Path','User'); if (($p -split ';') -notcontains '%BIN%') { [Environment]::SetEnvironmentVariable('Path', (($p.TrimEnd(';') + ';%BIN%').Trim(';')), 'User') }"
echo Installation terminee. Ouvrez un nouveau terminal puis tapez infotelix.
set /p ANSWER=Creer un raccourci sur le bureau ? (Oui/Non) 
if /I "%ANSWER%"=="Oui" powershell -NoProfile -ExecutionPolicy Bypass -Command "$s=(New-Object -ComObject WScript.Shell).CreateShortcut([Environment]::GetFolderPath('Desktop')+'\Info Telix.lnk'); $s.TargetPath='%BIN%\infotelix.cmd'; $s.WorkingDirectory='%ROOT%'; $s.Save()"
exit /b 0

:fail
echo ERREUR : installation Python ou dependances impossible.
exit /b 1
