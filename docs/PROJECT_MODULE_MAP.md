# Project module map

Updated 2026-12-05. This is a developer navigation map. Graphify remains local and is not served by the website. The application and future plan use no external data or AI API; wage references are static local inputs with source/year metadata.

| Section | Current source entry points | Implemented boundary | Planned extension |
| --- | --- | --- | --- |
| data | ml/dataset_import.py, scripts/ingest_olist.py, api/evidence_store.py, ml/train.py, ml/operations_data.py | Nine source tables in private Supabase schema, validated publication of derived read models, offline files without DATABASE_URL | Actual live status/event data after operator validation |
| models | ml/train.py, ml/predict.py, model artifacts | Demand baselines, historical any-late-handoff seller-window score | Calibration with observed preparation/capacity data; no fabricated labels |
| api | app.py (cloud), api/main.py (local), api/operations.py, api/repository.py | Operations validation/evaluation with local SQLite or Supabase PostgreSQL; live backend and DB roundtrip verified 2026-12-05 | Frontend cloud verification; multiuser authorization |
| frontend | App.tsx → OperationsApp.tsx, OpsQueue, OpsSections, OpsEditors, OpsResults, opsTypes, operations.css | Operations-only queue, seller workspace, detailed/aggregate manual inputs, saved cases; all old campaign pages removed | Brazilian Portuguese localization and operator studies |
| inventory | domain/operations.py allocations; OpsSections InventoryEditor; OpsEditors OrderQueue/OrderStock | Shared per-SKU stock, reservations, prepared quantities and inbound allocation; gross warehouse stock in order rows | Reconcile with measured inventory events |
| staffing | domain/operations.py scheduling; OpsSections TeamPlanner; OpsEditors TeamFields | Read-only team summary with section draft edits, estimated packing time and paid shifts | Measured timing and actual staff calibration |
| finance | domain/operations.py financials, OpsResults ImpactBreakdown/PlanComparison; older loss/scenario modules | Seller-first assumed contribution loss plus distinct delay costs, comparison with added pay, optional separate platform fee | Validate margins/refunds and intervention effectiveness with real observations |
| operations_plan | docs/OLIST_OPERATIONS_WORKSPACE_PLAN.md, docs/OPERATIONS_IMPLEMENTATION.md, api/operations.py, domain/operations.py | Local increment implemented, including scenario persistence and observation capture; original wireframe remains illustrative | Operator studies, calibrated risk, multiuser access and deployment remain PLANNED |
| quality | tests/test_operations.py, tests/test_api.py, tests/test_loss.py, frontend/e2e | Allocation/deadline/cost/persistence tests and browser journeys including zero-external-HTTP checks | Actual operator study, out-of-sample operational calibration and causal pilot |
| tooling | scripts/build_graph.py, scripts/graph_sections.py, scripts/run.py, Run.ps1, ../AGENTS.md | Internal Graphify extraction, section exports and local query entry point | Refresh the graph after material source changes; never add it back to product navigation |

## Existing paths to inspect before changing behavior

- Historical risk/demand (internal): api/main.py → ml/predict.py → trusted model artifacts; the old seller-selection UI was removed.
- Current stock/staffing: OpsEditors/OpsSections → POST /api/operations/evaluate → domain/operations.py.
- Current seller impact: OpsResults → operations result finance. Historical api/loss.py and loss_evidence.json remain internal; LossAssessment.tsx is deleted.
- Historical platform intervention calculation (internal): api/scenario.py simulate; its former Simulator page is deleted.

## Implemented Operations path

OperationsApp → GET /api/operations/queue and seller workspace → POST /api/operations/evaluate → Scenario validation → evaluate → allocations / schedule → financials → OpsResults. POST /api/operations/cases recomputes and saves immutable snapshots through api/repository.py (PostgreSQL when configured, SQLite otherwise); observations store user-entered measured preparation/handoff data. No automatic training is performed from these observations.

Cloud source update 2026-12-05: `frontend/api/proxy.ts` forwards same-origin `/api` to server-only `OLIST_API_ORIGIN`; root `app.py` includes only Operations routes. `api/evidence_store.py` now loads all three signed Operations read models from Supabase in DB mode, without local artifact fallback. Migration `202612050002_olist_dataset.sql` creates all nine raw `olist_source` tables and release/checkpoint tables in `olist_app`; `Run.ps1 ingest-data --apply` imports/resumes and publishes only after count/hash/money/FK validation. Actual import and byte-identical Local parity passed: 1,550,922 rows, 3,095 sellers and 518 shops with pending work. `/api/operations/dataset` exposes nonsecret release metadata. Cloud packaging excludes artifact files. Plans/observations use the same repository as before. Business evidence remains the supplied historical data and explicit scenarios; raw-table edits do not automatically rebuild a release.

The existing any-late-window classifier is not a per-order late probability. Manual worker/stock changes feed the scenario evaluator and are not represented as features the existing classifier learned. Handoff lateness and customer-arrival lateness remain distinct event types. See OPERATIONS_IMPLEMENTATION.md for delivered scope; do not label implemented local features PLANNED merely because they also appear in the original design document.

## Internal graph use

Live checkpoint 2026-12-05: backend https://olist-business-track-hack1.vercel.app previously passed PostgreSQL case/observation roundtrips; frontend https://olist-business-track-hack1-v2.vercel.app is hosted. Verify both deployments separately after this source update: `/api/health` must report data_source=supabase_postgresql and `/api/operations/dataset` must show nine tables and 1,550,922 rows. Active local credentials remain only in ignored `.env`. See artifacts/live_backend_verification_report.json and artifacts/supabase_dataset_*_report.json for the corresponding checks; local parity alone does not prove cloud rollout.

Start at `graphify-out/SECTIONS.md` from the workspace root, or `../../graphify-out/SECTIONS.md` relative to this document's folder. Section JSONs include focus nodes and explicitly marked neighboring boundary nodes, so dependencies crossing sections remain visible without copying the entire graph into every section.

From campaign-web:

```powershell
.\Run.ps1 graph query "OperationsApp evaluate" --budget 1000
.\Run.ps1 graph query "staffing" --graph graphify-out/sections/staffing.json --budget 800
.\Run.ps1 graph sections
```

Queries are local graph traversal and source retrieval, not an LLM/API call. Refresh extraction through the installed Graphify skill; `graph sections` only regenerates sections from the already-built graph and does not rescan code.

UI data display and section drafts: `frontend/src/OpsSections.tsx` → `InventoryFields` / `TeamFields` in `OpsEditors.tsx`; coordinated by `OperationsApp.tsx`. Read-only summaries, bottom edit actions and confirm/cancel behavior are implemented.

Assumption scenarios: `ml/assumption_data.py` → `artifacts/operations_assumptions.json` → `domain/assumptions.py` → `api/operations.py` → `frontend/src/AssumptionPanel.tsx` and `OperationsApp.tsx` → existing evaluate and SQLite save. See `docs/ASSUMPTION_SCENARIOS.md`. Three scenarios are implemented; actual reservation/inventory integrations and causal validation remain future work.

### Queue readiness update, 4 December 2026

Implemented: `frontend/src/OpsQueue.tsx` renders deadline groups, scenario filter, actionable issues and secondary historical scores. `domain/queue_readiness.py` derives queue metadata and projections; `ml/assumption_data.py` exports the source-signed summaries. `api/operations.py` filters/paginates them. `OperationsApp.tsx` preserves the chosen scenario in seller URLs. This is an input-driven scenario view, not a new trained risk model.
