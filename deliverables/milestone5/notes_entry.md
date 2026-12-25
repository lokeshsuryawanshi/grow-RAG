# Notes/Doc: the entry appended after approval

## Weekly Product Pulse and fee clarification: 2026-12-23
<!-- entry:0ac788b48133 -->

**Top themes:** App crashes and slowness (29% of low-rated reviews); High hidden fees (20% of low-rated reviews); Order execution & withdrawals (19% of low-rated reviews)

**Identified fee issue:** Brokerage and other charges on each trade: Customers find the brokerage and other fees unclear, often hidden, and unexpectedly high, with charges not fully disclosed before confirming trades.

### Weekly pulse

```text
Weekly Product Pulse | week ending 22 Dec 2026
Source: 703 low-rated Groww reviews, last 10 weeks.

Top themes
1. App crashes and slowness (29%): App crashes and slowness cause trade failures and frustration
2. High hidden fees (20%): High hidden fees lead to perceived scams and unexpected charges
3. Order execution & withdrawals (19%): Order execution delays and slow withdrawals hurt cash flow

User voices
- "worst app... i thought my mobile was slow.. actually this app is slow for trading.." (1 star)
- "brokerage charges are too high as compared to others....." (2 star)
- "The Groww app manipulates stock prices and trade execution, and also restricts or controls user activity during critical moments." (1 star)

Key observation: Fee confusion persists, with 22 reviews citing unclear brokerage and other charges before trade confirmation.

Actions
1. Audit trade confirmation UI for transparent fee disclosure
2. Prioritize performance fixes to reduce crashes and latency
3. Improve order routing and withdrawal processing times
```

### Explanation (support snippet)

- Brokerage is the lower of ₹20 or 0.1% of trade value per order, with a minimum charge of ₹5.
- When selling shares, DP charges are ₹3.50 (depository) plus ₹16.50 (platform) for males and ₹3.25 plus ₹16.50 for females, plus GST; the platform fee is waived for sell values under ₹100.
- Regulatory and statutory charges include STT 0.1% on delivery trades, 0.025% on intraday sells, stamp duty 0.015% on delivery buys, and SEBI turnover charge 0.0001% of trade value.
- GST of 18% is applied on all charges, including brokerage, DP charges, and regulatory fees.
- SEBI guidelines cap brokerage for equity delivery trades at 2.5% of the trade value.
- Charges recovered from end clients must be received by the market infrastructure institution in the same amount (True to Label principle).

**Sources:** https://groww.in/help/stocks,-f&o,-ipo-&-mtf/discoverable/what-are-the-different-charges-mentioned-in-the-report, https://www.sebi.gov.in/legal/circulars/jul-2024/charges-levied-by-market-infrastructure-institutions-true-to-label_84506.html

```json
{
  "date": "2026-12-23",
  "top_themes": [
    "App crashes and slowness (29% of low-rated reviews)",
    "High hidden fees (20% of low-rated reviews)",
    "Order execution & withdrawals (19% of low-rated reviews)"
  ],
  "weekly_pulse": "Weekly Product Pulse | week ending 22 Dec 2026\nSource: 703 low-rated Groww reviews, last 10 weeks.\n\nTop themes\n1. App crashes and slowness (29%): App crashes and slowness cause trade failures and frustration\n2. High hidden fees (20%): High hidden fees lead to perceived scams and unexpected charges\n3. Order execution & withdrawals (19%): Order execution delays and slow withdrawals hurt cash flow\n\nUser voices\n- \"worst app... i thought my mobile was slow.. actually this app is slow for trading..\" (1 star)\n- \"brokerage charges are too high as compared to others.....\" (2 star)\n- \"The Groww app manipulates stock prices and trade execution, and also restricts or controls user activity during critical moments.\" (1 star)\n\nKey observation: Fee confusion persists, with 22 reviews citing unclear brokerage and other charges before trade confirmation.\n\nActions\n1. Audit trade confirmation UI for transparent fee disclosure\n2. Prioritize performance fixes to reduce crashes and latency\n3. Improve order routing and withdrawal processing times",
  "identified_fee_issue": "Brokerage and other charges on each trade: Customers find the brokerage and other fees unclear, often hidden, and unexpectedly high, with charges not fully disclosed before confirming trades.",
  "explanation_bullets": [
    "Brokerage is the lower of ₹20 or 0.1% of trade value per order, with a minimum charge of ₹5.",
    "When selling shares, DP charges are ₹3.50 (depository) plus ₹16.50 (platform) for males and ₹3.25 plus ₹16.50 for females, plus GST; the platform fee is waived for sell values under ₹100.",
    "Regulatory and statutory charges include STT 0.1% on delivery trades, 0.025% on intraday sells, stamp duty 0.015% on delivery buys, and SEBI turnover charge 0.0001% of trade value.",
    "GST of 18% is applied on all charges, including brokerage, DP charges, and regulatory fees.",
    "SEBI guidelines cap brokerage for equity delivery trades at 2.5% of the trade value.",
    "Charges recovered from end clients must be received by the market infrastructure institution in the same amount (True to Label principle)."
  ],
  "source_links": [
    "https://groww.in/help/stocks,-f&o,-ipo-&-mtf/discoverable/what-are-the-different-charges-mentioned-in-the-report",
    "https://www.sebi.gov.in/legal/circulars/jul-2024/charges-levied-by-market-infrastructure-institutions-true-to-label_84506.html"
  ]
}
```

---
