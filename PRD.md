# PRD: HDFC Mutual Fund FAQ Assistant (RAG Demo)

**Platform reference:** Groww, https://groww.in/
**AMC in scope:** HDFC Mutual Fund
**Project type:** Demo / working prototype
**Source document:** Build Hour working doc, 29 Nov

---

## 1. Overview

We are building a small FAQ assistant that answers **factual questions about mutual fund schemes** using **only official public pages**. Example topics: expense ratio, exit load, minimum SIP, ELSS lock-in, riskometer, benchmark, and how to download statements.

Every answer must include **one source link**. The assistant gives **no investment advice**.

## 2. Target users

| User | Need |
|---|---|
| Retail investors | Compare schemes quickly using verified facts |
| Support and content teams | Answer repetitive mutual fund questions consistently |

## 3. Goals and non-goals

### Goals
- Answer factual questions about a fixed set of HDFC schemes, with a citation on every answer.
- Show each RAG stage (Loading, Chunking, Embedding, Retrieval) as its own clearly separated module and implementation phase, for demo purposes.
- Provide a polished, professional chat UI that Groww could plausibly use.

### Non-goals
- Investment advice, recommendations, or portfolio guidance.
- Computing, comparing, or claiming returns or performance.
- Crawling beyond the listed pages.
- Handling any user personal data.

## 4. Corpus scope

One AMC (HDFC Mutual Fund) and 4 schemes under it, from these pages only:

| # | Page | URL |
|---|---|---|
| 1 | AMC overview: HDFC Mutual Fund | https://groww.in/mutual-funds/amc/hdfc-mutual-funds |
| 2 | Large Cap: HDFC Large Cap Fund Direct Growth | https://groww.in/mutual-funds/hdfc-large-cap-fund-direct-growth |
| 3 | Flexi Cap: HDFC Flexi Cap Direct Plan Growth | https://groww.in/mutual-funds/hdfc-equity-fund-direct-growth |
| 4 | ELSS: HDFC ELSS Tax Saver Fund Direct Plan Growth | https://groww.in/mutual-funds/hdfc-elss-tax-saver-fund-direct-plan-growth |
| 5 | Mid Cap: HDFC Mid Cap Fund Direct Growth | https://groww.in/mutual-funds/hdfc-mid-cap-fund-direct-growth |

> **Constraint:** Do **not** scrape internal links or linked pages. Ingest only the five URLs above.

## 5. Functional requirements

### FR1: Factual Q&A
The assistant answers factual queries only. Examples:
- "What is the expense ratio of HDFC Large Cap Fund?"
- "What is the ELSS lock-in period?"
- "What is the minimum SIP?"
- "What is the exit load?"
- "What is the riskometer / benchmark?"
- "How do I download a capital-gains statement?"

### FR2: Citation on every answer
Every answer shows **exactly one clear citation link** to the source page it was drawn from.

### FR3: Refusal of advice and opinion questions
Opinion or portfolio questions (for example "Should I buy/sell?", "Which fund is best for me?") are refused with:
- A polite, facts-only message, and
- A relevant educational link.

### FR4: Performance questions
The assistant does not compute or compare returns. If asked about performance, it links to the official factsheet instead.

### FR5: Answer format
- At most **3 sentences**.
- Ends with the citation link.
- Includes the line **"Last updated from sources: <date>"**, where the date is when the corpus was last ingested.

## 6. UI / UX requirements

- **Layout:** chat-style, similar to Claude or ChatGPT. Conversation and answers on top, question input box fixed at the bottom.
- **Welcome state:**
  - A welcome line.
  - **3 example questions** (clickable to ask).
  - The note: **"Facts-only. No investment advice."**
- **Disclaimer snippet** always visible in the UI (facts-only, no advice).
- **Visual quality:** professional and polished, something Groww could ship.
- Citation link rendered clearly and distinctly in each answer.

## 7. Key constraints

| Constraint | Requirement |
|---|---|
| Public sources only | No screenshots of app back-ends. No third-party blogs as sources. |
| No PII | Do not accept or store PAN, Aadhaar, account numbers, OTPs, email addresses, or phone numbers. |
| No performance claims | Don't compute or compare returns. Link to the official factsheet if asked. |
| Clarity and transparency | Answers ≤ 3 sentences, plus "Last updated from sources: <date>". |

## 8. Technical architecture

The architecture must make each RAG stage explicit. **Each stage is a separate implementation phase.**

```
[1. Loading] → [2. Chunking] → [3. Embedding] → [4. Retrieval] → LLM answer + citation → UI
```

| Stage | Responsibility | Choice |
|---|---|---|
| 1. Loading | Fetch and clean text from the 5 listed URLs only; record source URL and fetch date | Implementer's choice |
| 2. Chunking | Split page text into chunks with source metadata (URL, scheme name) | **Strategy chosen by the coding agent** |
| 3. Embedding | Embed chunks and store them in the vector DB | **all-MiniLM-L6-v2**, stored in **ChromaDB** |
| 4. Retrieval | Embed the query, fetch top-k chunks, pass them to the LLM with a grounded prompt | ChromaDB similarity search |
| Generation | Produce a ≤ 3 sentence, facts-only answer with one citation | **Groq API** (keys: https://console.groq.com/keys), model **`qwen/qwen3.8-27b`** as specified |

### Guardrails, applied around retrieval and generation
- **Intent check:** classify each query as factual, advice/opinion, or performance, and route advice and performance queries to the refusal or factsheet response (FR3, FR4).
- **PII check:** detect PAN, Aadhaar, account numbers, OTPs, emails, and phone numbers in input. Reject the message and never store it.
- **Grounding:** answer only from retrieved context. If the answer isn't in the corpus, say so rather than guess.

## 9. Implementation phases

1. **Phase 1: Loading.** Ingest the 5 URLs, clean the text, save the raw documents with metadata.
2. **Phase 2: Chunking.** Implement and document the chosen chunking strategy.
3. **Phase 3: Embedding.** Embed with all-MiniLM-L6-v2 and persist to ChromaDB.
4. **Phase 4: Retrieval.** Run query embedding plus top-k search, and wire it to the Groq LLM with the answer-format and guardrail rules.
5. **Phase 5: UI.** Build the chat interface with welcome line, example questions, and disclaimer.

## 10. Acceptance criteria

- [ ] Only the 5 listed URLs are ingested; no internal links are followed.
- [ ] Each RAG stage lives in its own clearly named module or phase.
- [ ] Every factual answer is ≤ 3 sentences, has exactly one source link, and shows "Last updated from sources: <date>".
- [ ] "Should I buy/sell X?" style questions get a polite refusal plus an educational link.
- [ ] Returns or performance questions get a factsheet link, not computed numbers.
- [ ] Inputs containing PII are rejected and not stored.
- [ ] UI shows the welcome line, 3 example questions, and the "Facts-only. No investment advice." note, with the input box at the bottom.

## 11. Open items

- **LLM model ID:** the doc specifies `qwen/qwen3.8-27b` on Groq. Confirm this exact ID is available in the Groq console before building.
- **Chunking strategy:** left to the coding agent; document the choice and why in Phase 2.
- **Educational and factsheet links:** decide which official pages to use for refusals and performance questions, keeping within the "public sources only" rule.
