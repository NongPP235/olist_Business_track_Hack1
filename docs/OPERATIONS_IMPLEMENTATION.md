# Olist Operations local implementation

Delivered 2026-12-03. Stack: **React + TypeScript + Vite / FastAPI / existing local models / SQLite**. No external data or AI API, authentication provider, carrier service or live marketplace connection is used. Wage references are static local records with source/year metadata.

## Open and run

- Website: http://127.0.0.1:8000/ (Operations queue).
- New manual scenario: http://127.0.0.1:8000/?ops=lab.
- Saved cases: http://127.0.0.1:8000/?ops=saved.
- Older tools remain accessible via `?view=overview`, `?view=loss`, `?view=simulation` and `?view=design`. Model evaluation reports are internal files only; the model-results navigation/page and old `?view=models` entry were removed by user request on 2026-12-03.
- From campaign-web: `Run.ps1 operations` rebuilds local historical order evidence; restart `Run.ps1 serve` afterward to refresh cached data. `Run.ps1 train` also rebuilds this evidence after training. No additional model training was needed for the capacity simulator.

## Implemented source map

| Capability | Current implementation |
| --- | --- |
| Historical Olist queue | ml/operations_data.py; GET /api/operations/queue; OperationsApp.tsx |
| Seller-order lines and catalog | GET /api/operations/sellers/{seller_id}; OpsEditors.tsx OrderQueue/InventoryEditor |
| Shared per-SKU stock, other/current reservations and dated inbound | domain/operations.py allocations; inventory editor |
| Size-based time assumptions and multi-person units | size_estimate, Product; editable low/mode/high times and people_per_unit |
| Shifts, work calendars and paid labor | TeamPlanner; calendar/advance/schedule in domain/operations.py |
| Scenario late-handoff fractions | evaluate; shared SKU timing draws, fixed seed, explicit missing-data state |
| Detailed and aggregate manual modes | Scenario contract; OrderQueue/AggregateEditor; aggregate does not invent order identities or per-order financial loss |
| Seller loss categories and separate platform commission | financials; FinanceEditor and OpsResults.tsx ImpactBreakdown |
| Base/current comparison | PlanComparison; additional paid labor shown separately from delay losses |
| Local persistence | api/operations.py; local_data/operations.sqlite3; immutable case payload/result snapshots |
| Observed preparation and handoff data | per-case observations API and ObservationPanel; no automatic training |
| Existing trained models | Existing ML artifacts and historical score retained unchanged, separate from scenario risk |

## Dataset boundaries

Snapshot is 2017-11-17 00:00 using original approval/handoff timestamps. Default working start at 08:00 is an editable assumption. Approved-before-snapshot orders with no handoff observed before the snapshot yield **518 sellers, 1,094 seller-order tasks, 1,091 unique customer orders and 1,280 item units**. All 3,095 catalog sellers can be resolved, but the received-work queue includes sellers with observations only.

Five extraction checks reconcile units and seller-order grain and exclude future approvals/purchases and already observed handoffs. Final order_status is not used as a historical status log. Cancellation and preparation event history cannot be fully reconstructed. Forecasts are not injected as already received orders. Product display names are category/short-ID labels, not real missing product names.

Original CSVs remain unchanged. Stock, reservations, labor, timing and finance are unknown, estimated or user-entered as labeled. Paid wages are based on shift hours; utilization reduces capacity, not wages. Stock assigned to current-plan work is not subtracted twice. Units already prepared are excluded from unpicked stock demand.

## Risk and finance contract

Inventory summary destination column (2026-12-05): `ml/operations_data.py:destinations_by_order` left-joins order `customer_id` to the unique customer table and carries `customer_state` as optional `Order.destination_state`. This is customer destination, not seller origin. `opsTypes.ts:destinationsBySku` collects distinct states only from pending, unprepared product lines. `OpsSections.tsx:InventorySummary` displays local full-name labels from `brazilStates.ts`, preserves partial missing-state notices, and distinguishes no remaining work from aggregate plans without order destinations. Original/example/manual plans without this metadata remain valid and never receive invented destinations. Inbound stock and its scheduling rules remain available internally and in inventory editing. Coverage is recorded in `operations_data.json:destination_coverage`.

