"""Phase 5: FastAPI server. Stateless; user messages are never logged or stored."""
import json
import logging
import os
from collections import Counter
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import FileResponse, RedirectResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from pulse.api import router as pulse_router
from rag import embedding, pipeline, retrieval

PUBLIC = Path(__file__).resolve().parent.parent / "public"   # the web page (HTML, CSS, JS, fonts)
ON_VERCEL = bool(os.getenv("VERCEL"))   # set by Vercel at build time and at run time
log = logging.getLogger("app")
feedback_counts: Counter = Counter()   # anonymous: only "up"/"down" per answer type, never text


@asynccontextmanager
async def lifespan(_):
    retrieval.get_index()      # load vectors + BM25
    embedding.warm_up()        # load the embedding model before serving traffic
    yield


app = FastAPI(title="HDFC MF FAQ Assistant", lifespan=lifespan)
app.include_router(pulse_router)   # Milestone 5: weekly pulse + approval-gated MCP actions

EXAMPLES = [
    "What is the exit load of HDFC Mid Cap Fund?",
    "What is the lock-in period of HDFC ELSS Tax Saver Fund?",
    "Compare the expense ratio of Large Cap and Mid Cap",
]


class ChatRequest(BaseModel):
    message: str = Field(max_length=500)
    last_scheme: str | None = Field(default=None, max_length=40)


class Feedback(BaseModel):
    helpful: bool
    type: str = Field(max_length=20)


@app.post("/api/chat")
def chat(req: ChatRequest) -> dict:
    return pipeline.answer(req.message, req.last_scheme)


@app.post("/api/chat/stream")
def chat_stream(req: ChatRequest):
    def gen():
        for ev in pipeline.stream(req.message, req.last_scheme):
            yield f"data: {json.dumps(ev, ensure_ascii=False)}\n\n"

    return StreamingResponse(gen(), media_type="text/event-stream",
                             headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})


@app.post("/api/feedback")
def feedback(fb: Feedback) -> dict:
    feedback_counts[f"{fb.type}:{'up' if fb.helpful else 'down'}"] += 1
    log.info("feedback %s", dict(feedback_counts))
    return {"ok": True}


@app.get("/api/examples")
def examples() -> list[str]:
    return EXAMPLES


@app.get("/healthz")
def healthz() -> dict:
    return {"ok": True}


@app.get("/", include_in_schema=False)
def index():
    page = PUBLIC / "index.html"
    # On Vercel the CDN serves public/ itself; the redirect is only a safety net if "/" ever reaches this function.
    return FileResponse(page) if page.is_file() else RedirectResponse("/index.html")


if PUBLIC.is_dir() and not ON_VERCEL:
    # Local runs and Render serve public/ from here. NOT on Vercel: Vercel treats a StaticFiles mount at "/" as a
    # catch-all for every GET (even /api/examples and /healthz), which then answer {"detail":"Not Found"}.
    app.mount("/", StaticFiles(directory=PUBLIC), name="public")   # keep last: API routes above win


if ON_VERCEL:
    try:   # warm up during the cold start so the first question doesn't pay for loading the index and the model
        retrieval.get_index()
        embedding.warm_up()
    except Exception:   # never fail the import; the first request retries lazily
        log.exception("warm-up failed")
