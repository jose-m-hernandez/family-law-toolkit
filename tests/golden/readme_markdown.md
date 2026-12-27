family-law-toolkit v0.2.0 — not certified for court filing; not affiliated with DissoMaster or XSpouse

**Guideline child support (California Family Code section 4055)**

Amounts are monthly dollars, rounded to the nearest cent (halves round up).

This uses California Family Code sections 4055, 4061 and 4062 as operative September 1, 2024. It does not compute support under earlier or later versions of those sections.

**Inputs as given**

| Line | Value | Section |
|---|---|---|
| Parent A net disposable income | 9500.00 |  |
| Parent B net disposable income | 3500.00 |  |
| Parent A's share of time | 15% |  |
| Number of children | 3 |  |
| Hourly state minimum wage used | 21.00 | Lab. Code 1182.12 |

**Formula**

| Line | Value | Section |
|---|---|---|
| Total net disposable income, TN | 13000.00 | FC 4055(b)(1)(E) |
| High earner | Parent A | FC 4055(b)(1)(C) |
| High earner's share of time, H% | 15% | FC 4055(b)(1)(D) |
| K table row | 4 | FC 4055(b)(3) |
| K | 0.247604 | FC 4055(b)(3) |
| HN, the high earner's net disposable income | 9500.00 |  |
| Formula result, CS = K[HN - (H%)(TN)] | 1869.41 | FC 4055(a) |
| Children multiplier | 2 | FC 4055(b)(4) |
| CS times multiplier | 3738.82 | FC 4055(b)(4) |
| Paying parent | Parent A | FC 4055(b)(5) |
| Support amount | 3738.82 | FC 4055(a), (b)(4) |

This is the formula amount only. The formula amount is presumed correct, but a court may order a different amount for reasons listed in Family Code section 4057(b), such as an agreement between the parents or special circumstances. This report does not consider any of them.

**Low-income adjustment (FC 4055(b)(7); range under FC 4055(c))**

| Line | Value | Section |
|---|---|---|
| Threshold | 3640.00 = hourly minimum wage x 40 x 52 / 12 | FC 4055(b)(7) |

The paying parent's net disposable income is not less than the threshold, so the low-income adjustment does not apply (FC 4055(b)(7)).

**Additional child support (FC 4062)**

No additional child support costs were entered. This report does not say that none apply.

You enter net disposable income yourself. This version does not work it out from deductions (FC 4059).

You enter the share of time yourself. The default-proceeding rule (FC 4055(b)(6)) is not applied.

The per-child allocation (FC 4055(b)(8)) is shown only if you add --same-time-sharing-arrangement yes. It does not apply when the children have different time-sharing arrangements.

California Family Code section 3830(a) bars a court from using computer software to assist in determining child or spousal support unless the software conforms to Judicial Council rules of court. This toolkit is not certified.

This report is arithmetic on the figures you entered. It is not legal advice and is not a substitute for the advice of an attorney.