- Historical model score concerns ANY late seller handoff in a four-day window, and is not treated as a per-order probability.
- Scenario risk is a conditional fraction of runs from assumed SKU time ranges, shared across units per SKU. It is not calibrated probability, causal benefit or late customer-arrival risk.
- Scheduler uses earliest deadlines, shared calendars, unit tasks with required team size and label/check tasks; work may continue across shifts. Orders with known missing stock wait rather than consuming packing capacity. Conditional finish times with missing stock are labeled; no final risk/financial estimate is issued until essential inputs are complete.
- Required headcount is conditional on goods being available and does not overwrite available workers. Additional workers cannot fix missing stock or restore an already missed cutoff.
- Contribution uses entered margin after variable costs/fees, or complete SKU variable costs. Cost above price leaves the contribution-loss estimate unresolved for review, rather than inventing profit. Unspecified financial categories remain null; zero requires an explicit assumption.
- Loss is lost contribution plus distinct delay-induced costs. Original shift wages are not added to loss. Whole exposure, lost sales and refund amounts are not added repeatedly. Platform commission is optional and separate.
- Employer loading remains an editable input. Without it, displayed pay and rework labor are wage-only figures.

## Demonstration arithmetic

`ลองแผนตัวอย่าง` loads three explicitly illustrative orders. Fixed example unit times give 12 units, 72 person-minutes, one missing unit, two late tasks and BRL17.04 scheduled wages. Example order B uses a 09:15 cutoff to demonstrate packing capacity when unit tasks run in parallel; these are illustrative inputs, not claims about original order records.

At assumed 20% lost sales and 25% margin: BRL600 exposure ×20% ×25%=BRL30 lost contribution, plus BRL10 handling and BRL16 expedited freight = **BRL56**. Adding workers from 2 to 4 leaves the missing-stock task at **BRL33** risk impact. Filling that stock in the scenario gives BRL0 assumed loss, with BRL17.04 additional scheduled pay; the displayed net scenario gain is BRL38.96. This is not actual recovered profit.

## Verification and remaining work

Backend tests cover arithmetic, shared stock, reservations, missing versus zero, inbound deadlines, shift gaps, multi-person work, time bottlenecks, nullable finance, aggregate mode, validation, SQLite reload and observation storage. Browser tests cover queue filters, per-order inputs, scenario changes, comparisons, saved-case refresh, observations, mobile layout and blocking all external HTTP resources. Evidence is saved under artifacts/operations_delivery_report.json when the delivery run is finalized.

The local increment is implemented. Real operator usability sessions, observed timing calibration, an intervention/control pilot, Brazilian Portuguese UI, multiuser identity/authorization and public deployment remain future work. No Sprint Review feedback or retrospective has been invented.

## Read-first inventory and team panels (2026-12-04)

- `frontend/src/OpsSections.tsx` implements data summaries and local edit drafts for inventory/stock and team/time. Edit, Confirm and Cancel actions sit below the section.
- `frontend/src/OpsEditors.tsx` retains the original controls as `InventoryFields` / `TeamFields`. Confirming inventory updates product fields, aggregate quantities and only the affected order-line prices; cancelling changes no plan values. Team confirmation updates only the team.
- `OperationsApp.tsx` blocks evaluation, case saving and context/tab switches while a section draft is open, warns before leaving the page, and marks results pending until confirmation/cancellation. SQLite saving remains the separate existing Save plan action.
- Unknown stock/cost values remain distinct from zero. Wage references, scheduling, finance contracts, local APIs and fitted models are unchanged.
- Buttons use rounded rectangles with a blue primary/outlined secondary style. Hover/focus/pressed states and reduced-motion behavior are verified. Browser journeys include confirmation, cancellation without leaked values, local persistence and invalid timing bounds.

## Data-derived assumption presets (2026-12-04)

