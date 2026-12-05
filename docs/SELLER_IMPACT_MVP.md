# Seller impact MVP

## User decision and purpose

ร้านค้าเป็นผู้รับผลกระทบหลัก แพลตฟอร์มเป็นส่วนเสริม เป้าหมายคือให้ทีมเปิดร้านที่เสี่ยงแล้วอธิบายได้ว่า หากแคมเปญนี้ส่งถึงลูกค้าไม่ทัน จะมีออเดอร์และมูลค่าสินค้าเท่าไรที่เสี่ยง และภายใต้สมมติฐานทางการเงินของร้าน จะเสียกำไรหรือมีค่าแก้ปัญหาเท่าไร

This is a local historical prototype for one four-day campaign. It does not establish actual preparedness, actual financial loss, intervention effectiveness or a twelve-month return. It uses no external data or AI API.

## Three evidence levels

1. **Observed history:** seller late handoff and late customer arrival counts, denominators, and aggregate review comparisons. These are different outcomes. A late customer arrival does not establish seller fault.
2. **Exposure scenario:** editable campaign order volume × assumed per-order late-arrival rate × historical merchandise value per seller-order. Exposure is not lost sales. The rate is an explicit scenario input, initially smoothed from history, not the existing classifier's probability of any late handoff in a seller window.
3. **Financial scenario:** optional lost-sales fraction, seller contribution margin and added handling cost. Unknown values remain null. Platform commission loss is an optional separate output.

## Screen and demonstration

Open `/?view=loss`, select one of the 1,622 sellers in the existing prediction cohort, inspect historical counts, and adjust campaign assumptions. The seller plan drawer links directly to this seller's impact screen. The guided demo's third step now opens this screen.

Initial financial inputs are blank. `ใช้ตัวอย่างสมมติ` explicitly supplies illustrative percentages and cost; it does not claim they were learned from Olist. Results become stale and are hidden when inputs change until recalculated. The review evidence table remains below the calculation. Seller IDs identify stores because seller names are absent from the dataset.

## Data and time boundaries

`ml/loss_evidence.py` reads orders, items and reviews from the original nine-table source and combines seller identities and frozen volume forecasts from existing dashboard artifacts. Item rows are aggregated before joining; multi-seller orders are excluded from delivery/review comparisons to avoid attributing an order-wide timestamp or score to one seller. Merchandise values exclude freight and use each seller's own item value.

History purchases: 2017-09-22 inclusive to 2017-11-17 exclusive. Only carrier handoffs, completed arrivals and review responses known before the issue date can enter the corresponding historical summaries. Review comparisons also require a response after receipt. Timestamp-order checks exclude inconsistent records. Selecting completed, reviewed orders introduces completion and response bias; the low historical arrival rate can underestimate risk in unresolved orders.

Global arrival history: 6,010 eligible completed single-seller orders, 111 late. Post-receipt reviews: late arrivals 10 low scores out of 49 reviews (20.4%); on-time arrivals 436 out of 5,395 (8.1%). These are associations in this restricted cohort, not causal estimates and not all reviews in Olist.

Default per-order rate = `(seller late arrivals + 20 × global late-arrival rate) / (seller completed arrivals + 20)`. Show seller history counts and flag fewer than 20 completed observations. The volume default comes from the validation-selected forecast, whose Black Friday order WAPE is 83.04%; the UI asks users to stress-test volume and rate. No new model is trained for financial loss.

## Calculation contract

Let N = campaign orders, p = assumed late-arrival fraction, V = merchandise value per order, c = assumed fraction of late orders losing the full sale, m = seller contribution margin after variable costs and platform fees, h = additional handling cost per late order, and f = optional platform commission fraction.

| Output | Formula | Interpretation |
| --- | --- | --- |
| Expected late orders | N × p | May be fractional; expected count |
| Merchandise exposure | N × p × V | Not lost revenue |
| Hypothetical lost sales | N × p × V × c | Assumes whole-order lost sales, not observed cancellations |
| Hypothetical lost contribution | N × p × V × c × m | Excludes costs already represented by margin |
| Extra handling | N × p × h | Additional costs, not included again in margin |
| Seller loss scenario | lost contribution + extra handling | Calculated only when all required finance inputs are supplied |
| Platform commission loss | hypothetical lost sales × f | Separate; never add to seller loss |

Example **assumptions**, not dataset findings: 100 orders, BRL 200 merchandise/order, 20% late, 10% of late orders losing sales, 20% contribution margin, BRL 5 additional handling/late order → 20 late orders, BRL 4,000 exposure, BRL 400 lost sales, BRL 80 lost contribution + BRL 100 handling = BRL 180 seller loss scenario. Optional 10% platform fee produces BRL 40 separately. This is not a break-even calculation for the preparation plan.

## Implementation and acceptance

- `GET /api/loss/evidence?seller_id=...` returns the selected profile, cohort choices, historical context and methodology. Unknown seller: 404; missing evidence artifact: 503.
- `POST /api/loss/estimate` validates nonnegative finite values, percentage bounds and extra fields. No classifier score is accepted as a per-order rate.
- `Run.ps1 evidence` rebuilds evidence without fitting models. `Run.ps1 train` refreshes it after training. Restart the API after rebuilding cached artifacts.
- Tests check temporal boundaries, seller grain and review count reconciliation; explicit arithmetic; missing versus zero finance; monotonic scenario exposure; invalid inputs; seller selection; stale results; mobile layout; guided demonstration and zero external HTTP calls.

Delivery increment: evidence contract → calculation API → seller-focused screen and guided demo → verification. Sprint Review can use the screen, the example above and the test report. Team feedback and retrospective remain for the user's discussion; none are fabricated.

## Next evidence needed

Actual inventory, packing capacity, cancellation/refund reasons and timing, sunk costs after refunds, seller margins, handling costs and commission rates would be needed to validate monetary estimates. An intervention pilot with comparable control sellers is needed to determine whether preparation causes fewer late orders and higher contribution. Review scores alone cannot price reputation, repeat purchase or future revenue loss.
