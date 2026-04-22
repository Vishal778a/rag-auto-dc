# RAG Auto-DC  ⚔  AI Game Death Counter

A **production-ready**, multi-game death counter with AI-powered responses for live streaming.

## Quick Start

### 1. Install Dependencies

**System Requirement (Windows):** For OCR (reading text on screen), you must install [Tesseract OCR for Windows](https://github.com/UB-Mannheim/tesseract/wiki). Install it to the default directory (`C:\Program Files\Tesseract-OCR`).

```powershell
pip install fastapi uvicorn langchain langchain-community langchain-openai chromadb python-dotenv pydantic customtkinter pyautogui opencv-python numpy requests pytesseract Pillow
```

### 2. Set Your OpenAI Key
Create `backend/.env`:
```
OPENAI_API_KEY=sk-your-key-here
```

### 3. Launch the GUI
```powershell
python gui/main_gui.py
```

## How to Use

### Step 1: Create a Game Profile
1. Open the GUI → click **🎮 Game Profiles**
2. Click **＋ New Profile**
3. Enter:
   - **Game Name**: e.g. "Elden Ring"
   - **Persona**: Choose from Sage, Grumpy, Bard, Tactician
   - **Death Keywords**: The text that appears on death (e.g. "YOU DIED")
4. Click **Select Region** → draw a box on your screen where the death text appears
5. Click **Capture Template** → draw a box around the death text to save a reference image
6. Click **Save**

### Step 2: Add Game Knowledge (Lore)
1. In the GUI → click **📚 Manage Lore**
2. Click **＋ Add Lore File** and select `.txt` files with game tips, boss guides, etc.

### Step 3: Start the Backend
```powershell
cd backend
python main.py
```

### Step 4: Start the Watcher
Either:
- Click **▶ Launch Watcher** in the GUI, or
- Run manually:
```powershell
cd watcher
python death_detector.py
```

### Step 5: Validate Everything
```powershell
python test_system.py
```

## Project Structure
```
RAG_Auto_DC/
├── config.json              ← Shared config (profiles, regions, settings)
├── templates/               ← Saved death-screen template images
├── test_system.py           ← End-to-end validation script
│
├── gui/
│   └── main_gui.py          ← Control Panel (profiles, calibration, lore mgmt)
│
├── backend/
│   ├── main.py              ← FastAPI server
│   ├── rag_engine.py        ← LangChain RAG + persona engine
│   ├── .env                 ← Your OPENAI_API_KEY
│   └── knowledge/           ← Drop game guides/lore here (.txt files)
│
├── watcher/
│   └── death_detector.py    ← Screen monitor (OCR + template matching)
│
└── streamerbot/
    └── streamerbot_setup.md ← Streamer.bot integration guide
```

## Personas

| Persona     | Style                                         |
|-------------|-----------------------------------------------|
| 🧙 Sage      | Wise, cryptic, helpful                        |
| 😤 Grumpy    | Snarky, insulting, but technically correct    |
| 🎶 Bard      | Dramatic, epic, sees glory in every death     |
| 🎯 Tactician | Cold data, frame-perfect strategy, no emotion |

## Multi-Game Profiles
Switch between games instantly:
- Each profile stores its own screen region, death keywords, template, persona, and death count
- Click **Set Active** on any profile to switch
- The watcher automatically reads the active profile on launch