See [ASSUMPTION_SCENARIOS.md](ASSUMPTION_SCENARIOS.md) for formulas, provenance and financial assumptions. All 518 active shops now have three complete assumed plans, selected through AssumptionPanel.tsx. Original scenarios remain available. domain/assumptions.py adds stock, reservation proxies, size-based preparation and explicitly assumed finance without changing received order IDs/quantities/deadlines. ml/assumption_data.py uses only approved purchases in the 28 days before the snapshot, with a 7-day trend and category fallback. Scenario metadata survives SQLite save/reload.

## Queue readiness increment — 4 December 2026

The queue now starts with shops without overdue jobs, with separate overdue/all groups. Observed current snapshot counts are 175 / 343 / 518 shops. These are mutually exclusive shop groups, not per-order filters: 78 overdue shops also have future work, shown explicitly in each row. Original deadlines and source statuses remain unchanged; dates include the year because some records originate in 2016. All deadline groups use the frozen 17 November 2017 cutoff, never the computer's current date.

The six columns are seller/city, deadline status, jobs/units, scenario risk, operational issues and open plan. Risk is the base-case late-handoff job count for the chosen trend/tight/ready scenario. Stock gaps, additional workers and time/shift issues are shown as reasons; historical model scores are secondary disclosures. Assumed stock and workers are explicitly unconfirmed. Selecting a scenario in the queue opens that same scenario in the workspace and retains it on refresh. Saved cases do not silently replace the selected scenario's results.

Source path: `domain/queue_readiness.py` -> `ml/assumption_data.py` -> `artifacts/operations_scenario_results.json` -> `api/operations.py` -> `frontend/src/OpsQueue.tsx`. Projected results carry an engine/data signature; stale projections return unknown risk rather than a fabricated zero. Rebuild with `Run.ps1 assumptions` (or `operations`) and restart the local server. No model retraining or external service was introduced. Tests: `tests/test_queue_readiness.py` and the queue browser journey in `frontend/e2e/operations.spec.ts`.

## Per-order warehouse column — 5 December 2026

The main order table now displays "ของที่มีในคลัง" from each SKU on_hand input, before subtracting reservations. OrderStock in OpsEditors.tsx shows multiple SKUs separately and does not add a shared pool once per line/order. Unknown stock remains unknown. Reservation counts and assumed sources accompany the value; evaluated shortages remain in expanded order lines. Existing backend allocation, timeline and financial formulas are unchanged. The scoped Operations browser suite passed 10 checks, including multi-SKU/shared-stock, raw unknowns, the 10-on-hand/2-short scenario and mobile layout.

## Finance display/edit increment — 5 December 2026

The finance-impact panel now shares the Inventory/Team EditableSection workflow. OpsSections.tsx FinanceSummary shows all eight inputs as read-only values with units, including distinct unknown/zero states and separate Olist commission. Its bottom Edit action opens FinanceFields from OpsEditors.tsx. Confirm copies only finance into the plan; Cancel drops the local draft. Native numeric bounds apply before commit. Example and zero-cost shortcuts are type=button and cannot implicitly submit the form. Parent OperationsApp blocks evaluation, saving, navigation and context switches while editing. No backend formulas or model artifacts changed. The Operations browser suite passed 12 checks, covering cancellation, confirmed recomputation, invalid percentages, unknown versus zero and mobile layout.

## Campaign frontend removal — 5 December 2026

App.tsx now mounts OperationsApp exclusively. The former overview/sellers/loss/design pages, footer link, standalone LossAssessment/DemoGuide/legacy types and page CSS are deleted. All old view parameters, including earlier model/simulation/graph links, return to Operations. Current queue, shop plans, manual lab and SQLite cases remain the product UI. Website and API metadata now say Olist Operations. Original data, training/evaluation artifacts and historical backend calculators remain internal. Verification: build passed, 68 backend and 22 browser checks passed, plus one loaded-screenshot recheck. Runtime checks found zero external HTTP requests and retired URLs do not trigger legacy API calls.
