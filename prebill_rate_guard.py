"""
ATP Energy - Pre-Bill Rate Guard (Proof of Concept)
====================================================
AI use case #1: automated pre-bill exception detection.

Scans an order extract BEFORE invoice release and flags:
  1. RATE_VARIANCE     - billed_rate > contracted_rate (overbilling risk)
  2. DUPLICATE_CONFLICT- same order_id with conflicting financial fields
  3. STATUS_QTY_MISMATCH - PARTIAL status but full quantity delivered,
                           or DELIVERED/PARTIAL with missing quantities
Output: a prioritized exception queue (CSV) with estimated dollar impact,
ready for the billing team's review queue.

Run:  python prebill_rate_guard_poc.py orders.xlsx
"""
import sys
import pandas as pd

def load_and_normalize(path):
    o = pd.read_excel(path) if path.endswith('.xlsx') else pd.read_csv(path)
    o['status_norm'] = o['status'].astype(str).str.strip().str.upper()
    o['energy_norm'] = o['energy_type'].astype(str).str.strip().str.upper()
    return o

def flag_exceptions(o):
    ex = []
    # --- 1. Duplicate conflicts (same order_id, conflicting financials) ---
    key = ['qty_ordered','qty_delivered','billed_rate','contracted_rate','status_norm']
    dups = o[o.duplicated('order_id', keep=False)]
    for oid, g in dups.groupby('order_id'):
        if len(g[key].drop_duplicates()) > 1:
            ex.append({'order_id': oid, 'rule': 'DUPLICATE_CONFLICT',
                       'detail': f'{len(g)} rows with conflicting values',
                       'est_impact_usd': float((g['qty_delivered'].max() or 0) *
                                               (g['billed_rate'].max() - g['billed_rate'].min()))})
    canon = o.sort_values('qty_ordered', na_position='first').drop_duplicates('order_id', keep='last')
    # --- 2. Rate variance (overbilling) ---
    rv = canon.dropna(subset=['billed_rate','contracted_rate','qty_delivered'])
    rv = rv[rv['billed_rate'] > rv['contracted_rate']]
    for _, r in rv.iterrows():
        ex.append({'order_id': r['order_id'], 'rule': 'RATE_VARIANCE',
                   'detail': f"billed {r['billed_rate']:.4f} vs contracted {r['contracted_rate']:.4f}",
                   'est_impact_usd': (r['billed_rate'] - r['contracted_rate']) * r['qty_delivered']})
    # --- 3. Status / quantity integrity ---
    sq = canon[(canon['status_norm'] == 'PARTIAL') &
               (canon['qty_delivered'] >= canon['qty_ordered'])]
    for _, r in sq.iterrows():
        ex.append({'order_id': r['order_id'], 'rule': 'STATUS_QTY_MISMATCH',
                   'detail': 'PARTIAL status but full quantity delivered', 'est_impact_usd': 0.0})
    mq = canon[canon['status_norm'].isin(['DELIVERED','PARTIAL']) &
               (canon['qty_delivered'].isna() | canon['qty_ordered'].isna())]
    for _, r in mq.iterrows():
        ex.append({'order_id': r['order_id'], 'rule': 'MISSING_QTY',
                   'detail': f"{r['status_norm']} order missing quantity field", 'est_impact_usd': 0.0})
    return pd.DataFrame(ex).sort_values('est_impact_usd', ascending=False)

if __name__ == '__main__':
    path = sys.argv[1] if len(sys.argv) > 1 else 'orders.xlsx'
    o = load_and_normalize(path)
    q = flag_exceptions(o)
    q.to_csv('prebill_exception_queue.csv', index=False)
    print(f"Orders scanned:            {o['order_id'].nunique():>8,}")
    print(f"Exceptions flagged:        {len(q):>8,}")
    for rule, g in q.groupby('rule'):
        print(f"  {rule:<22} {len(g):>6,}   est. impact ${g['est_impact_usd'].sum():>12,.2f}")
    print(f"Total estimated impact:    ${q['est_impact_usd'].sum():>12,.2f}")
    print("Exception queue written to prebill_exception_queue.csv")
