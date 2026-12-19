@echo off
setlocal EnableExtensions
REM A modifier apres publication du depot.
set "GITHUB_REPO_URL=https://github.com/baptistebrft/InfoTelixCLI"

echo === Installation Info Telix CLI ===
where py >nul 2>nul
if errorlevel 1 (
  echo ERREUR : Python 3 est requis. Installez Python 3.9+ depuis python.org.
  exit /b 1
)
if "%GITHUB_REPO_URL%"=="" (
  echo ERREUR : renseignez GITHUB_REPO_URL dans install.bat avant publication.
  exit /b 1
)
set "ROOT=%LOCALAPPDATA%\Programs\InfoTelix"
set "BIN=%LOCALAPPDATA%\InfoTelix-bin"
set "TMP=%TEMP%\InfoTelix-install-%RANDOM%"
mkdir "%TMP%" 2>nul
powershell -NoProfile -ExecutionPolicy Bypass -Command ^
  "$u='%GITHUB_REPO_URL%'.TrimEnd('/') + '/archive/refs/heads/main.zip';" ^
  "Invoke-WebRequest -UseBasicParsing -Uri $u -OutFile '%TMP%\project.zip';" ^
  "Expand-Archive -Force '%TMP%\project.zip' '%TMP%\unpack';" ^
  "$d=Get-ChildItem '%TMP%\unpack' -Directory | Select-Object -First 1;" ^
  "if (-not (Test-Path (Join-Path $d.FullName 'pyproject.toml'))) { throw 'Archive GitHub invalide' };" ^
  "New-Item -ItemType Directory -Force '%ROOT%' | Out-Null;" ^
  "Copy-Item -Path (Join-Path $d.FullName '*') -Destination '%ROOT%' -Recurse -Force"
if errorlevel 1 (
  echo ERREUR : telechargement ou extraction impossible.
  rmdir /s /q "%TMP%" 2>nul
  exit /b 1
)
py -3 -m venv "%ROOT%\venv"
if errorlevel 1 goto :fail
"%ROOT%\venv\Scripts\python.exe" -m pip install --upgrade pip
"%ROOT%\venv\Scripts\python.exe" -m pip install "%ROOT%"
if errorlevel 1 goto :fail
mkdir "%BIN%" 2>nul
(
  echo @echo off
  echo "%ROOT%\venv\Scripts\infotelix.exe" %%*
) > "%BIN%\infotelix.cmd"
powershell -NoProfile -ExecutionPolicy Bypass -Command "$p=[Environment]::GetEnvironmentVariable('Path','User'); if (($p -split ';') -notcontains '%BIN%') { [Environment]::SetEnvironmentVariable('Path', (($p.TrimEnd(';') + ';%BIN%').Trim(';')), 'User') }"
echo Commande installee : infotelix
set /p ANSWER=Voulez-vous creer un raccourci Info Telix sur le bureau ? (Oui/Non) 
if /I "%ANSWER%"=="Oui" (
  powershell -NoProfile -ExecutionPolicy Bypass -Command ^
    "$s=(New-Object -ComObject WScript.Shell).CreateShortcut([Environment]::GetFolderPath('Desktop')+'\Info Telix.lnk');" ^
    "$s.TargetPath='%BIN%\infotelix.cmd'; $s.WorkingDirectory='%ROOT%'; $s.Save()"
)
rmdir /s /q "%TMP%" 2>nul
echo Installation terminee. Ouvrez un nouveau terminal puis tapez infotelix.
echo Desinstallation : supprimez "%ROOT%", "%BIN%" et le raccourci eventuel.
exit /b 0

:fail
echo ERREUR : installation Python ou dependances impossible.
rmdir /s /q "%TMP%" 2>nul
exit /b 1
