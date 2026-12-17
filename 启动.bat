@echo off
chcp 65001 >nul 2>&1
cd /d "%~dp0"

where py >nul 2>&1
if errorlevel 1 (
    powershell -NoProfile -Command "Add-Type -AssemblyName System.Windows.Forms; [System.Windows.Forms.MessageBox]::Show('未检测到 Python。请安装 Python 3.12（64 位）并勾选 Add python.exe to PATH。','奶块后台上号器')"
    goto :eof
)

py -3.12 -c "import PySide6, win32gui, requests, Crypto, ddddocr" >nul 2>&1
if errorlevel 1 (
    powershell -NoProfile -Command "Add-Type -AssemblyName System.Windows.Forms; [System.Windows.Forms.MessageBox]::Show('依赖未安装或缺少 ddddocr。请先双击「安装依赖.bat」。','奶块后台上号器')"
    goto :eof
)

start "" pyw -3.12 "%~dp0main.py"
