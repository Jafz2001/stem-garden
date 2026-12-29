@echo off
rem Lanzador para Windows: instala lo que falta la primera vez y pasa la orden. Con doble clic, abre la interfaz.
setlocal
set "RAIZ=%~dp0"
set "VENV=%RAIZ%.venv"
set "PY=%VENV%\Scripts\python.exe"
fc /b "%RAIZ%pyproject.toml" "%VENV%\listo" >nul 2>&1 || call :instalar || goto :fin
"%PY%" -m stems %*

:fin
set "CODIGO=%errorlevel%"
rem Con doble clic, la ventana espera para que se alcance a leer el error.
if "%~1"=="" if not "%CODIGO%"=="0" pause
exit /b %CODIGO%

:instalar
echo Preparando Stems, solo la primera vez. Baja entre 3 y 5 GB... 1>&2
set "UV=%RAIZ%.uv\uv.exe"
for /f "delims=" %%U in ('where uv 2^>nul') do set "UV=%%U"
if not exist "%UV%" (
  set "UV_UNMANAGED_INSTALL=%RAIZ%.uv"
  rem Abierto desde PowerShell 7, hereda una ruta de modulos que PowerShell 5 no entiende.
  set "PSModulePath="
  powershell -NoProfile -ExecutionPolicy Bypass -Command "irm https://astral.sh/uv/install.ps1 | iex" 1>&2 || exit /b 1
)
if not exist "%PY%" ( "%UV%" venv -q --python 3.12 "%VENV%" || exit /b 1 )
"%UV%" pip install --python "%PY%" --torch-backend auto -e "%RAIZ%." || exit /b 1
copy /y "%RAIZ%pyproject.toml" "%VENV%\listo" >nul
"%PY%" -m stems modelos || echo Los modelos que faltan se bajan al usarlos. 1>&2
exit /b 0
