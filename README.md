# HDFC Mutual Fund FAQ Assistant

A facts-only FAQ assistant for HDFC Mutual Fund schemes. It answers questions such as expense ratio, exit load, minimum SIP, lock-in, riskometer and benchmark using only official HDFC documents. Every answer has one source link (deep-linked to the PDF page when possible) and a "Last updated from sources" date. It refuses advice, return/performance questions and anything containing personal data.

## Scope
- **AMC:** HDFC Mutual Fund
- **Schemes (Direct plans):** HDFC Large Cap, Flexi Cap, ELSS Tax Saver, Mid Cap
- **Corpus:** 17 official documents (KIM, SID, Fund Facts, monthly factsheet, scheme pages). Full list in [deliverables/sources.md](deliverables/sources.md) and `sources/manifest.csv`.
- **Deliverables:** [source list](deliverables/sources.md) · [sample Q&A](deliverables/sample_qa.md) · [disclaimer](deliverables/disclaimer.md)

## How it works
```
question ─► guardrails (PII · advice · performance) ─► instant facts store  ─────────────┐
                                                    └► hybrid retrieval (BM25 + MiniLM) ─► LLM (streamed) ─► answer + source
```
| Stage | Module | Notes |
|---|---|---|
| 1 Loading | `rag/loading.py` | PDF text per page; site chrome and live return tickers removed |
| 2 Chunking | `rag/chunking.py` | page-aware sentence packing, performance tables dropped |
| 3 Embedding | `rag/embedding.py` | all-MiniLM-L6-v2 on ONNX Runtime → NumPy index (no vector DB) |
| 4 Retrieval | `rag/retrieval.py` | dense + BM25 fused with reciprocal-rank fusion, scheme-aware |
| Facts store | `rag/facts.py` | verified key facts for instant, LLM-free answers |
| Generation | `rag/generation.py` | Groq `openai/gpt-oss-120b` (fallback `gpt-oss-20b`), streamed |
| Guardrails | `rag/guardrails.py` | PII, advice and performance checks before any retrieval |

Speed: facts answer in about 1 ms; document questions start streaming in about 0.5 s.

## Run
```bash
/opt/homebrew/bin/python3.12 -m venv .venv && .venv/bin/pip install -r requirements.txt
cp .env.example .env                              # add GROQ_API_KEY
.venv/bin/python scripts/fetch_sources.py         # downloads the 13 HDFC PDFs (saved web pages go in sources/hdfc/)
.venv/bin/python scripts/run_loading.py           # 1 Loading
.venv/bin/python scripts/run_chunking.py          # 2 Chunking
.venv/bin/python scripts/run_embedding.py         # 3 Embedding
.venv/bin/python -c "from rag import facts; facts.build()"   # key facts
.venv/bin/python -m uvicorn app.server:app --port 8000        # app at http://localhost:8000
.venv/bin/python -m pytest -q                     # tests
.venv/bin/python scripts/eval.py                  # 30-question evaluation
```
Config: `GROQ_API_KEY` (required for document questions) and optional `LLM_MODEL`.

## Evaluation (tests/eval_set.json, 30 questions)
| Model | Score | Median time to first word (LLM questions) |
|---|---|---|
| openai/gpt-oss-120b (default) | 30/30 | about 0.5 s |
| openai/gpt-oss-20b | 30/30 | about 0.6 s |
| qwen/qwen3.8-27b | 30/30 | 0.3 to 8 s (varied) |

## Deploy on Render
- Build: `pip install -r requirements.txt && python scripts/warm_model.py`
- Start: `uvicorn app.server:app --host 0.0.0.0 --port $PORT`
- Health check: `/healthz`; env vars: `PYTHON_VERSION=3.12.8`, `GROQ_API_KEY`. Peak memory is about 280 MB.

## Known limits
- **No SEBI / AMFI / MFCentral documents yet**, so "How to download a capital-gains statement?" returns a polite "not found" with an educational link.
- Three saved HDFC web pages (FAQs, statements, TER) are **not used**: they were saved with answers collapsed. See the manifest notes.
- **Expense ratios change monthly.** The October factsheet and the December scheme page differ; answers use the newest page and show its date.
- NAV and AUM are deliberately not answered (they change daily).
- The corpus is a snapshot; refresh means re-running the pipeline. English questions only.
- Comparisons show one source link per scheme rather than a single link.
- The assistant gives facts only: no advice, no return or performance figures.
