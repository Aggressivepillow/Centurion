@echo off
rem Overwatch one-folder Start. Runs the verified script of the active build; see README.txt.
setlocal
set "OW=%~dp0"
set "CUR="
set /p CUR=<"%OW%current.txt"
if not exist "%OW%versions\%CUR%\tools\overwatch.ps1" (
  echo Overwatch folder is incomplete. Download it again from the GitHub Releases page.
  pause
  exit /b 1
)
"%SystemRoot%\System32\WindowsPowerShell\v1.0\powershell.exe" -NoProfile -ExecutionPolicy Bypass -File "%OW%versions\%CUR%\tools\overwatch.ps1" -Action Start
if errorlevel 1 pause
