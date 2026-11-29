# Architecture: HDFC Mutual Fund FAQ Assistant (RAG Demo)

Derived from [PRD.md](PRD.md). Each RAG stage is an isolated module and a separate implementation phase.

## 1. System overview

```
                    OFFLINE (run once / on refresh)
 ┌──────────┐   ┌───────────┐   ┌────────────┐   ┌──────────────────┐
 │ 1.Loading│ → │ 2.Chunking│ → │ 3.Embedding│ → │ ChromaDB (persist)│
 │ 5 URLs   │   │ + metadata│   │ MiniLM-L6  │   │ collection: mf_faq│
 └──────────┘   └───────────┘   └────────────┘   └──────────────────┘
                                                          ▲
                    ONLINE (per question)                 │
 ┌────┐   ┌───────────┐   ┌─────────────┐   ┌─────────────┴┐   ┌─────────┐   ┌──────────┐
 │ UI │ → │ Guardrails│ → │ 4.Retrieval │ → │ Generation    │ → │ Post-   │ → │ UI answer│
 │    │   │ PII+Intent│   │ embed+top-k │   │ Groq (Qwen)   │   │ validate│   │ + link   │
 └────┘   └───────────┘   └─────────────┘   └───────────────┘   └─────────┘   └──────────┘
              │ refuse / factsheet link (no LLM call)
              └──────────────────────────────────────────────────────→ UI
```

## 2. Proposed repository layout

```
grow-RAG/
├── PRD.md
├── architecture.md
├── .env.example               # GROQ_API_KEY, GROQ_MODEL
├── requirements.txt
├── config.py                  # URLs, paths, constants, link maps
├── data/
│   ├── raw/                   # Phase 1 output: one JSON per URL
│   ├── chunks/                # Phase 2 output: chunks.jsonl
│   └── chroma/                # Phase 3 output: persisted vector store
├── rag/
│   ├── loading.py             # Phase 1
│   ├── chunking.py            # Phase 2
│   ├── embedding.py           # Phase 3
│   ├── retrieval.py           # Phase 4
│   ├── guardrails.py          # PII + intent
│   ├── generation.py          # Groq call + prompt
│   └── pipeline.py            # online orchestration: answer(question)
├── scripts/
│   ├── run_loading.py
│   ├── run_chunking.py
│   ├── run_embedding.py
│   └── ask.py                 # CLI test of retrieval/answering
├── app/
│   ├── server.py              # FastAPI: POST /api/chat, GET /api/examples
│   └── static/                # Chat UI (index.html, css, js)
└── tests/
```

Each phase reads the previous phase's on-disk output, so any stage can be run, inspected, and demoed on its own.

## 3. Stage design

### Phase 1: Loading (`rag/loading.py`)
- **Input:** the 5 fixed URLs in `config.py`. No link following, no crawling.
- **Process:** HTTP fetch, parse HTML, strip nav/footer/scripts, keep the main text. Groww pages are often client-rendered, so first try embedded `__NEXT_DATA__` JSON and fall back to a headless render if the content is missing.
- **Output:** `data/raw/<slug>.json`:
  ```json
  {"url": "...", "scheme": "HDFC Large Cap Fund Direct Growth",
   "category": "Large Cap", "fetched_at": "2026-11-29", "text": "..."}
  ```
- `fetched_at` feeds "Last updated from sources".

### Phase 2: Chunking (`rag/chunking.py`)
- **Strategy (chosen):** structure-aware chunking. Split by page section or heading (Fund details, Expense ratio and exit load, Min SIP, Riskometer, Benchmark, FAQs, and so on), then by sentence to a cap of about 300 tokens with about 40 tokens overlap.
- **Why:** facts are short and labelled; section-level chunks keep a fact together with its label, and small chunks fit MiniLM's 256-token window.
- Every chunk is prefixed with the scheme name (e.g. "HDFC ELSS Tax Saver: Exit load: ...") so queries naming a scheme match.
- **Output:** `data/chunks/chunks.jsonl`: `{id, text, url, scheme, category, section, fetched_at}`.

### Phase 3: Embedding (`rag/embedding.py`)
- **Model:** `sentence-transformers/all-MiniLM-L6-v2` (384-d, normalized vectors).
- **Store:** ChromaDB `PersistentClient(path=data/chroma)`, collection `mf_faq`, cosine space.
- Metadata stored per chunk: url, scheme, category, section, fetched_at.
- Idempotent: the script drops and rebuilds the collection, using the same model for queries.

### Phase 4: Retrieval (`rag/retrieval.py`)
- Embed the query with the same model and run a Chroma top-k query (k=4).
- **Scheme filter:** if the query names a scheme (keyword or alias match, e.g. "large cap", "ELSS", "mid cap", "flexi"), apply a `where` filter on `scheme`. Otherwise search all.
- **Score threshold:** if the best similarity is below a cutoff, return "no result" so the answer says "I couldn't find that in the sources" and does not guess.
- **Citation selection:** the URL of the top-ranked chunk becomes the single citation, and only that URL is passed forward.

### Generation (`rag/generation.py`)
- **Provider:** Groq chat completions, model from env (`GROQ_MODEL=qwen/qwen3.8-27b`), key from `GROQ_API_KEY`. Temperature 0.
- **Prompt:** the system prompt enforces: answer only from the context, facts only, at most 3 sentences, no advice, no return calculations, no URLs in the output (the pipeline appends the citation).
- If the model emits reasoning output (Qwen thinking tags), strip it before returning.

