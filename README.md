# HDFC Mutual Fund FAQ Assistant (RAG demo)

Facts-only FAQ assistant over five public Groww pages (HDFC AMC + Large Cap, Flexi Cap, ELSS, Mid Cap). See [PRD.md](PRD.md), [architecture.md](architecture.md), [Implementation.md](Implementation.md).

## Setup (Python 3.12; 3.15 lacks onnxruntime wheels needed by ChromaDB)
```bash
/opt/homebrew/bin/python3.12 -m venv .venv
.venv/bin/pip install -r requirements.txt
cp .env.example .env   # then set GROQ_API_KEY
```

## Run each RAG stage
```bash
.venv/bin/python scripts/run_loading.py     # 1 Loading   -> data/raw
.venv/bin/python scripts/run_chunking.py    # 2 Chunking  -> data/chunks/chunks.jsonl
.venv/bin/python scripts/run_embedding.py   # 3 Embedding -> data/chroma
.venv/bin/python scripts/ask.py "Exit load of HDFC Mid Cap Fund?"   # 4 Retrieval + generation
.venv/bin/python -m uvicorn app.server:app --port 8000               # 5 UI at http://localhost:8000
.venv/bin/python -m pytest -q                                        # tests
```

Without `GROQ_API_KEY` the pipeline falls back to returning the top retrieved fact verbatim (extractive), so retrieval can be demoed offline.

## Deploy on Render
- Build command: `pip install -r requirements.txt && python scripts/warm_model.py`
- Start command: `uvicorn app.server:app --host 0.0.0.0 --port $PORT`
- Health check path: `/healthz`
- Env vars: `PYTHON_VERSION=3.12.8`, `GROQ_API_KEY`, `GROQ_MODEL`
- Embeddings run on ONNX Runtime (no PyTorch), so the app peaks around 256 MB and fits the 512 MB free plan.
