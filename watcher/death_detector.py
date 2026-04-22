"""
RAG Auto-DC — Death Detector (Watcher)
Monitors a screen region for death text using OCR + template matching.
Reads its configuration from the shared config.json (written by the GUI).
"""

import json
import cv2
import numpy as np
import pyautogui
import time
import requests
import os
import sys

# ── Paths ──────────────────────────────────────────────────────
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
PROJECT_DIR = os.path.dirname(BASE_DIR)
CONFIG_PATH = os.path.join(PROJECT_DIR, "config.json")

# ── Config ─────────────────────────────────────────────────────
def load_config():
    """Load the shared config file and return the active profile."""
    if not os.path.exists(CONFIG_PATH):
        print("[ERROR] config.json not found. Run the GUI first to create a profile.")
        sys.exit(1)

    with open(CONFIG_PATH, "r") as f:
        cfg = json.load(f)

    active_id = cfg.get("active_profile")
    if not active_id or active_id not in cfg.get("profiles", {}):
        print("[ERROR] No active profile set. Open the GUI and activate a profile.")
        sys.exit(1)

    profile = cfg["profiles"][active_id]
    return cfg, active_id, profile


def save_death_count(cfg, profile_id, new_count):
    """Persist the updated death count back to config.json."""
    cfg["profiles"][profile_id]["death_count"] = new_count
    with open(CONFIG_PATH, "w") as f:
        json.dump(cfg, f, indent=4)


# ── OCR Detection ─────────────────────────────────────────────
def try_import_tesseract():
    """Attempt to import pytesseract — graceful fallback if missing."""
    try:
        import pytesseract
        # Try common install paths on Windows
        for path in [
            r"C:\Program Files\Tesseract-OCR\tesseract.exe",
            r"C:\Program Files (x86)\Tesseract-OCR\tesseract.exe",
        ]:
            if os.path.exists(path):
                pytesseract.pytesseract.tesseract_cmd = path
                break
        return pytesseract
    except ImportError:
        return None


def check_for_death_ocr(frame, keywords, pytesseract):
    """Read text on screen via OCR and check against keywords."""
    if pytesseract is None:
        return False

    try:
        gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
        _, thresh = cv2.threshold(gray, 150, 255, cv2.THRESH_BINARY_INV)
        text = pytesseract.image_to_string(thresh).upper()

        for kw in keywords:
            if kw.upper() in text:
                return True
    except Exception as e:
        print(f"[OCR WARN] {e}")

    return False


# ── Template Detection ────────────────────────────────────────
def check_for_death_template(frame, template_path):
    """Match a saved template image against the current frame."""
    if not template_path or not os.path.exists(template_path):
        return False

    try:
        template = cv2.imread(template_path, 0)
        if template is None:
            return False
        gray_frame = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)

        res = cv2.matchTemplate(gray_frame, template, cv2.TM_CCOEFF_NORMED)
        threshold = 0.75
        loc = np.where(res >= threshold)
        return len(loc[0]) > 0
    except Exception as e:
        print(f"[TEMPLATE WARN] {e}")
        return False


# ── Main Loop ──────────────────────────────────────────────────
def main():
    cfg, profile_id, profile = load_config()

    game_name     = profile.get("game_name", "Unknown Game")
    region        = tuple(profile.get("region", [0, 0, 100, 100]))
    persona       = profile.get("persona", "sage")
    keywords      = profile.get("death_keywords", ["YOU DIED"])
    cooldown      = profile.get("cooldown", 10)
    template_path = profile.get("template_image")
    death_count   = profile.get("death_count", 0)
    backend_url   = cfg.get("backend_url", "http://localhost:8000")

    pytesseract = try_import_tesseract()

    # Validate we have at least one detection method
    has_ocr = pytesseract is not None
    has_template = template_path and os.path.exists(template_path)

    if not has_ocr and not has_template:
        print("=" * 60)
        print("[WARNING] No detection method available!")
        print("  - Install Tesseract OCR for text detection")
        print("  - Or capture a template image via the GUI")
        print("=" * 60)
        print("Running in template-only mode (will not detect anything)")

    print("=" * 60)
    print(f"  RAG Auto-DC  ·  Death Watcher")
    print(f"  Game:       {game_name}")
    print(f"  Persona:    {persona}")
    print(f"  Region:     {region}")
    print(f"  Keywords:   {keywords}")
    print(f"  Cooldown:   {cooldown}s")
    print(f"  OCR:        {'✓ Available' if has_ocr else '✗ Not installed'}")
    print(f"  Template:   {'✓ ' + template_path if has_template else '✗ None'}")
    print(f"  Deaths so far: {death_count}")
    print("=" * 60)
    print("Watching...  (Press Ctrl+C to stop)\n")

    try:
        while True:
            # Capture the screen region
            try:
                screenshot = pyautogui.screenshot(region=region)
            except Exception as e:
                print(f"[SCREEN ERROR] Bad region {region}: {e}")
                time.sleep(3)
                continue

            frame = np.array(screenshot)
            frame = cv2.cvtColor(frame, cv2.COLOR_RGB2BGR)

            # Check both methods
            detected = False
            if has_template:
                detected = check_for_death_template(frame, template_path)
            if not detected and has_ocr:
                detected = check_for_death_ocr(frame, keywords, pytesseract)

            if detected:
                death_count += 1
                timestamp = time.strftime("%H:%M:%S")
                print(f"[{timestamp}] ☠  DEATH #{death_count} DETECTED!")

                # Persist the count
                save_death_count(cfg, profile_id, death_count)

                # Notify the RAG backend
                try:
                    payload = {
                        "death_count": death_count,
                        "game_name": game_name,
                        "location": "In-Game",
                        "last_action": "Playing",
                        "persona": persona,
                    }
                    resp = requests.post(
                        f"{backend_url}/on_death", json=payload, timeout=10
                    )
                    if resp.status_code == 200:
                        data = resp.json()
                        print(f"    🧠 AI says: {data.get('ai_message', '...')}")
                    else:
                        print(f"    [API {resp.status_code}] {resp.text[:200]}")
                except requests.ConnectionError:
                    print("    [WARN] Backend not running — skipping AI response.")
                except Exception as e:
                    print(f"    [API ERROR] {e}")

                # Cooldown to avoid re-counting the same death
                print(f"    Cooling down for {cooldown}s...")
                time.sleep(cooldown)
            else:
                time.sleep(0.5)

    except KeyboardInterrupt:
        print(f"\nStopped.  Total deaths this session: {death_count}")


if __name__ == "__main__":
    main()
