# Local inventory, reservations and preparation scenarios

Implemented 4 December 2026 at the user's request. All inputs and computation stay local. These are conditional simulations, not measured inventory or calibrated ML probabilities.

## Coverage and chronology

The current planning snapshot is 17 November 2017, 00:00. The three presets populate every product in every existing seller profile: 4,112 product occurrences across 3,095 profiles, or 12,336 filled occurrences across the three presets. Only 518 profiles have received open orders: 1,094 seller-order jobs / 1,091 distinct customer orders / 1,280 units. The remaining profiles are not presented as having received work that does not exist.

The evidence catalog covers all 32,951 original product IDs for category fallback; this does not imply observed stock at every seller. Demand evidence uses item rows whose purchase AND approval timestamps are strictly before the cutoff and whose purchase is in the preceding 28 calendar days. Recent demand uses the final 7 days within that window. Final order status, future Black Friday orders, future reviews and subsequent delivery outcomes are not used.

## Reservation proxy

- Use seller/SKU units in 28 days and 7 days, with a low-volume blend toward seller/category average units per active SKU; fall back to category averages if the SKU has no recent history.
- SKU weight in the blend is `units_28d / (units_28d + 5)`.
- Recent/prior demand ratio is clipped to 0.5–2.0. Use SKU trend with at least four observed units, otherwise the group trend. Projected new demand over four days is `blended_daily_rate × 4 × (0.5 + 0.5 × trend_ratio)`.
- Other reservations are rounded projected demand × 0.5 for trend/ready, and × 1.5 under stock pressure. A low-volume SKU can legitimately have a rounded assumption of zero.
- These are assumed commitments for NEW work outside the received-order plan. The current plan's quantities remain separate, so the same pending orders are not counted twice.

## Three presets

| Preset | Stock | Time and staff |
|---|---|---|
| ตามแนวโน้ม / trend | Current unprepared units + estimated other reservations + demand buffer. Buffer cover: small 7 days, medium 4, large 2, unknown 3. | Historical estimated workers; 75% available packing time. |
| สต็อกตึงตัว / tight | Keep 85%/70%/50%/65% of trend gross stock for small/medium/large/unknown goods, using seeded discrete rounding. Larger estimated other reservations compete for this stock. | Packing times ×1.10/1.25/1.40/1.30 respectively; 80% of estimated staff, rounded with a minimum of one; 65% available time. |
| เตรียมพร้อม / ready | Cover current unprepared units, other reservations and at least the trend buffer. It never reduces stock compared with trend. | At least one extra worker, sufficient workers for the total workload and any two-person items, capped at 50; 85% available time. |

Normal SKU times use the existing weight/volume rules: small 2/3/4, medium 4/6/8, large 8/12/20, unknown 3/6/10 minutes (low/mode/high). Missing dimensions use category medians from products observed before the cutoff. Products at least 15kg or 100,000cm³ assume two workers per unit. Timing and staffing remain explicitly estimated.

Original order IDs, quantities, prepared status, deadlines, prices and start time are retained in every preset. All cases use the same simulation seed. Already missed deadlines remain missed; 343 sellers have at least one job overdue before the snapshot. These assumptions cannot recover past time.

## Financial assumptions

All presets share these drivers to isolate operational differences: 20% of late-work exposure loses sales, 25% contribution margin after variable costs/fees, SKU variable costs assumed at 75% of the displayed SKU price, R$3 coordination per late job, expedited-shipping surcharge at 35% of the historical median freight reference, and extra rework labor at 25% of base packing time. Penalties/refund fees are explicitly assumed zero; employer loading is zero, meaning base wages only. Platform commission is an illustrative 10% and stays separate from seller loss. These rates are not inferred actual margins, cancellations or Olist contracts.

The existing financial engine prioritizes the entered 25% margin over SKU costs. Users can clear that margin to use SKU costs, subject to the existing cost/price checks. Saved plans retain the full assumption metadata and edited cases are labeled as modified.

## Source map (internal only)

```mermaid
flowchart LR
 CSV[Local Olist CSVs] --> H[ml/assumption_data.py]
 H --> E[operations_assumptions.json]
 E --> S[domain/assumptions.py]
 RAW[Original seller scenario] --> S
 S --> API[api/operations.py]
 API --> UI[AssumptionPanel + OperationsApp]
 UI --> EV[Existing local evaluate engine]
 EV --> SAVE[SQLite case plus provenance]
```

- Build with `Run.ps1 assumptions`. `Run.ps1 operations` and the existing operations-data build also regenerate assumptions after writing the historical snapshot.
- Evidence: `artifacts/operations_assumptions.json`.
- Exhaustive computed outcomes: `artifacts/operations_scenario_results.json`.
- UI defaults to trend for newly opened historical shops. The original data remains selectable; applying a preset explicitly replaces the currently displayed plan and does not overwrite saved cases.
- Browser runtime makes no external data, AI or font requests. Model-test pages and Graphify remain internal.

## Queue projections — 4 December 2026

The scenario-results artifact also contains queue summaries generated by `domain/queue_readiness.py`, with version and SHA256 signature over the scenario engine and local data. The API rejects stale projections and leaves risk unknown. The queue's primary risk is the same scenario's base-case late-job count; history scores remain secondary. Source deadlines are classified against the frozen cutoff, not the present date. Saved cases remain separate from these reproducible preset projections.
