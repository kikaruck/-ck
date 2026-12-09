@echo off
chcp 65001 >nul
cd /d "%~dp0"
echo 正在启动 艾星游科 · 小游戏运营助手...
start "" http://127.0.0.1:8080/
python server.py
pause
