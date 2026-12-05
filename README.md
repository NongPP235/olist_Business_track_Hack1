# Olist Operations

React + TypeScript + Vite / FastAPI / local trained scikit-learn models / Graphify.

## GitHub packaging and deployment status

The workspace `.gitignore` and `campaign-web/.gitignore` protect environment secrets, installed packages, local SQLite data, cloud CLI state and generated browser/analysis output. The application ignore file works when `campaign-web` itself is the repository root. Original CSV input is kept outside Git; K2D font files/licenses, package lockfiles, source, tests and future `supabase/migrations/*.sql` remain eligible for commit.

The artifact allowlist keeps three Operations JSON files plus `dashboard.json`, `model_bundle.joblib` and `loss_evidence.json` used by the current API. Candidate models and selected training evidence remain eligible for Git to preserve developer verification; `.vercelignore` excludes those development-only artifacts from backend CLI uploads. Runtime artifacts belong in the private backend bundle, not `frontend/public/`. `domain/*.py` must remain present and byte-consistent with the signed queue projections. Graphify remains an internal development reference and is not served by the website.

This repository starts at `campaign-web`. Select the repository root (`.`) for the Vercel backend and `frontend` for the Vite frontend. Their `.vercelignore` files omit local state from CLI uploads; the backend function's `excludeFiles` also removes training artifacts and frontend files from its bundle. Git deployments use files committed to Git, so ignore rules do not remove files that were already tracked.

Cloud source/configuration is implemented for the user-selected **shared demo**: `app.py` exports an Operations-only FastAPI application; `api/repository.py` selects PostgreSQL when `DATABASE_URL` is set and local SQLite otherwise. Vercel never silently falls back to SQLite. The frontend's `api/proxy.ts` forwards `/api` to its configured backend. The live backend and Supabase connection were verified on 2026-12-05 at https://olist-business-track-hack1.vercel.app: health returned 200, and a controlled plan/observation save-and-reload check passed; its temporary records were removed. The migration has been applied to this project's previously empty `olist_app` schema. Frontend deployment remains pending. This increment has no login or per-user plan isolation: every demo visitor uses the same saved workspace. Do not put private business data into this shared demo.

## Supabase and Vercel setup (shared demo)

1. In the Supabase project, open **SQL Editor → New query**. Paste and run the complete file `supabase/migrations/202612050001_operations.sql`. It creates `olist_app.scenarios` and `olist_app.observations` in a private schema, with indexes and anonymous Data API access denied. Run it as the project database owner. The frontend does not connect directly to these tables. Only saved plans and observations move into PostgreSQL; the original nine Olist CSVs remain the source of the frozen Operations evidence.
2. Open **Connect → Transaction pooler**. Copy the PostgreSQL URI, replace the password placeholder and retain its host/username/port. Percent-encode special characters in the password. The backend uses Psycopg with prepared statements disabled and SSL required by default. Store this URI as `DATABASE_URL` in the Vercel **backend** project, for the environment being deployed. Never add it to frontend variables or commit it.
3. Push the changed source, migration, `requirements*.txt`, `.python-version`, both `vercel.json` files and `frontend/package-lock.json` to the existing GitHub repository. `requirements.txt` is the small cloud runtime; use `requirements-dev.txt` for the full local/model environment. Do not retrain models in the Vercel build.
4. Create a Vercel project such as `olist-api` from this repository. Use **Root Directory = repository root**, **Framework Preset = FastAPI**, and the default Python install/build settings. The entrypoint is `app.py`, with Python 3.12. Deploy, then visit `https://YOUR-BACKEND.vercel.app/api/health`. It must return HTTP 200 with `status: ok`, `database: postgresql` and `mode: shared_demo`. A 503 explains missing database settings, migrations or inconsistent evidence. Do not use a protected Preview URL as the frontend's upstream.
5. Create another Vercel project such as `olist-web` from the same repository. Use **Root Directory = frontend**, **Framework Preset = Vite**, **Install Command = npm ci**, **Build Command = npm run build**, **Output Directory = dist**. Set `OLIST_API_ORIGIN=https://YOUR-BACKEND.vercel.app` in this **frontend** project, with no `/api`, path or trailing query. Use the stable production backend URL. The Node 22 server-side proxy reads it; browser code still calls its own `/api`, so no CORS changes or browser Supabase credentials are required. Redeploy after changing environment variables.
6. Visit the frontend URL, open a historical shop, evaluate a plan, save it, refresh, and record an observation. Verify `/api/health` through the frontend as well. If Vercel returns a login page or redirect for the backend, check its Deployment Protection and the selected upstream URL. The proxy intentionally reports this as an error instead of returning HTML as JSON. Keep this workspace limited to demo data; authentication/tenant isolation remains future work.

