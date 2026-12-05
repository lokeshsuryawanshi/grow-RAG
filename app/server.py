"""Phase 5: FastAPI server. Stateless; user messages are never logged or stored."""
import json
import logging
from collections import Counter
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import FileResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from rag import embedding, pipeline, retrieval

PUBLIC = Path(__file__).resolve().parent.parent / "public"   # the web page; Vercel serves it from its CDN
log = logging.getLogger("app")
feedback_counts: Counter = Counter()   # anonymous: only "up"/"down" per answer type, never text


@asynccontextmanager
async def lifespan(_):
    retrieval.get_index()      # load vectors + BM25
    embedding.warm_up()        # load the embedding model before serving traffic
    yield


app = FastAPI(title="HDFC MF FAQ Assistant", lifespan=lifespan)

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


if PUBLIC.is_dir():  # absent inside the Vercel function bundle, where the CDN serves these files
    @app.get("/")
    def index():
        return FileResponse(PUBLIC / "index.html")

    app.mount("/", StaticFiles(directory=PUBLIC), name="public")   # keep last: API routes above win
