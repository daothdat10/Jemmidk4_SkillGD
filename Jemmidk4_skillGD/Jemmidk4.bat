@echo off
setlocal
cd /d "%~dp0"
if not exist ".venv\Scripts\pythonw.exe" (
  echo [Jemmidk4] Lan dau chay: dang cai moi truong Python ...
  where py >nul 2>nul && (py -3 -m venv .venv) || (python -m venv .venv)
  if errorlevel 1 ( echo Khong tao duoc moi truong. Hay cai Python 3.10+ tu python.org roi chay lai. & pause & exit /b 1 )
  ".venv\Scripts\python.exe" -m pip install -q --upgrade pip
  ".venv\Scripts\python.exe" -m pip install -q -r requirements.txt
  if errorlevel 1 ( echo Cai thu vien that bai. Kiem tra Internet roi chay lai. & pause & exit /b 1 )
)
start "" ".venv\Scripts\pythonw.exe" app.py
endlocal
