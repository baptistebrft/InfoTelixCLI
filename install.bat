@echo off
rem Installation d'Info Telix depuis les sources (Windows).
setlocal
cd /d "%~dp0"

where py >nul 2>nul
if %errorlevel%==0 (set PY=py -3) else (set PY=python)
%PY% -c "import sys; sys.exit(sys.version_info < (3, 9))" 2>nul
if errorlevel 1 (
    echo Python 3.9 ou plus recent est requis : https://www.python.org/downloads/
    pause
    exit /b 1
)

echo Creation de l'environnement Python...
%PY% -m venv .venv || goto :error
".venv\Scripts\python.exe" -m pip install --quiet --upgrade pip
echo Installation des dependances (Qt)...
".venv\Scripts\python.exe" -m pip install --quiet . || goto :error

echo Creation du raccourci dans le menu Demarrer...
powershell -NoProfile -ExecutionPolicy Bypass -Command ^
  "$s = (New-Object -ComObject WScript.Shell).CreateShortcut([Environment]::GetFolderPath('Programs') + '\Info Telix.lnk');" ^
  "$s.TargetPath = '%CD%\.venv\Scripts\pythonw.exe'; $s.Arguments = '-m infotelix';" ^
  "$s.WorkingDirectory = '%CD%'; $s.Save()"

echo.
echo Info Telix est installe : menu Demarrer, "Info Telix".
pause
exit /b 0

:error
echo L'installation a echoue.
pause
exit /b 1
