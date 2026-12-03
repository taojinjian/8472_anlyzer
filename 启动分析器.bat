@echo off
rem SFF-8472 写码文件分析器 — 免控制台启动
start "" pythonw "%~dp0gui_app.py" %*
