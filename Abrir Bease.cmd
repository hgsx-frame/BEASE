@echo off
setlocal
set "HERE=%~dp0"
if exist "%HERE%python\Bease.exe" (
  start "" "%HERE%python\Bease.exe" "%HERE%Bease.py"
  exit /b 0
)
if exist "%HERE%python\pythonw.exe" (
  start "" "%HERE%python\pythonw.exe" "%HERE%Bease.py"
  exit /b 0
)
where py >nul 2>nul
if not errorlevel 1 (
  start "" py -3 "%HERE%Bease.py"
  exit /b 0
)
where pythonw >nul 2>nul
if not errorlevel 1 (
  start "" pythonw "%HERE%Bease.py"
  exit /b 0
)
where python >nul 2>nul
if not errorlevel 1 (
  start "" python "%HERE%Bease.py"
  exit /b 0
)
echo No se encontro Python. Vuelve a descomprimir el ZIP completo de Bease (incluye la carpeta python).
pause
endlocal
