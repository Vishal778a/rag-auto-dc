"""
RAG Auto-DC — Backend (FastAPI)
The "Brain" that connects the watcher to RAG + LLM + Streamer.bot.
"""

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
from typing import Optional, List
import uvicorn
import requests
import json
import os

# ── Config ─────────────────────────────────────────────────────
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
PROJECT_DIR = os.path.dirname(BASE_DIR)
CONFIG_PATH = os.path.join(PROJECT_DIR, "config.json")

def load_global_config():
    if os.path.exists(CONFIG_PATH):
        with open(CONFIG_PATH, "r") as f:
            return json.load(f)
    return {}

global_cfg = load_global_config()
STREAMERBOT_URL = global_cfg.get("streamerbot_url", "http://localhost:8080/execute")

# ── RAG Brain ──────────────────────────────────────────────────
from rag_engine import GameBrain

brain = GameBrain(knowledge_dir=os.path.join(BASE_DIR, "knowledge"))

# ── FastAPI ────────────────────────────────────────────────────
app = FastAPI(
    title="RAG Auto-DC Brain",
    description="AI-powered game death counter backend with RAG",
    version="1.0.0",
)

class DeathQuery(BaseModel):
    death_count: int
    game_name: str
    location: Optional[str] = "Unknown"
    last_action: Optional[str] = "Unknown"
    persona: Optional[str] = None   # sage | grumpy | bard | tactician

class ProfileInfo(BaseModel):
    game_name: str
    death_count: int
    persona: str

# ── Endpoints ──────────────────────────────────────────────────
@app.get("/")
async def root():
    return {"status": "online", "service": "RAG Auto-DC Brain"}

@app.get("/health")
async def health():
    return {"status": "healthy"}

@app.get("/profiles", response_model=List[ProfileInfo])
async def get_profiles():
    """Return all configured game profiles."""
    cfg = load_global_config()
    result = []
    for pid, prof in cfg.get("profiles", {}).items():
        result.append(ProfileInfo(
            game_name=prof.get("game_name", pid),
            death_count=prof.get("death_count", 0),
            persona=prof.get("persona", "sage"),
        ))
    return result

@app.post("/on_death")
async def on_death(query: DeathQuery):
    """
    Main endpoint — called by the watcher on every death.
    1. Queries the RAG brain for context-aware response
    2. Sends the response to Streamer.bot for YouTube chat
    3. Returns the AI message
    """
    try:
        # 1. Query the RAG brain
        ai_message = brain.get_response(query, persona_override=query.persona)

        # 2. Notify Streamer.bot (non-blocking, best-effort)
        try:
            sb_payload = {
                "action": "AI Death Response",
                "arguments": {
                    "deathCount": str(query.death_count),
                    "aiResponse": ai_message,
                    "gameName": query.game_name,
                },
            }
            requests.post(STREAMERBOT_URL, json=sb_payload, timeout=3)
        except Exception as e:
            print(f"[SB WARN] Could not notify Streamer.bot: {e}")

        return {
            "status": "success",
            "ai_message": ai_message,
            "death_count": query.death_count,
            "game": query.game_name,
        }

    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


if __name__ == "__main__":
    print("=" * 50)
    print("  RAG Auto-DC  ·  Backend Brain")
    print("  http://localhost:8000")
    print("  http://localhost:8000/docs  (Swagger UI)")
    print("=" * 50)
    uvicorn.run(app, host="0.0.0.0", port=8000)
