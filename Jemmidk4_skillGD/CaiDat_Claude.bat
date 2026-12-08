@echo off
setlocal
cd /d "%~dp0"
where claude >nul 2>nul || (echo Chua co lenh "claude". Cai Claude Code CLI truoc roi chay lai. & pause & exit /b 1)
if not exist ".venv\Scripts\python.exe" (echo Hay chay Jemmidk4.bat truoc de cai thu vien. & pause & exit /b 1)
call claude mcp add jemmidk4 --scope user -- "%~dp0.venv\Scripts\python.exe" "%~dp0mcp_server.py"
set "DST=%USERPROFILE%\.claude\skills"
xcopy /e /i /y "skill\jemmidk4-agent" "%DST%\jemmidk4-agent" >nul
for %%s in (jemmidk4-level-analyst jemmidk4-gdd-builder jemmidk4-unity-extractor) do xcopy /e /i /y "skills\%%s" "%DST%\%%s" >nul
echo Xong. Mo lai Claude Code.
pause
