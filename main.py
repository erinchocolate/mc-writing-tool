import asyncio
import logging
import os
from contextlib import asynccontextmanager
from typing import Optional

from dotenv import load_dotenv
from fastapi import BackgroundTasks, Depends, FastAPI, HTTPException, Header
from fastapi.responses import FileResponse, HTMLResponse
from pydantic import BaseModel

import claude_client
import db
import prompts
import style_extractor

load_dotenv()

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(levelname)s - %(message)s",
)
logger = logging.getLogger(__name__)

APP_TOKEN = os.getenv("APP_TOKEN")


@asynccontextmanager
async def lifespan(app: FastAPI):
    db.init_db()
    yield


app = FastAPI(lifespan=lifespan)


# ── Auth dependency ───────────────────────────────────────────────────────────

def verify_token(x_app_token: Optional[str] = Header(None)):
    if not APP_TOKEN or not x_app_token or x_app_token != APP_TOKEN:
        raise HTTPException(status_code=401, detail="Unauthorized")


# ── Pydantic models ───────────────────────────────────────────────────────────

class PolishRequest(BaseModel):
    draft: str
    context: str = ""


class PolishResponse(BaseModel):
    session_id: int
    ai_suggestion: str


class FinalRequest(BaseModel):
    content: str


# ── Routes ────────────────────────────────────────────────────────────────────

@app.get("/", response_class=HTMLResponse)
async def get_index():
    return FileResponse("static/index.html")


@app.get("/health")
async def health():
    return {"status": "ok"}


@app.post("/api/polish", response_model=PolishResponse)
async def polish(
    request: PolishRequest,
    _: str = Depends(verify_token),
):
    session_id = db.create_session(request.context or None)
    db.save_version(session_id, "draft", request.draft)

    style_data = db.get_active_style_profile()
    style_profile = style_data["profile_text"] if style_data else None
    recent_pairs = db.get_completed_pairs(limit=5)

    system_prompt = prompts.build_polish_prompt(style_profile, recent_pairs)

    try:
        ai_suggestion = claude_client.call_claude(
            system_prompt=system_prompt,
            user_message=request.draft,
        )
    except Exception as e:
        logger.error("Claude API error: %s", e)
        raise HTTPException(status_code=500, detail="AI service error. Check your ANTHROPIC_API_KEY.")

    db.save_version(
        session_id, "ai_suggestion", ai_suggestion,
        model_used=claude_client.MODEL,
        prompt_snapshot=system_prompt,
    )

    return PolishResponse(session_id=session_id, ai_suggestion=ai_suggestion)


@app.post("/api/sessions/{session_id}/final")
async def submit_final(
    session_id: int,
    request: FinalRequest,
    background_tasks: BackgroundTasks,
    _: str = Depends(verify_token),
):
    db.save_version(session_id, "final", request.content)
    db.complete_session(session_id)

    completed_count = db.count_completed_sessions()
    if style_extractor.should_refresh(completed_count):
        background_tasks.add_task(style_extractor.refresh_style_profile)
        logger.info("Triggered style refresh at %d completed sessions", completed_count)

    return {"status": "ok", "session_id": session_id}


@app.get("/api/sessions")
async def get_sessions(_: str = Depends(verify_token)):
    return db.get_sessions_history()


@app.get("/api/style")
async def get_style(_: str = Depends(verify_token)):
    data = db.get_active_style_profile()
    if not data:
        return {"profile": None, "sessions_count": 0}
    return {"profile": data["profile_text"], "sessions_count": data["sessions_count"]}


@app.post("/api/style/refresh")
async def refresh_style(_: str = Depends(verify_token)):
    loop = asyncio.get_event_loop()
    profile = await loop.run_in_executor(None, style_extractor.refresh_style_profile)
    if profile is None:
        raise HTTPException(
            status_code=400,
            detail=f"Need at least {style_extractor.MIN_SESSIONS} completed sessions."
        )
    return {"profile": profile, "status": "refreshed"}


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=int(os.getenv("PORT", 3006)))
