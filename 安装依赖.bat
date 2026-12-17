@echo off
chcp 65001 >nul 2>&1
cd /d "%~dp0"
echo 正在安装 / 更新依赖（ddddocr 较大，请耐心等待）...
echo.
py -3.12 -m pip install --upgrade pip
py -3.12 -m pip install -r requirements.txt
echo.
if errorlevel 1 (
    echo 安装失败，请检查网络后重试。
) else (
    echo 安装完成，双击「启动.bat」即可使用。
)
pause
