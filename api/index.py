"""Vercel entrypoint: Vercel runs this file as a serverless function and serves the `app` object.

All /api/* routes (and /healthz) are rewritten here by vercel.json. The web page itself
(public/index.html, style.css, app.js) is served from Vercel's CDN, not by this function.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.server import app  # noqa: E402,F401

# Warm up during the function's cold start (the first request then doesn't pay for it).
# Vercel does not always run FastAPI lifespan events, so do it explicitly.
try:
    from rag import embedding, retrieval

    retrieval.get_index()
    embedding.warm_up()
except Exception:  # never fail the import; the first request will retry lazily
    pass
