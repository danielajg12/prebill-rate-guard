# Pre-Bill Rate Guard — working demo

Automated pre-bill exception detection for energy order billing.
Built as the AI use case #1 demo for the ATP Energy billing-integrity analysis.

**What it does:** scans an order extract *before* invoices go out and flags every order
that should not be billed as-is, ranked by estimated dollar impact.

![Run on the full 22-month assessment extract](poc_output.png)

| Rule | What it catches | Why it matters |
|---|---|---|
| `RATE_VARIANCE` | billed rate above the contracted rate | direct overbilling — every dollar here reaches a customer invoice |
| `DUPLICATE_CONFLICT` | same order id appearing twice with different financial values | one of the two rows is wrong; billing from the wrong one over- or under-charges |
| `STATUS_QTY_MISMATCH` | order marked PARTIAL but the full quantity was delivered | corrupts SLA and fulfillment reporting |
| `MISSING_QTY` | DELIVERED / PARTIAL order without quantity fields | cannot be verified or billed defensibly |

## Run it

```bash
pip install pandas
python prebill_rate_guard.py sample_orders.csv
```

No real customer data is included. `sample_orders.csv` is a synthetic 8-order extract
built so that every rule fires at least once.

## Example — an order goes in, a flag comes out

`ORD-0004` enters the extract like this:

| order_id | qty_delivered | billed_rate | contracted_rate | status |
|---|---|---|---|---|
| ORD-0004 | 2,000 | **0.0895** | 0.0840 | DELIVERED |

The billed rate is above the contract, so it lands in the exception queue *before*
the invoice is released:

```
order_id  rule           detail                               est_impact_usd
ORD-0004  RATE_VARIANCE  billed 0.0895 vs contracted 0.0840   11.00
```

The billing team reviews the queue, corrects the rate, and the $11 never reaches
the customer's invoice. Same mechanics at scale: on the full 22-month assessment
extract (49,408 orders), this scan produced **7,546 flags on 7,387 unique orders**
(some orders trip more than one rule): 6,785 above-contract rates worth roughly
**$354K**, 123 duplicate financial conflicts, 293 status-vs-quantity flags and
345 finalized orders with missing quantities.

## Output

`prebill_exception_queue.csv` — one row per exception, sorted by estimated dollar
impact, ready for a billing review queue or a ticketing integration.

```
Orders scanned:                   8
Exceptions flagged:               6
  DUPLICATE_CONFLICT          1   est. impact $        8.25
  MISSING_QTY                 1   est. impact $        0.00
  RATE_VARIANCE               3   est. impact $       48.27
  STATUS_QTY_MISMATCH         1   est. impact $        0.00
```

## Roadmap — from rules to model

1. **Now (this demo):** deterministic rules. Zero false positives on rate variance —
   an order is either above its contract or it is not.
2. **Next 30 days:** deploy the rules in the billing cycle, log reviewer outcomes
   (confirmed / dismissed) on every exception.
3. **Next quarter:** train an anomaly model on the labeled queue to catch patterns
   the rules cannot express (unusual rate–volume combinations, account-level drift),
   with the rules kept as a safety floor.

## Part of a larger analysis

This demo implements use case #1 of the ATP Energy billing-integrity readout.
The companion **live KPI dashboard** — monthly revenue, fulfillment, overbilling
exposure and data quality, with PRE/POST migration filters — is here:
**[danielajg12.github.io/atp-energy-dashboard](https://danielajg12.github.io/atp-energy-dashboard/)**

---
Daniela Jiménez · ATP Energy Data Analyst Assessment
