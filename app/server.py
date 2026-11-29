"""Phase 5: FastAPI server. Stateless; user messages are never logged or stored."""
from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from rag import pipeline

STATIC = Path(__file__).parent / "static"
app = FastAPI(title="HDFC MF FAQ Assistant")

EXAMPLES = [
    "What is the exit load of HDFC Mid Cap Fund?",
    "What is the lock-in period of HDFC ELSS Tax Saver Fund?",
    "What is the benchmark of HDFC Flexi Cap Fund?",
]


class ChatRequest(BaseModel):
    message: str = Field(max_length=500)


@app.post("/api/chat")
def chat(req: ChatRequest) -> dict:
    return pipeline.answer(req.message)


@app.get("/api/examples")
def examples() -> list[str]:
    return EXAMPLES


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


app.mount("/static", StaticFiles(directory=STATIC), name="static")
