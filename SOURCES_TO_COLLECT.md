# Source collection checklist (target: 15–25 official public pages)

Scope: HDFC Mutual Fund, 4 schemes (Large Cap, Flexi Cap, ELSS Tax Saver, Mid Cap), Direct plans.
Rule: official sources only (HDFC MF, SEBI, AMFI, MFCentral/CAMS). No blogs, no Groww.

Verified on 2026-12-01 using a browser. "Auto" means a script can download it. "You" means the page blocks scripts (HTTP 403) and needs to be saved by hand.

## A. HDFC PDFs: Auto (13). I download these, no action from you

| # | Document | URL |
|---|---|---|
| 1 | Factsheet, 31 Oct 2026 (all schemes) | https://files.hdfcfund.com/s3fs-public/2026-11/HDFC%20MF%20Factsheet%20-%2031st%20Oct%202026.pdf |
| 2 | Large Cap: SID | https://files.hdfcfund.com/s3fs-public/SID/2026-11/SID_HDFC%20Large%20Cap%20Fund%20dated%20November%2025%2C%202026.pdf |
| 3 | Large Cap: KIM | https://files.hdfcfund.com/s3fs-public/KIM/2026-11/KIM_HDFC%20Large%20Cap%20Fund%20dated%20November%2025%2C%202026.pdf |
| 4 | Large Cap: Fund Facts | https://files.hdfcfund.com/s3fs-public/Others/2026-11/Fund%20Facts%20-%20HDFC%20Large%20Cap%20Fund.pdf |
| 5 | Flexi Cap: SID | https://files.hdfcfund.com/s3fs-public/SID/2026-11/SID_HDFC%20Flexi%20Cap%20Fund%20dated%20November%2025%2C%202026_0.pdf |
| 6 | Flexi Cap: KIM | https://files.hdfcfund.com/s3fs-public/KIM/2026-11/KIM_HDFC%20Flexi%20Cap%20Fund%20dated%20November%2025%2C%202026_0.pdf |
| 7 | Flexi Cap: Fund Facts | https://files.hdfcfund.com/s3fs-public/Others/2026-11/Fund%20Facts%20-%20HDFC%20Flexi%20Cap%20Fund.pdf |
| 8 | ELSS: SID | https://files.hdfcfund.com/s3fs-public/SID/2026-11/SID_HDFC%20ELSS%20-%20Tax%20Saver%20Fund%20dated%20November%2025%2C%202026_0.pdf |
| 9 | ELSS: KIM | https://files.hdfcfund.com/s3fs-public/KIM/2026-11/KIM_HDFC%20ELSS%20-%20Tax%20Saver%20Fund%20dated%20November%2025%2C%202026.pdf |
| 10 | ELSS: Fund Facts | https://files.hdfcfund.com/s3fs-public/Others/2026-11/Fund%20Facts%20-%20HDFC%20ELSS%20-%20Tax%20Saver%20Fund.pdf |
| 11 | Mid Cap: SID | https://files.hdfcfund.com/s3fs-public/SID/2026-11/SID_HDFC%20Mid%20Cap%20Fund%20dated%20November%2025%2C%202026.pdf |
| 12 | Mid Cap: KIM | https://files.hdfcfund.com/s3fs-public/KIM/2026-11/KIM_HDFC%20Mid%20Cap%20Fund%20dated%20November%2025%2C%202026.pdf |
| 13 | Mid Cap: Fund Facts | https://files.hdfcfund.com/s3fs-public/Others/2026-10/Fund%20Facts%20-%20HDFC%20Mid%20Cap%20Fund.pdf |

## B. HDFC web pages: You (open each link and save as PDF into `sources/hdfc/`)
Mac: open the page, then File, Print, PDF, Save as PDF. Name the file as shown.

| # | Page | URL | Save as |
|---|---|---|---|
| 14 | Large Cap scheme page | https://www.hdfcfund.com/explore/mutual-funds/hdfc-large-cap-fund/direct | `hdfc-large-cap.pdf` |
| 15 | Flexi Cap scheme page | https://www.hdfcfund.com/explore/mutual-funds/hdfc-flexi-cap-fund/direct | `hdfc-flexi-cap.pdf` |
| 16 | ELSS scheme page | https://www.hdfcfund.com/explore/mutual-funds/hdfc-elss-tax-saver-fund/direct | `hdfc-elss.pdf` |
| 17 | Mid Cap scheme page | https://www.hdfcfund.com/explore/mutual-funds/hdfc-mid-cap-fund/direct | `hdfc-mid-cap.pdf` |
| 18 | Investor FAQs | https://www.hdfcfund.com/services/faqs | `hdfc-faqs.pdf` |
| 19 | Download statement page | https://www.hdfcfund.com/services/consolidated-account-statement | `hdfc-statements.pdf` |
| 20 | Total expense ratio page | https://www.hdfcfund.com/statutory-disclosure/total-expense-ratio-of-mutual-fund-schemes/reports | `hdfc-ter.pdf` |

## C. SEBI / AMFI / MFCentral: You (I could not confirm exact URLs, so please find these and save to `sources/regulator/`)
These fill the gaps HDFC's own pages leave: riskometer rules and the capital-gains statement.

| # | What to find | Where to look |
|---|---|---|
| 21 | SEBI circular on the riskometer (risk-o-meter) for mutual fund schemes | sebi.gov.in, Legal, Circulars, search "risk-o-meter mutual fund" |
| 22 | AMFI investor education / mutual fund FAQs page | amfiindia.com, Investor Corner |
| 23 | How to download a capital-gains statement | MFCentral help/FAQ or the registrar CAMS site (camsonline.com). MFCentral FAQ link I found: https://app.mfcentral.com/links/faq (it did not mention capital gains, so another page is needed) |
| 24 | (Optional) SEBI investor site: mutual fund basics | https://investor.sebi.gov.in/ |

Notes
- Neither the HDFC FAQ page nor the HDFC statement page mentions "capital gain", so #23 is the one that will answer that example question.
- Put the files in `sources/` (HDFC PDFs I fetch myself go in `sources/hdfc-pdf/`).
- Once saved, tell me and I'll build the loader and generate the source list for the README.
