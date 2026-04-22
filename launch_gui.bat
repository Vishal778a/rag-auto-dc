@echo off
cd /d "%~dp0"
echo Starting RAG Auto-DC GUI...
if exist "venv\Scripts\activate.bat" (
    call venv\Scripts\activate.bat
)
python gui\main_gui.py
pause
