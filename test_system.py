# -*- coding: utf-8 -*-
"""
RAG Auto-DC - End-to-End Validation Script
Tests: Config loading, Backend API, Persona cycling, Profile switching.
"""

import json
import os
import sys
import time
import io

# Fix Windows console encoding
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')

import requests

PROJECT_DIR = os.path.dirname(os.path.abspath(__file__))
CONFIG_PATH = os.path.join(PROJECT_DIR, "config.json")
API_URL = "http://localhost:8000"

PASS = "[PASS]"
FAIL = "[FAIL]"
WARN = "[WARN]"

results = []

def test(name, condition, detail=""):
    status = PASS if condition else FAIL
    results.append((status, name))
    line = f"  {status}  {name}"
    if detail:
        line += f"  ({detail})"
    print(line)
    return condition


def main():
    print("=" * 60)
    print("  RAG Auto-DC  -  System Validation")
    print("=" * 60)

    # --- 1. Config file ---
    print("\n--- Config ---")
    test("config.json exists", os.path.exists(CONFIG_PATH))

    if os.path.exists(CONFIG_PATH):
        with open(CONFIG_PATH, "r", encoding="utf-8") as f:
            cfg = json.load(f)

        test("Has 'profiles' key",       "profiles" in cfg)
        test("Has 'active_profile' key",  "active_profile" in cfg)

        profiles = cfg.get("profiles", {})
        test("At least 1 profile exists", len(profiles) >= 1,
             f"found {len(profiles)}")

        for pid, prof in profiles.items():
            print(f"\n  -- Profile: {pid} --")
            test(f"  [{pid}] has game_name",       "game_name" in prof, prof.get("game_name", ""))
            test(f"  [{pid}] has region",           "region" in prof,   str(prof.get("region", "")))
            test(f"  [{pid}] has persona",          "persona" in prof,  prof.get("persona", ""))
            test(f"  [{pid}] has death_keywords",   "death_keywords" in prof)
            test(f"  [{pid}] region has 4 values",  len(prof.get("region", [])) == 4)
            test(f"  [{pid}] has cooldown",         "cooldown" in prof, str(prof.get("cooldown", "")))
    else:
        print(f"  {WARN}  No config.json found - run the GUI first.\n")
        _summary()
        return

    # --- 2. Knowledge files ---
    print("\n--- Knowledge Base ---")
    knowledge_dir = os.path.join(PROJECT_DIR, "backend", "knowledge")
    if os.path.exists(knowledge_dir):
        files = [f for f in os.listdir(knowledge_dir) if f.endswith(".txt")]
        test("Knowledge dir exists", True)
        test("Has .txt lore files", len(files) > 0, f"found {len(files)} files")
        for fname in files:
            fpath = os.path.join(knowledge_dir, fname)
            size = os.path.getsize(fpath)
            test(f"  {fname}", size > 0, f"{size} bytes")
    else:
        test("Knowledge dir exists", False)

    # --- 3. Backend health ---
    print("\n--- Backend API ---")
    try:
        r = requests.get(f"{API_URL}/health", timeout=5)
        test("Backend /health responds", r.status_code == 200)
    except requests.ConnectionError:
        test("Backend is reachable", False, "Start with: python backend/main.py")
        print(f"\n  {WARN}  Skipping API tests (backend not running).\n")
        _summary()
        return

    # --- 4. Profiles endpoint ---
    try:
        r = requests.get(f"{API_URL}/profiles", timeout=5)
        data = r.json()
        test("/profiles returns data", r.status_code == 200 and len(data) > 0,
             f"{len(data)} profiles")
    except Exception as e:
        test("/profiles endpoint", False, str(e))

    # --- 5. Death endpoint with each persona ---
    print("\n--- Persona Tests ---")
    personas = ["sage", "grumpy", "bard", "tactician"]
    active = cfg.get("active_profile")
    game = cfg["profiles"].get(active, {}).get("game_name", "Test Game") if active else "Test Game"

    for p in personas:
        payload = {
            "death_count": 1,
            "game_name": game,
            "location": "Test Area",
            "persona": p
        }
        try:
            r = requests.post(f"{API_URL}/on_death", json=payload, timeout=15)
            if r.status_code == 200:
                msg = r.json().get("ai_message", "")[:80]
                test(f"Persona '{p}' responds", True, msg + "...")
            else:
                test(f"Persona '{p}' responds", False, f"HTTP {r.status_code}")
        except Exception as e:
            test(f"Persona '{p}' responds", False, str(e))
        time.sleep(1)

    # --- 6. Summary ---
    _summary()


def _summary():
    print("\n" + "=" * 60)
    passed = sum(1 for s, _ in results if s == PASS)
    failed = sum(1 for s, _ in results if s == FAIL)
    total  = len(results)
    print(f"  Results:  {passed}/{total} passed,  {failed} failed")
    if failed == 0:
        print(f"  {PASS}  ALL SYSTEMS GO - ready to stream!")
    else:
        print(f"  {FAIL}  Fix the issues above before going live.")
    print("=" * 60)


if __name__ == "__main__":
    main()
