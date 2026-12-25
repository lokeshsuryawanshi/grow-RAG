# Notes on the fee sources

All six sources are official pages or documents, read on 2026-12-23. "Last checked" in the explainer is that date.

| Source | Publisher | What it is used for |
|---|---|---|
| Groww Help: What are the different charges mentioned in the report? | Groww | Brokerage, DP charge on sells, statutory charges and GST |
| Groww Help: How much does Groww charge for stocks? | Groww | Brokerage rule and minimum, who receives which part of the DP charge |
| Groww Help: Apart from brokerage, what fees am I charged? | Groww | The list of charges besides brokerage |
| Groww: Brokerage Charges & Pricing (penalties and other charges section only) | Groww | GST scope, auto square-off, pledge, MTF |
| CDSL tariff (flat charge per debit transaction, paragraph only) | CDSL | The depository's part of the DP charge |
| SEBI circular SEBI/HO/MRD/TPD-1/P/CIR/2024/92 (paragraph 5, principles a and b) | SEBI | "True to label": exchange and depository charges passed to clients must match what they receive |

## Known discrepancy, and how it is handled

Groww's help article and its pricing page quote different exchange transaction charge rates (NSE 0.00297% in the help
article, 0.00307% on the pricing page; BSE 0.00375% vs 0.00345% for most groups). The two official pages cannot both be
current, so the help-article lines are dropped from the text the explainer reads, and the explainer states no exchange rate.
The pricing page's delivery and intraday rate table is also left out, because it flattens into an ambiguous column mix when
read as text.

## Excerpts

The CDSL and SEBI files are verbatim excerpts of the relevant paragraphs, not the whole documents. Raw downloads are in
`sources/fees/raw/` (PDFs are git-ignored).
