# Olist Operations architecture

## Product boundary

Thai operations prototype based on historical Black Friday 2017. Supports offline local use and the user-authorized Vercel/Supabase shared demo. No per-user authentication or tenant isolation is implemented.

Business-source constraint: the nine supplied Olist CSVs, their reviewed derived data and explicit user scenarios. No external business-data API, AI, maps or carrier lookup is used. Cloud backend reads the authorized Supabase copy, not new third-party evidence. Fonts are bundled and browser requests remain same-origin; the frontend server proxy contacts only the configured backend. Local browser tests block external browser requests while the server may use Supabase when configured.

## Data flow and schema

Cloud data path: original CSVs → `ml/dataset_import.py` → nine normalized `olist_source` tables + signed derived data in `olist_app.dataset_assets` → `api/evidence_store.py` → Operations API → frontend proxy → React. `dataset_releases` records source/asset hashes; `active_dataset` switches only after validation. The importer is checkpointed, keeps duplicate review/geolocation rows and validates source relationships/monetary totals. Geo ZIPs require aggregation before joining; two untranslated categories remain in products without an invalid category FK. Raw timestamp values retain their original timezone-naive representation. Schemas have RLS enabled and anonymous/authenticated direct Data API access revoked.

With `DATABASE_URL`, all Operations read models come from PostgreSQL with SHA256 validation and a 60-second version cache; missing/corrupt data fails closed. Cloud packaging excludes `artifacts/**`. Without it, local files and SQLite remain available. Raw table edits do not automatically refresh a frozen analytical release or retrain models. See README's nine-table import instructions. Full CSV count: 1,550,922 rows; current snapshot: 3,095 seller profiles, 518 pending-work shops, 1,094 seller/order jobs, 1,280 units.

The nine original Olist CSV files are read by the reviewed notebook. Orders → customers via customer_id; orders → items/payments/reviews via order_id; items → products via product_id and sellers via seller_id; products → translation via product_category_name. Customers/sellers → median geolocation per 5-digit ZIP prefix. Payments and reviews are reduced to order grain before joining; geolocation duplicates never fan out monetary rows. Reviews are analytical context, not prediction-time features.

ml/train.py executes the reviewed Olist_Campaign_Readiness_Scrum.ipynb, retains all data-contract and timing checks, fits HistGradientBoosting models, compares validation baselines and exports artifacts. Artifacts include model_bundle.joblib, model_card.json, training_report.json, dashboard.json, CSV plans, input SHA256 manifest and executed Olist_Local_Trained.ipynb.

ml/predict.py loads the trusted local model bundle for internal historical seller scoring. Model artifacts and APIs remain available for developer verification; the former SellerDrawer frontend has been deleted. Do not load externally supplied joblib files.

api/scenario.py contains staffing and retrospective delivery/finance scenario logic. It is separate from model inference: assumed treatment effects must never be represented as trained causal estimates.

frontend/src/api.ts is the fetch boundary to local FastAPI. App.tsx renders OperationsApp only; all retired ?view= URLs fall back to Operations. OpsQueue, OpsSections, OpsEditors and OpsResults provide the current queue, data summaries, section drafts, orders, stock, team, finance assumptions and seller-impact breakdowns. api/operations.py validates scenarios and stores snapshots/observations in SQLite; domain/operations.py owns allocation, scheduling, timing simulation and finance. The old Campaign Lab frontend, its footer link, legacy components/types and page CSS were deleted on 5 December 2026. Shared controls remain in styles.css; tokens.css/base.css/fonts.css and operations.css define the current presentation. Graphify and model evaluation artifacts remain internal. FastAPI serves the Vite build on port 8000; the development proxy forwards /api locally.

## Model protocol

Current seller impact MVP: frontend/src/OpsResults.tsx uses api/operations.py and domain/operations.py for per-order, input-driven scenarios. Historical ml/loss_evidence.py and api/loss.py remain internal evidence/calculation references; their standalone LossAssessment frontend is deleted. No financial-loss model is trained. Blank finance remains unknown, exposure is not realized loss and platform fees stay separate. See SELLER_IMPACT_MVP.md for the historical evidence contract.

