# Implementation Plan: HDFC Mutual Fund FAQ Assistant

Based on [architecture.md](architecture.md) and [PRD.md](PRD.md). Each phase is self-contained, produces an on-disk artifact, and has an exit check. Don't start a phase until the previous one passes its exit check.

**Status key:** `[ ]` not started, `[~]` in progress, `[x]` done

| Phase | Name | Status |
|---|---|---|
| 0 | Project setup | [x] |
| 1 | Loading | [x] |
| 2 | Chunking | [x] |
| 3 | Embedding | [x] |
| 4 | Retrieval, guardrails, generation | [x] |
| 5 | API and UI | [x] |
| 6 | Testing and polish | [x] |

---

## Phase 0: Project setup
**Goal:** a runnable skeleton shared by all phases.

Tasks
- Create the layout from architecture.md section 2 (`rag/`, `scripts/`, `app/static/`, `data/`, `tests/`).
- `requirements.txt`, `.env.example`, `.gitignore` (ignore `.env`, `data/`, `.venv`).
- `config.py` holding the 5 URLs (with scheme, category, alias keywords), paths, and constants.

Exit check: `python -c "import config; print(len(config.SOURCES))"` prints `5`.

## Phase 1: Loading
**Goal:** fetch and clean text from the 5 listed URLs only, and save them with metadata.

Tasks
- `rag/loading.py`: fetch each URL (no link following), extract page content, clean it.
  - Try embedded `__NEXT_DATA__` JSON first, then visible HTML text.
  - Fall back to a headless render only if both come back empty.
- `scripts/run_loading.py`: runs the loader for all sources and writes `data/raw/<slug>.json`.
- Record per document: `url`, `scheme`, `category`, `fetched_at`, `text`.
- Allowlist guard: the loader refuses any URL not in `config.SOURCES`.

Exit check
- 5 files in `data/raw/`, each with non-empty `text`.
- The text of each scheme file contains facts such as expense ratio, exit load, and minimum SIP.
- The URL set matches the PRD exactly.

## Phase 2: Chunking
**Goal:** turn raw documents into retrievable, labelled chunks.

Tasks
- `rag/chunking.py`: structure-aware split by section, then sentence-level split capped at about 300 tokens with about 40 overlap.
- Prefix each chunk with the scheme name.
- `scripts/run_chunking.py` writes `data/chunks/chunks.jsonl` with `{id, text, url, scheme, category, section, fetched_at}`.

Exit check: spot-check that expense ratio, exit load, min SIP, lock-in, riskometer, and benchmark each appear intact in a chunk for the relevant scheme.

## Phase 3: Embedding
**Goal:** embed chunks and persist them to ChromaDB.

Tasks
- `rag/embedding.py`: load `all-MiniLM-L6-v2`, embed chunks (normalized), write to Chroma collection `mf_faq` (cosine) at `data/chroma/`.
- `scripts/run_embedding.py`: rebuilds the collection idempotently.

Exit check: collection count equals chunk count, and a sample query ("exit load") returns relevant chunks.

## Phase 4: Retrieval, guardrails, generation
**Goal:** the complete online pipeline, usable from a CLI.

Tasks
- `rag/retrieval.py`: query embedding, top-k=4, scheme-alias filter, score threshold, and single-citation selection.
- `rag/guardrails.py`: PII regexes, advice and performance intent rules.
- `rag/generation.py`: Groq call (`GROQ_MODEL`, `GROQ_API_KEY`), grounded prompt, temperature 0, reasoning-tag stripping.
- `rag/pipeline.py`: `answer(question)` ties it together, with post-validation (3-sentence cap, one citation, "Last updated from sources").
- `scripts/ask.py`: CLI for testing.

Exit check: the test matrix in architecture.md section 9 passes.

## Phase 5: API and UI
**Goal:** the chat app.

Tasks
- `app/server.py`: FastAPI with `POST /api/chat` and `GET /api/examples`. Stateless, no logging of user messages.
- `app/static/`: Claude/ChatGPT-style layout with welcome line, 3 example chips, "Facts-only. No investment advice." note, a persistent disclaimer, and answer cards with citation link and "Last updated" line.

Exit check: manual walkthrough of every PRD acceptance criterion in the browser.

## Phase 6: Testing and polish
Tasks
- `pytest` suite for guardrails, chunking, pipeline format rules.
- Adversarial question set for intent detection.
- README with setup and run steps; final PRD acceptance checklist pass.

---

## Run order (final)
```bash
python scripts/run_loading.py      # Phase 1
python scripts/run_chunking.py     # Phase 2
python scripts/run_embedding.py    # Phase 3
python scripts/ask.py "..."        # Phase 4
uvicorn app.server:app --reload    # Phase 5
```
