# HDFC Mutual Fund FAQ Assistant

A facts-only FAQ assistant for HDFC Mutual Fund schemes. It answers questions such as expense ratio, exit load, minimum SIP, lock-in, riskometer and benchmark using only official HDFC documents. Every answer has one source link (deep-linked to the PDF page when possible) and a "Last updated from sources" date. It refuses advice, return/performance questions and anything containing personal data.

## Scope
- **AMC:** HDFC Mutual Fund
- **Schemes (Direct plans):** HDFC Large Cap, Flexi Cap, ELSS Tax Saver, Mid Cap
- **Corpus:** 23 official sources: 17 HDFC documents (KIM, SID, Fund Facts, monthly factsheet, scheme pages), the HDFC expense-ratio report, HDFC investor FAQs and statement FAQs, the SEBI riskometer circular, AMFI investor FAQs, and the CAMS capital-gains statement page. Full list in [deliverables/sources.md](deliverables/sources.md) and `sources/manifest.csv`.
- **Deliverables:** [source list](deliverables/sources.md) · [sample Q&A](deliverables/sample_qa.md) · [disclaimer](deliverables/disclaimer.md)

## How it works
```
question ─► small talk / scope ─► guardrails (PII · advice · performance) ─► instant facts store ┐
                                                    └► hybrid retrieval (BM25 + MiniLM) ─► LLM (streamed) ─► answer + source
```
| Stage | Module | Notes |
|---|---|---|
| 1 Loading | `rag/loading.py` | PDF text per page (scanned pages are read with OCR); FAQ and TER sources come in as text blocks; site chrome removed |
| 2 Chunking | `rag/chunking.py` | page-aware sentence packing, performance tables dropped |
| 3 Embedding | `rag/embedding.py` | all-MiniLM-L6-v2 on ONNX Runtime → NumPy index (no vector DB) |
| 4 Retrieval | `rag/retrieval.py` | dense + BM25 fused with reciprocal-rank fusion, scheme-aware |
| Facts store | `rag/facts.py` | verified key facts for instant, LLM-free answers |
| Generation | `rag/generation.py` | Groq `openai/gpt-oss-120b` (fallback `gpt-oss-20b`), streamed |
| Guardrails | `rag/guardrails.py` | PII, advice and performance checks before any retrieval |
| Small talk and scope | `rag/smalltalk.py` | "hi", "thanks", "who are you", "what can you do" get a friendly reply with example questions; "hi, exit load of mid cap?" drops the greeting and answers; questions with nothing to do with mutual funds get an "outside my scope" reply (no LLM call) |

Speed: facts answer in about 1 ms; document questions start streaming in about 0.5 s.

## Run
```bash
/opt/homebrew/bin/python3.12 -m venv .venv && .venv/bin/pip install -r requirements-build.txt
brew install tesseract                            # only for the scanned SEBI circular
cp .env.example .env                              # add GROQ_API_KEY
.venv/bin/python scripts/fetch_sources.py         # downloads the 13 HDFC PDFs (saved web pages go in sources/hdfc/)
.venv/bin/python scripts/prepare_sources.py       # saved HTML pages and the TER spreadsheet -> sources/text/*.txt
.venv/bin/python scripts/run_loading.py           # 1 Loading
.venv/bin/python scripts/run_chunking.py          # 2 Chunking
.venv/bin/python scripts/run_embedding.py         # 3 Embedding
.venv/bin/python -c "from rag import facts; facts.build()"   # key facts
.venv/bin/python -m uvicorn app.server:app --port 8000        # app at http://localhost:8000
.venv/bin/python -m pytest -q                     # tests
.venv/bin/python scripts/eval.py                  # 40-question evaluation
```
Config: `GROQ_API_KEY` (required for document questions) and optional `LLM_MODEL`.

## Evaluation (tests/eval_set.json)
Original 30 questions (before the SEBI, AMFI, CAMS and FAQ sources were added):

| Model | Score | Median time to first word (LLM questions) |
|---|---|---|
| openai/gpt-oss-120b (default) | 30/30 | about 0.5 s |
| openai/gpt-oss-20b | 30/30 | about 0.6 s |
| qwen/qwen3.8-27b | 30/30 | 0.3 to 8 s (varied) |

The set now has 44 questions (4 added for small talk, greeting plus question, and off-topic handling); the 10 new ones cover the riskometer, capital-gains statement, folio, cut-off times, Direct Plan, redemption and the expense-ratio breakdown. See `scripts/eval.py`.

## Deploy on Vercel (recommended: no sleep, free)
The repo is already laid out for Vercel:
- `public/` is the web page, served from Vercel's CDN.
- `app/server.py` is the FastAPI app. Vercel detects it and runs it as one serverless function for `/api/*` and `/healthz`; `vercel.json` picks the Mumbai region and a 60 s limit. There are no rewrites and no `api/` folder.
- On Vercel the app must NOT mount `public/` itself (`app.mount("/", StaticFiles(...))`): Vercel then answers every GET with `{"detail":"Not Found"}`. `app/server.py` skips that mount when the `VERCEL` environment variable is set.
- `models/all-MiniLM-L6-v2/` is the embedding model, shipped in the repo (about 90 MB), so nothing is downloaded at deploy or runtime.
- `.vercelignore` keeps `sources/`, tests and scripts out of the function bundle (about 300 MB with dependencies; the Python limit is 500 MB).

Steps: on vercel.com choose **Add New, Project**, import the GitHub repo, leave the framework preset as detected (FastAPI), add the environment variable `GROQ_API_KEY`, and deploy. Nothing else to set.

## Deploy on Render (alternative)
- Build: `pip install -r requirements.txt && python scripts/warm_model.py`
- Start: `uvicorn app.server:app --host 0.0.0.0 --port $PORT`
- Health check: `/healthz`; env vars: `PYTHON_VERSION=3.12.8`, `GROQ_API_KEY`. Peak memory is about 280 MB. The free plan sleeps after inactivity, so the first visit can take up to a minute.

## Known limits
- **The riskometer answers come from the SEBI circular dated 5 Oct 2020.** SEBI may have amended the method since; each scheme's own risk level always comes from the latest HDFC documents. The circular's score tables did not survive OCR, so only its text (pp. 1-4 and the equity method on pp. 11-13) is used, and numeric score ranges are not answered.
- **The capital-gains answer comes from the CAMS page** (CAMS is HDFC Mutual Fund's registrar). It explains how to request the statement, not how gains are taxed.
- The HDFC FAQ hub page lists topics only; four of its sub-pages are used (subscription, redemption, switch, Direct Plan). Other topics (KYC, NRI, minors, and so on) are not covered.
- The MFCentral FAQ page was saved with answers collapsed, so it is not used.
- **Expense ratios change monthly.** The factsheet is October; the scheme pages are 1 Dec and the TER report is November. Quick answers use the newest scheme page and show its date; the TER report adds the Regular plan and the cost breakdown.
- NAV and AUM are deliberately not answered (they change daily).
- The corpus is a snapshot; refreshing means re-running the pipeline. English questions only.
- Comparisons show one source link per scheme rather than a single link.
- The assistant gives facts only: no advice, no return or performance figures.