- Issue date: 2017-11-17; seven-day lead; event 2017-11-24 through 2017-11-27.
- Seller × weekly snapshot; strictly historical features; labels mature before fitting. Never train on Black Friday holdout.
- Demand: orders and units. Validate against 28-day run rate; select lowest WAPE.
- Risk: any late seller handoff in a four-day window among eligible, single-seller labeled orders. Select by validation PR-AUC, with Brier tie-breaker. It is not a whole-network delivery-risk model and risk scores are not proven calibrated probabilities.
- Handoff deadline differs from promised customer arrival. Do not attribute all carrier transit delay or all freight charges to sellers.
- SKU plans allocate historical mix with largest remainders, not a separate SKU forecast. No stockout correction/new SKU forecasting.
- Capacity is an input-based calculation. It does not learn real stock or labor capacity from Olist.
- Profit is incremental hypothetical avoided costs less labor/other/implementation/system cost. No assumed conversion of stars into repeat sales or recovered GMV.

## Observed run and release limits

56 notebook checks passed. Both demand tasks selected baseline_28d; risk selected history_volume because the trained ML models did not win validation. Holdout order WAPE ≈83.04%; predicted total ≈619 vs 2,401 observed known-seller orders. This large campaign shift means predictions are not sufficient for automatic stock or hiring decisions. Do not tune on the viewed holdout and report it again as untouched test.

Inventory, measured packing capacity and causal benefit gates remain unpassed. Use a stratified randomized seller pilot with pre-registered metrics (late handoff rate, late arrival rate, labor cost, contribution margin and customer experience). Sprint Review is for the user's team. Retrospective remains pending team discussion, per user instruction.

## API contract

GET /api/operations/queue; GET /api/operations/sellers/{id}; GET /api/operations/example; POST /api/operations/evaluate; GET/POST /api/operations/cases; GET /api/operations/cases/{id}; GET/POST /api/operations/cases/{id}/observations. GET /api/health; GET /api/overview; GET /api/sellers (search/state/risk/sort/offset/limit); GET /api/sellers/{seller_id}; POST /api/plan; POST /api/simulate; GET /api/export/sellers.csv. OpenAPI UI at /docs. Inputs reject unknown fields and invalid bounds. Missing stock stays null. No customer IDs, names or review text are served.

## Verification

UI boundary updated 4 December 2026: the legacy Campaign Lab simulation page, navigation item and component are removed. `?view=simulation` falls back to Olist Operations. The current Operations lab and per-order capacity simulations remain available. Backend scenario calculations and historical training/evaluation artifacts remain internal references.

tests/test_api.py validates serialization, saved-model reload parity, selection protocol, recomputed holdout metrics, filtering, missing stock, input validation, scenario grid parity and no-help comparator. frontend/e2e covers browser journeys and mobile overflow. npm run build performs strict TypeScript checks and production bundle compilation.

## Framework references

- React components/state: https://react.dev/learn
- Vite development and production builds: https://vite.dev/guide/
- FastAPI validation/OpenAPI: https://fastapi.tiangolo.com/tutorial/
- FastAPI testing: https://fastapi.tiangolo.com/tutorial/testing/
- FastAPI static files: https://fastapi.tiangolo.com/tutorial/static-files/
- Graphify: https://github.com/Graphify-Labs/graphify

## Operations readiness limitations

Scenario fractions are conditional late-handoff simulations, not calibrated late-arrival probabilities. Missing stock or worker count prevents complete estimates. Wages are static historical references; costs remain nullable until entered. Paid shifts stay separate from delay losses. Local source/model files remain available for development; the cloud demo reads published evidence and saved plans from Supabase. Multiuser authorization, actual operator studies and timing calibration remain unimplemented.
