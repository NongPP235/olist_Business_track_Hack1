# Olist Operations architecture

## Product boundary

Internal Thai operations prototype based on historical Black Friday 2017. Run locally on 127.0.0.1 only. Not deployed publicly. No authentication yet; add access control, HTTPS and data handling review before a shared production deployment.

Runtime data-source constraint: only the nine supplied local Olist CSVs and their derived local artifacts. No external data API, LLM API, weather, maps, population or carrier API is used. FastAPI is our own local interface, not a third-party service. User-supplied stock/labor/finance values are explicit scenario assumptions. Fonts and Swagger UI are served locally; Content Security Policy restricts runtime connections to the same origin. Browser tests block every non-local HTTP request and verify the application and API docs still work with zero external requests. Internet is used only to install development dependencies; this does not send datasets to a prediction service.

## Data flow and schema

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

Scenario fractions are conditional late-handoff simulations, not the existing model score or calibrated late-arrival probabilities. Missing stock or worker count prevents complete risk/finance estimates. Wage references are static historical local records. Cost categories remain nullable until entered. Paid shift wages and additional intervention costs remain separate from delay losses. Local source data, model artifacts and scenario database are separate. Public deployment, multiuser authorization, actual operator studies and timing calibration remain unimplemented.