The supplied project URI is recorded in `.env.example` for project `rtzuybghelwvzrrfjqid`, using the supplied transaction-pooler host in `ap-southeast-2`. Its password is deliberately still a placeholder. Both Vercel projects configure their Functions in `syd1` (Sydney), matching this database region; static frontend assets remain on the CDN. See [Vercel regions](https://vercel.com/docs/regions). No real credentials are stored in the repository, and no active local `.env` is created just by editing this template.

Optional local setup and read-only connection check, from PowerShell in this repository:

```powershell
.\Run.ps1 configure-db
.\Run.ps1 cloud-check
```

`configure-db` asks for the Database password with a hidden prompt, percent-encodes reserved characters automatically and writes only the ignored `.env`. It does not print the URI/password or make a network request. Use `configure-db --replace` to deliberately replace a previously configured local URI. `cloud-check` reads the settings and checks the database without writing records. Placeholder values fail before any connection attempt. For Vercel, copy the completed `DATABASE_URL` value from `.env` into the backend project's Environment Variables; do not include dotenv's surrounding quote characters. The frontend still needs `OLIST_API_ORIGIN` from the actual Vercel backend URL, which cannot be derived from a Supabase database URI.

Optional migration of existing local plans: `python scripts/migrate_sqlite_to_supabase.py` reports counts without writing. Add `--apply` only to import them after the SQL migration. It reads the SQLite source without changes, imports the batch in one transaction and aborts if a remote case ID already exists. Nothing is imported automatically.

Local verification: `Run.ps1 test` isolates every test database from real credentials. `npm run test:proxy` verifies the frontend proxy; `npm run test:e2e` runs the browser workflows against the local server. The read-only Supabase integration test is skipped unless a dedicated `OLIST_TEST_DATABASE_URL` is explicitly provided. Passing local checks does not claim that a Vercel deployment or the user's actual database has been tested.

Primary references: [FastAPI on Vercel](https://vercel.com/docs/frameworks/backend/fastapi), [Vite on Vercel](https://vercel.com/docs/frameworks/frontend/vite), [Supabase connections](https://supabase.com/docs/guides/database/connecting-to-postgres), [Psycopg prepared statements](https://www.psycopg.org/psycopg3/docs/advanced/prepare.html).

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

For an independent full local environment, use Python 3.12 with `pip install -r requirements-dev.txt` and run `python scripts/run.py serve`. This retains the tested model package versions from requirements-lock.txt while adding the cloud database driver. Model artifacts require matching scikit-learn versions. Re-train when changing versions. The small root requirements.txt alone is sufficient for the Operations-only cloud entrypoint, not the historical local training API.

## Important findings

ML was actually fitted and evaluated; the validation-selected methods were the baselines. Holdout demand underestimates the Black Friday surge (order WAPE 83.04%). Treat all stock/labor recommendations as review inputs. Simulator results are assumptions, not proven treatment effects or real platform profit. The site deliberately shows these limitations and incomplete release gates.

All 9 datasets were found at their previously supplied local path. Raw files are not modified or uploaded. Stock is unknown until entered. Seller names are absent; the UI uses Seller IDs. Local use requires no cloud credentials; the optional cloud setup stores scenario snapshots in Supabase.

ข้อมูลธุรกิจและการคำนวณยังใช้ Dataset Olist และสมมติฐานที่กรอกเอง ไม่มี API ข้อมูลหรือ AI ภายนอก. โหมด local ใช้ FastAPI/SQLite ในเครื่องและฟอนต์ local; โหมด cloud ใช้ FastAPI บน Vercel และเชื่อม Supabase เฉพาะการเก็บแผน/ผลหน้างานตามที่ผู้ใช้อนุญาต. ค่า stock/labor/finance ที่กรอกเป็นสมมติฐาน ไม่ใช่ข้อมูลจากบริการอื่น.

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
