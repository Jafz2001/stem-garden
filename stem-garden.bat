@echo off
rem Launcher for Windows: installs what is missing the first time and passes the command on.
rem With a double click, it opens the page.
setlocal
set "ROOT=%~dp0"
set "VENV=%ROOT%.venv"
set "PY=%VENV%\Scripts\python.exe"
fc /b "%ROOT%pyproject.toml" "%VENV%\ready" >nul 2>&1 || call :install || goto :end
"%PY%" -m stem_garden %*

:end
set "CODE=%errorlevel%"
rem With a double click, the window waits so that the error can be read.
if "%~1"=="" if not "%CODE%"=="0" pause
exit /b %CODE%

:install
echo Setting up Stem Garden, first time only. This downloads 4 to 6 GB... 1>&2
set "UV=%ROOT%.uv\uv.exe"
for /f "delims=" %%U in ('where uv 2^>nul') do set "UV=%%U"
if not exist "%UV%" (
  set "UV_UNMANAGED_INSTALL=%ROOT%.uv"
  rem Opened from PowerShell 7, it inherits a module path that PowerShell 5 cannot use.
  set "PSModulePath="
  powershell -NoProfile -ExecutionPolicy Bypass -Command "irm https://astral.sh/uv/install.ps1 | iex" 1>&2 || exit /b 1
)
rem Without the mark, an install was cut off half way: what it left cannot be repaired.
if not exist "%VENV%\ready" (
  if exist "%VENV%" rmdir /s /q "%VENV%"
  "%UV%" venv -q --python 3.12 "%VENV%" || exit /b 1
)
if exist "%VENV%\ready" del "%VENV%\ready"
"%UV%" pip install --python "%PY%" --torch-backend auto -e "%ROOT%." || exit /b 1
copy /y "%ROOT%pyproject.toml" "%VENV%\ready" >nul
"%PY%" -m stem_garden models || echo Any missing model will be downloaded when it is needed. 1>&2
exit /b 0
