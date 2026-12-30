@echo off
setlocal DisableDelayedExpansion
set "PYTHONDONTWRITEBYTECODE=1"
set "OLYMPUS_ENTRY=%~dp0olympus_cli.py"
if not exist "%OLYMPUS_ENTRY%" goto missing_checkout
if defined OLYMPUS_PYTHON goto use_custom_python
where py >nul 2>nul
if errorlevel 1 goto use_python
(goto) 2>nul & py -3 -B "%OLYMPUS_ENTRY%" %*

:use_python
where python >nul 2>nul
if errorlevel 1 goto missing_python
(goto) 2>nul & python -B "%OLYMPUS_ENTRY%" %*

:use_custom_python
(goto) 2>nul & "%OLYMPUS_PYTHON%" -B "%OLYMPUS_ENTRY%" %*

:missing_checkout
echo Olympus CLI checkout entrypoint is missing. 1>&2
exit /b 3

:missing_python
echo Olympus requires Python 3.11 or newer. 1>&2
exit /b 3
