@echo off
echo ===================================================
echo RAG Auto-DC Installer
echo ===================================================

echo [1/3] Creating virtual environment...
python -m venv venv
call venv\Scripts\activate.bat

echo [2/3] Installing Python dependencies...
python -m pip install --upgrade pip
pip install fastapi uvicorn langchain langchain-community langchain-openai chromadb python-dotenv pydantic customtkinter pyautogui opencv-python numpy requests pytesseract Pillow

echo [3/3] Checking for Tesseract OCR...
if exist "C:\Program Files\Tesseract-OCR\tesseract.exe" (
    echo Tesseract OCR is already installed.
) else if exist "C:\Program Files (x86)\Tesseract-OCR\tesseract.exe" (
    echo Tesseract OCR is already installed.
) else (
    echo Tesseract OCR not found. Downloading the installer...
    curl -L -o tesseract_installer.exe https://github.com/UB-Mannheim/tesseract/releases/download/v5.3.3.20231005/tesseract-ocr-w64-setup-5.3.3.20231005.exe
    echo.
    echo ===============================================================
    echo Running Tesseract OCR installer...
    echo IMPORTANT: Please proceed through the installation wizard and 
    echo leave the installation path as default (C:\Program Files\Tesseract-OCR)
    echo ===============================================================
    start /wait "" tesseract_installer.exe
    del tesseract_installer.exe
)

echo.
echo ===================================================
echo Installation Complete!
echo Double-click 'launch_gui.bat' to start the app.
echo ===================================================
pause