### Post-validation (`rag/pipeline.py`)
- Truncate to 3 sentences if exceeded.
- Append exactly one citation link and `Last updated from sources: <fetched_at of cited chunk>`.
- Reject outputs containing advice phrasing and fall back to the refusal template.

## 4. Guardrails (`rag/guardrails.py`)

Run before retrieval; a failure short-circuits with no LLM call.

| Check | Method | Outcome |
|---|---|---|
| PII | Regex for PAN (`[A-Z]{5}\d{4}[A-Z]`), Aadhaar (12 digits, spaced or not), emails, phone numbers (10-digit Indian), OTP phrases, long account-number digit runs | Reject with a "please don't share personal details" message. The text is never logged or stored. |
| Advice / opinion | Keyword and pattern rules ("should I", "buy", "sell", "best fund", "recommend", "which is better") with an optional LLM classifier fallback | Polite facts-only refusal plus an educational link |
| Performance | Patterns ("returns", "CAGR", "performance", "beat the market", comparisons) | Decline to compute or compare, and link to the scheme's official factsheet |
| Factual | Everything else | Proceed to retrieval |

**Link maps in `config.py`**
- Educational link for refusals: one public official page, e.g. an AMFI or SEBI investor education page. To be confirmed (PRD open item).
- Factsheet link: the cited scheme's page on its listed Groww URL, or the HDFC AMC factsheet page. To be confirmed.

## 5. API contract

`POST /api/chat`
```json
// request
{ "message": "What is the exit load of HDFC Mid Cap Fund?" }

// response
{
  "answer": "The exit load is 1% if redeemed within 1 year; nil after.",
  "citation": {"label": "HDFC Mid Cap Fund Direct Growth", "url": "https://groww.in/..."},
  "last_updated": "2026-11-29",
  "type": "answer | refusal | performance | pii_rejected | no_result"
}
```

`GET /api/examples` returns the 3 example questions for the welcome state.

The server is stateless: no conversation history is persisted server-side, and nothing from the user message is logged.

## 6. UI architecture (`app/static`)
- Single page, Claude/ChatGPT-style: scrolling message list on top, input fixed at the bottom.
- **Empty state:** welcome line, 3 clickable example chips, and the note "Facts-only. No investment advice."
- A persistent disclaimer strip sits below the input.
- **Answer card:** answer text, a distinct citation link, and a "Last updated from sources: <date>" line.
- **Message styles by `type`:** refusal, PII warning, and no-result use distinct but calm styling.
- Plain HTML, CSS, and JS (no build step) served by FastAPI, with a Groww-like palette (green accent, clean sans-serif, rounded cards).

## 7. Configuration and secrets
- `.env`: `GROQ_API_KEY`, `GROQ_MODEL`. Never committed (`.env.example` only).
- `config.py`: URL list with scheme, category, and alias keywords, plus the educational and factsheet links, chunk size, overlap, top-k, and the similarity threshold.

## 8. Tech stack

| Concern | Choice |
|---|---|
| Language | Python 3.11+ |
| Loading | `requests` + `beautifulsoup4` (Playwright only as a fallback) |
| Embeddings | `sentence-transformers` (all-MiniLM-L6-v2) |
| Vector DB | `chromadb` (persistent) |
| LLM | `groq` SDK, `qwen/qwen3.8-27b` |
| API/UI | FastAPI + static HTML/JS |
| Tests | `pytest` |

## 9. Build phases and verification

| Phase | Deliverable | How to verify |
|---|---|---|
| 1 Loading | `data/raw/*.json` ×5 | Each file has the expected scheme text, and the URL list matches the PRD exactly |
| 2 Chunking | `chunks.jsonl` | Spot-check that expense ratio, exit load, min SIP, and lock-in each land intact in a chunk |
| 3 Embedding | Populated Chroma collection | Collection count equals chunk count, and a sample query returns sensible neighbours |
| 4 Retrieval + generation + guardrails | `pipeline.answer()` and `scripts/ask.py` | Tests below |
| 5 UI | Served chat app | Manual check against the PRD acceptance list |

**Test matrix (pytest, Phase 4)**
- Factual questions for each of the 4 schemes return ≤ 3 sentences, exactly one URL, and the "Last updated" line.
- "Should I buy HDFC Mid Cap?" returns a refusal plus an educational link, with no LLM call.
- "What are the 3-year returns?" returns a factsheet link and no numbers.
- PAN, Aadhaar, email, and phone inputs are rejected and not logged.
- An out-of-corpus question returns `no_result`.

## 10. Risks and open items

| Risk / item | Mitigation |
|---|---|
| Groww pages are JS-rendered or block scraping | Use embedded JSON first, headless fallback; if it fails, check Groww's robots/terms before proceeding |
| Page data drifts over time | "Last updated" is tied to the ingestion date; the loader is re-runnable |
| Model ID `qwen/qwen3.8-27b` may not exist on Groq | Keep it env-configurable and verify in the Groq console |
| Qwen reasoning output leaks into answers | Strip thinking tags and enforce the length limit in post-validation |
| Keyword intent rules miss phrasings | Add the LLM classifier fallback; keep a test set of adversarial questions |
| Educational and factsheet links undecided | Pick official public pages and set them in `config.py` |
