@echo off
rem aidlc launcher for Windows cmd.exe. Needs Python 3.9+ on PATH (py launcher or python). Shell-based gates need Git Bash.
setlocal
set "AIDLC_DIR=%~dp0"
where py >nul 2>nul && (py -3 "%AIDLC_DIR%.aidlc\cli\aidlc.py" %* & exit /b %ERRORLEVEL%)
python "%AIDLC_DIR%.aidlc\cli\aidlc.py" %*
exit /b %ERRORLEVEL%
