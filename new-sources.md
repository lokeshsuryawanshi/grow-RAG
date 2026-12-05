# New sources: status (updated 5 Dec 2026)

The assistant now uses 23 official sources (limit in the brief: 25). Everything below was added or checked on 5 Dec 2026.

## Done

| Source | What I did | Where it lives |
|---|---|---|
| HDFC Download Statement page | Read your pasted HTML (4 FAQs with answers) | `sources/raw-html/hdfc-statements.html` → `sources/text/hdfc-statements.txt` |
| HDFC Total Expense Ratio report (Nov 2026) | The `.xls` was really an `.xlsx`; summarised per scheme (Direct and Regular plan, with the brokerage, levies and base-expense breakdown) | `sources/hdfc/hdfc-ter-report.xls` → `sources/text/hdfc-ter-report.txt` |
| SEBI riskometer circular (5 Oct 2020) | PDF was a scan with no text, so I read it with OCR. Kept the circular text (pp. 1-4) and the equity method (pp. 11-13); the score tables did not read cleanly, so they are skipped | `sources/regulator/sebi-riskometer-circular.pdf` (renamed) |
| AMFI Investor Service FAQs | Read your pasted HTML (24 FAQs with answers) | `sources/raw-html/amfi-investor-faqs.html` → `sources/text/amfi-investor-faqs.txt` |
| Capital-gains statement guide | Your pasted HTML was the MFCentral FAQ, which has no capital-gains answer. I found the CAMS page instead (CAMS is HDFC Mutual Fund's registrar) | `sources/text/cams-capital-gain-statement.txt` |
| HDFC Investor FAQs | The pasted HTML was only the topic list (no answers). I opened four of its sub-pages and copied the answers: subscription, redemption, switch, Direct Plan | `sources/text/hdfc-investor-faqs.txt` |

## Not used

- **HDFC FAQ hub page** (`/services/faqs`): topic names only, no answers.
- **MFCentral FAQ** (`app.mfcentral.com/links/faq`): only 2 answers were expanded, and neither is about capital gains.
- The old `hdfc-faqs.pdf`, `hdfc-statements.pdf` and `hdfc-ter.pdf` in `sources/hdfc/` (answers collapsed, or links only). They are no longer in the manifest. You can delete them.

## Optional, if you want more coverage
- Other HDFC FAQ sub-pages, same address pattern `https://www.hdfcfund.com/services/faqs/<topic>`: `kyc-supplementary-kyc-and-ubo`, `consolidated-account-statement`, `smart-account-statement`, `nri-corner`, `transaction-charges-investments-through-distributors`. Tell me which ones and I'll add them (the limit is 25 sources, so about 2 more fit).
- SEBI investor site basics: https://investor.sebi.gov.in/ (the current source for refusals is only a link).
- Check whether SEBI has amended the riskometer method since 2020 (search sebi.gov.in circulars for "risk-o-meter"). If so, send me the newer circular.
- Monthly refresh: re-save the four scheme pages, the factsheet and the TER report, then re-run the pipeline.
