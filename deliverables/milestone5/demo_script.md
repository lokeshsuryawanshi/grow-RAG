# Demo script (about 3 minutes)

Open `http://localhost:8000/pulse.html` (or the Vercel URL). The Groww reviews were collected beforehand; the page shows the last run.

| Time | Say | Show |
|---|---|---|
| 0:00 | "This turns raw Groww app reviews into a weekly pulse for the product team and a neutral fee explainer for support. Nothing is saved or drafted until a person approves." | Top of the page: title, the five-step chips, the counts (8,521 reviews, 703 low-rated English ones grouped). |
| 0:25 | "Low-rated English reviews are grouped into five themes. The model names them; the counts and percentages are computed. The top three go into the pulse." | The five theme rows: bars, trend badges, "top 3" labels. |
| 0:55 | "These quotes are copied word for word from real reviews. The model can only pick which one; code checks the text matches." | The three quotes. |
| 1:15 | "One pain point stands out: charges on each trade that users say were hidden or not shown. 22 of the 122 low-rated reviews that mention it describe exactly that, not just 'it is expensive'." | The fee issue card, then open "How it was chosen". |
| 1:45 | "The pulse is 173 words, under the 250 limit, and the explainer is six bullets or fewer from official Groww, SEBI and CDSL pages, with two links and a last-checked date. Every number in it is checked against the source text." | The pulse card (word chip), the explainer card, click Copy snippet. |
| 2:15 | "Now the approval gate. Two actions are waiting: append to Notes, and create an email draft. I can preview exactly what each will write." | Scroll to **Approval required**; open both previews. |
| 2:35 | "I tick that I have read it and approve. The actions run through an MCP server, and its tools refuse to run without the approval." | Tick the box, press **Approve and run**; show the two green results and "Ran through MCP over stdio". |
| 2:55 | "The email is only a draft. Nothing is sent." | Open `outputs/drafts/*.eml` (or `deliverables/milestone5/email_draft.txt`): subject "Weekly Product Pulse + Customer Clarification — 2026-12-23", `X-Unsent: 1`. Then `notes_entry.md`. |

Also worth a sentence if there is time: pressing **Reject** writes only an audit line; pressing Approve twice does not duplicate the entry or the draft.
