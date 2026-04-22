import cv2
import numpy as np
import pyautogui
from PIL import Image

def get_mouse_pos():
    """Prints current mouse position to help find the MONITOR_REGION."""
    print("Move your mouse to the Top-Left of the 'YOU DIED' text and press Ctrl+C")
    try:
        while True:
            x, y = pyautogui.position()
            print(f"\rX: {x} Y: {y}  (Press Ctrl+C to stop)", end="")
    except KeyboardInterrupt:
        print("\n\nNow move your mouse to the Bottom-Right and press Ctrl+C again")
    
    try:
        while True:
            x, y = pyautogui.position()
            print(f"\rX: {x} Y: {y}  (Press Ctrl+C to stop)", end="")
    except KeyboardInterrupt:
        print("\nDone.")

def capture_and_save_sample():
    """Captures a screenshot of the current screen to help you pick colors."""
    print("\nCapturing a sample screen for calibration...")
    screenshot = pyautogui.screenshot()
    screenshot.save("sample_screen.png")
    print("Saved 'sample_screen.png'. Open this in Paint or Photoshop to find the exact RGB/HSV values of the death text.")

if __name__ == "__main__":
    print("--- Watcher Calibration Tool ---")
    print("1. Find Coordinates")
    print("2. Capture Sample Screenshot")
    choice = input("Select (1/2): ")
    
    if choice == "1":
        get_mouse_pos()
    else:
        capture_and_save_sample()
