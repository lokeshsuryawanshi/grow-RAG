# HDFC Mutual Fund FAQ Assistant

A facts-only FAQ assistant for HDFC Mutual Fund schemes. It answers questions such as expense ratio, exit load, minimum SIP, lock-in, riskometer and benchmark using only official HDFC documents. Every answer has one source link (deep-linked to the PDF page when possible) and a "Last updated from sources" date. It refuses advice, return/performance questions and anything containing personal data.

## Scope
- **AMC:** HDFC Mutual Fund
- **Schemes (Direct plans):** HDFC Large Cap, Flexi Cap, ELSS Tax Saver, Mid Cap
- **Corpus:** 23 official sources: 17 HDFC documents (KIM, SID, Fund Facts, monthly factsheet, scheme pages), the HDFC expense-ratio report, HDFC investor FAQs and statement FAQs, the SEBI riskometer circular, AMFI investor FAQs, and the CAMS capital-gains statement page. Full list in [deliverables/sources.md](deliverables/sources.md) and `sources/manifest.csv`.
- **Deliverables:** [source list](deliverables/sources.md) · [sample Q&A](deliverables/sample_qa.md) · [disclaimer](deliverables/disclaimer.md)
- **Milestone 5 (Weekly Product Pulse from Groww app reviews):** see [Milestone 5](#milestone-5-weekly-product-pulse-groww-app-reviews) below; page at `/pulse.html`, files in [deliverables/milestone5/](deliverables/milestone5/).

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

## Milestone 5: Weekly Product Pulse (Groww app reviews)
An AI workflow that turns public customer reviews into (1) a weekly product pulse for the team and (2) a neutral fee explainer for customer support, and then, only after a person approves, appends both to a Notes document and creates an email draft. It lives in the same repo and the same Vercel deployment as the FAQ assistant, as the `pulse/` module and the `/pulse.html` page.

**Product:** Groww (the platform named in `PRD.md`). **Reviews:** 8,521 public Google Play reviews of the Groww app (14 Oct to 22 Dec 2026, 10 weeks), collected with `scripts/fetch_reviews.py`. Reviewer names and ids are not kept, and phone numbers, e-mails, PAN and similar are masked before anything else runs.

### What it found
- **Themes** (from 703 low-rated English reviews, max 5): App crashes and slowness 29% · High hidden fees 20% · Order execution and withdrawals 19% · Chart and live data lag 17% · Account onboarding problems 15%. The top 3 go into the pulse.
- **Fee issue identified: brokerage and other charges on each trade.** 194 of 2,917 reviews that mention a charge talk about this area; 122 are rated 1 to 3 stars and 22 of those describe charges that were hidden, unexpected or not clearly shown (for example, "Whenever I sell stocks, the per-order charges and other deductions are not clearly displayed.").
- **Fee explainer:** 6 bullets or fewer, facts only, two official links (Groww Help and SEBI or CDSL, depending on what the bullets rest on) and "Last checked: 2026-12-23". Its sources are the 6 pages and documents in [deliverables/milestone5/sources.md](deliverables/milestone5/sources.md).

### How it works
```
reviews CSV ─► mask personal data ─► English, 5+ words, rated 1 to 3 ─► embed (MiniLM) ─► k-means, 4 or 5 themes (silhouette) ─► top 3
          └► fee-confusion detector (charge words + "hidden / unclear / not shown" cues, rated 1 to 3) ─► fee issue + verbatim quotes
top 3 themes + 3 quotes + fee issue ─► LLM writes the pulse (≤ 250 words, code checks it)
fee issue ─► retrieve passages from the official sources ─► LLM writes ≤ 6 bullets ─► code checks every number ─► LLM fact-checks each bullet
                                                         ─► proposal + digest ─► YOU approve ─► MCP server: append_to_notes, create_email_draft
```
| Step | Module | What keeps it honest |
|---|---|---|
| Reviews | `pulse/reviews.py` | masks personal data; Hinglish (romanised Hindi) is left out because the embedding model reads English |
| Themes | `pulse/themes.py` | k-means on NumPy (cosine, k-means++), k chosen by silhouette; deterministic; at most 5 themes |
| Quotes | `pulse/quotes.py` | the model only chooses an index; the text is copied from the review and asserted to be verbatim |
| Fee issue | `pulse/fee.py` | ranks charge families by how many low-rated reviews show confusion, not just complaints that something is expensive |
| Pulse and explainer | `pulse/writer.py` | word and bullet limits enforced in code with retries and a template fallback (the page says when a template was used); every number in the explainer must appear in the source passages; no advice wording; a second model pass fact-checks each bullet |
| Sources | `pulse/feesources.py`, `sources/fees/` | verbatim text of 6 official pages, retrieved by embedding plus keywords |
| Approval and actions | `pulse/actions.py`, `pulse/sinks.py`, `pulse/mcp_server.py` | see below |

Review text is treated as data, not instructions: it is wrapped in `<data>` tags in every prompt, and the model's output is validated by code.

### Where MCP approval happens
1. Open `/pulse.html`. The **Approval required** box at the bottom shows both actions and a preview of exactly what will be written or drafted. Nothing has been saved yet.
2. Tick "I have read the pulse…" and press **Approve and run** (or **Reject**, which does nothing except write an audit line). If `PULSE_APPROVER_KEY` is set, the key is asked for here.
3. The browser calls `POST /api/pulse/decision` with a digest of the exact content that was shown. The server recomputes it (a stale page gets a 409), then mints an approval token (an HMAC over the tool name and those exact arguments) and calls the MCP server (`python -m pulse.mcp_server`, over stdio) through an MCP client.
4. The MCP tools `append_to_notes` and `create_email_draft` refuse to run without a valid token, so there is no way to call them around the gate. Repeating an approval does not duplicate anything (entries carry an id; the draft file name is derived from the content). Every decision is appended to `outputs/approvals.jsonl`.
5. **The email is only ever a draft.** It is written as an `.eml` file with `X-Unsent: 1`. The code has no send path at all, and a test checks that.

Default destination is local files: `outputs/weekly_pulse_log.md` (the Notes/Doc) and `outputs/drafts/*.eml`. To write to a real Notes app or Gmail drafts, set `PULSE_SINK=webhook`, `PULSE_WEBHOOK_URL` (a Zapier or Make catch hook) and `PULSE_APPROVER_KEY`; the same two actions are posted to the hook, and the Zap does the Notion/Docs append and "Create Draft in Gmail". The entry sent is `{date, top_themes, weekly_pulse, identified_fee_issue, explanation_bullets, source_links}`. The webhook URL is a secret: keep it in the environment, never in the repo.

### Run it
```bash
.venv/bin/pip install -r requirements-build.txt         # adds google-play-scraper; requirements.txt adds mcp
.venv/bin/python scripts/fetch_reviews.py --weeks 10 --max 12000    # -> data/reviews/groww_reviews.csv (not committed; see the sample below)
.venv/bin/python scripts/run_pulse.py                   # needs GROQ_API_KEY; add --no-llm for templates only
.venv/bin/python -m uvicorn app.server:app --port 8000  # open http://localhost:8000/pulse.html and approve
.venv/bin/python scripts/run_pulse.py --export-approved # copies the approved entry and draft into deliverables/milestone5/
.venv/bin/python -m pytest -q
```
`scripts/prepare_fee_sources.py --checked YYYY-MM-DD` rebuilds `sources/fees/text/` and `manifest.csv` from the saved official pages in `sources/fees/raw/` (not committed). The "Last checked" date comes from the manifest.

### Deliverables (`deliverables/milestone5/`)
`weekly_pulse.md` (pulse and explainer) · `notes_entry.md` (the entry appended after approval) · `email_draft.txt` and `email_draft.eml` · `reviews_sample.csv` (100 reviews, masked) · `sources.md` / `sources.csv` (6 official URLs) · `insights.json` (themes, quotes, fee evidence) · `demo_script.md` (3-minute walkthrough).

### Limits and caveats
- **Vercel:** the page, the approval box and the API work there, and `data/pulse/latest.json` ships with the build. Vercel's filesystem is read-only except `/tmp`, so the file sink writes to `/tmp/pulse-outputs`, which does not last. For a real deployment use the webhook sink; any real destination refuses to run unless `PULSE_APPROVER_KEY` is set and entered in the approval box, so a visitor to the public page cannot write into your Notes or Gmail. With the default file sink anyone can approve, but it only writes to `/tmp`. The MCP subprocess may not start on Vercel; the result then says it ran as a direct call, in so many words.
- The analysis is run offline (`scripts/run_pulse.py`) and the page shows the last run; it does not re-run the model per visitor.
- Reviews are a sample of what users post, in English only; 142 mostly-Hinglish reviews were left out of the grouping. Theme names and one-line descriptions are written by the model from the cluster's reviews; the percentages and counts are computed.
- Groww's help article and pricing page quote different exchange transaction rates, so the explainer states no exchange rate (see `sources/fees/NOTES.md`). The SEBI source is the "true to label" circular; it is cited for what it says, not as a cap on Groww's charges.
- The explainer is neutral information, not advice. It is meant for support to paste, after a person reads it.

