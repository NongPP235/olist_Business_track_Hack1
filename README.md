# Olist Operations

React + TypeScript + Vite / FastAPI / local trained scikit-learn models / Graphify.

## GitHub packaging and deployment status

The workspace `.gitignore` and `campaign-web/.gitignore` protect environment secrets, installed packages, local SQLite data, cloud CLI state and generated browser/analysis output. The application ignore file works when `campaign-web` itself is the repository root. Original CSV input is kept outside Git; K2D font files/licenses, package lockfiles, source, tests and future `supabase/migrations/*.sql` remain eligible for commit.

The artifact allowlist keeps three Operations JSON files plus `dashboard.json`, `model_bundle.joblib` and `loss_evidence.json` used by the current API. Candidate models and selected training evidence remain eligible for Git to preserve developer verification; `.vercelignore` excludes those development-only artifacts from backend CLI uploads. Runtime artifacts belong in the private backend bundle, not `frontend/public/`. `domain/*.py` must remain present and byte-consistent with the signed queue projections. Graphify remains an internal development reference and is not served by the website.

For the proposed two-project Vercel setup, select `campaign-web` as the backend Root Directory and `campaign-web/frontend` as the Vite frontend Root Directory (adjust if the repository already starts at `campaign-web`). Their respective `.vercelignore` files omit local state from CLI uploads. Vercel Git deployments use the files committed to Git, so ignore rules do not remove files that were already tracked. These files do not push to GitHub, deploy a service or migrate a database.

Cloud deployment is **not implemented yet**: the current API still uses SQLite. Remaining work includes a Vercel FastAPI entrypoint/runtime dependencies and configuration, frontend `/api` routing, a Supabase PostgreSQL adapter and SQL migrations, environment setup, user authorization, and Preview verification. `.env.example` documents the current SQLite setting and the planned backend-only `DATABASE_URL`; the latter is not consumed by the current application. No actual credentials are included. Set production secrets in Vercel Environment Variables, not in browser `VITE_*` values or source files.

เว็บ Olist Operations ภาษาไทยสำหรับทีมดูแลร้านค้า ใช้คิวออเดอร์ย้อนหลัง แผนสต็อก/แรงงานรายร้าน สมมติฐานผลกระทบ ห้องทดลองข้อมูลกรอกเอง และ SQLite. หน้าแคมเปญเก่าทั้งชุดและลิงก์เครื่องมือเดิมถูกลบแล้ว; URL แบบ ?view= เดิมกลับมาที่ Operations. ผลเทรนและการวิเคราะห์ย้อนหลังเก็บไว้ภายในโปรเจกต์.

## Run on this computer

เปิด PowerShell ที่ campaign-web:

```powershell
.\Run.ps1 serve
```

เปิด http://127.0.0.1:8000 และ API docs http://127.0.0.1:8000/docs

```powershell
.\Run.ps1 train  # read 9 original CSVs, train, evaluate, export artifacts
.\Run.ps1 test   # API/model/business tests
.\Run.ps1 evidence # rebuild seller impact evidence without retraining
.\Run.ps1 operations # rebuild historical order queue; restart serve afterward
.\Run.ps1 graph  # structural Graphify pass, then semantic merge and report
```

frontend development:

```powershell
Set-Location frontend
npm ci
npm run dev
npm run build
npm run test:e2e
```

Local entry point scripts/run.py reuses the verified bundled Python 3.12 and installed .analysis_deps/.notebook_deps/.web_deps. System Python 3.15 is incompatible with these cp312 wheels. No Windows policy changes are performed by these scripts.

For an independent environment, use Python 3.12 with requirements-lock.txt (generated from the tested environment) and run python scripts/run.py serve. Model artifacts require matching scikit-learn versions. Re-train when changing versions.

## Important findings

ML was actually fitted and evaluated; the validation-selected methods were the baselines. Holdout demand underestimates the Black Friday surge (order WAPE 83.04%). Treat all stock/labor recommendations as review inputs. Simulator results are assumptions, not proven treatment effects or real platform profit. The site deliberately shows these limitations and incomplete release gates.

All 9 datasets were found at their previously supplied local path. Raw files are not modified or uploaded. Stock is unknown until entered. Seller names are absent; the UI uses Seller IDs. No data upload, API keys or public deployment is needed.

Runtime ใช้ Dataset 9 ตารางและโมเดลในเครื่องเท่านั้น ไม่มี API ข้อมูลหรือ AI ภายนอก. FastAPI เป็น backend ของเราเองบน localhost. ฟอนต์และ API docs เก็บเป็นไฟล์ local; ทดสอบบล็อกคำขอออกภายนอกแล้วใช้งานได้ครบ. อินเทอร์เน็ตใช้ในขั้นติดตั้ง dependencies เท่านั้น. ค่า stock/labor/finance ที่กรอกเป็นสมมติฐาน ไม่ใช่ข้อมูลจากบริการอื่น.

## Deliverables

- Current seller impact MVP: open a shop plan at http://127.0.0.1:8000/. OpsResults displays seller impact, separate platform commission and comparisons. docs/SELLER_IMPACT_MVP.md records the historical evidence contract; its former standalone frontend has been removed.

- docs/DESIGN_SYSTEM.md: internal design reference; the former in-app Design System page is removed
- docs/ARCHITECTURE.md with schema, data flow, selection protocol, API and release gates
- artifacts/Olist_Local_Trained.ipynb: executed local training notebook
- artifacts/training_report.json, validation_metrics.csv, black_friday_metrics.csv
- artifacts/model_bundle.joblib and three fitted candidate model files
- ../graphify-out/graph.html, GRAPH_REPORT.md, graph.json
- tests/ and frontend/e2e/ for verification

Scrum: implementation follows the existing notebook backlog and acceptance checks. Sprint Review can be taken to the user's team; no team feedback or retrospective is fabricated.

Graphify เป็นเครื่องมืออ้างอิงภายในสำหรับพัฒนา ไม่แสดงบนเว็บไซต์และไม่มีเส้นทาง /graph ให้บริการไฟล์ กราฟเดิมยังอยู่ที่ ../graphify-out/; ข้อกำหนดและทางลัดสำหรับแก้โปรเจกต์บันทึกไว้ที่ ../AGENTS.md (2026-12-03).

## Olist Operations local increment

Start at http://127.0.0.1:8000/; manual inputs at /?ops=lab; saved plans at /?ops=saved. Source map, data boundaries, formulas and delivered scope: docs/OPERATIONS_IMPLEMENTATION.md. SQLite lives at local_data/operations.sqlite3, separate from original CSVs and trained artifacts. Historical model scores remain separate from input-driven capacity simulation. Neither the website nor the simulator calls external data or AI APIs.
