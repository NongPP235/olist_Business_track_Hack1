# Prototype UX/UI changes, 2 December 2026

Built for an instructor demonstration using the user's brief. The interface uses a light canvas, top navigation, a ranked seller queue before the chart and a guided demonstration. Source references are recorded in frontend/design.md; no Dribbble asset is embedded or requested by the application.

## Changes visible to the presenter

1. Replaced the visual left navigation with a top navigation using the existing destinations and handlers.
2. Moved the ranked seller table above the historical chart. Search, state/risk filters, sorting, paging and CSV export are preserved.
3. Increased functional text and contrast; centralized colors, fonts, spacing and control sizes into tokens. Removed ornamental tracked-cap labels and status dots.
4. Added the start-demo button: identify the actual first ranked seller, open its preparation plan and continue to the existing scenario form. Inputs remain editable and assumptions remain labeled.
5. Kept the forecast-error warning and actual 83% error figure visible, while moving the WAPE label into a disclosure for a business-first explanation.
6. Restacked seller rows on phones so the seller, score, preparation quantities and action can be read without horizontal panning. Detailed model metrics retain intentional horizontal scrolling with task names pinned.
7. Warmed the trusted local model bundle at FastAPI startup to avoid a cold first seller-details request during a demonstration. Training and scoring formulas are unchanged.

## Content changes

- Generic panel heading “เริ่มที่ร้านค้า ที่ต้องการความช่วยเหลือ” became “ตรวจแผนก่อนช่วยร้านค้า”.
- Uppercase decorative labels were removed or converted to normal-case task labels.
- Date punctuation changed to “24 ถึง 27 พ.ย. 2017”; the dates are unchanged.
- Capacity caveat words were kept and separated into readable segments.
- Null model metrics are described as “ไม่มีค่า” rather than a dash.
- Forecast totals, risk scores, planning quantities and existing limitations remain sourced from the same artifacts. The record verifies all 16 original figures, all 3 links, 3 initially rendered fields and all 28 original handlers.
- Exact markup changes: frontend/.hallmark/markup-changes.diff and copy-changes.json.

## Verification

Strict TypeScript and Vite build passed. All 8 browser journeys passed, including the original suite and a new real-data demo journey. All 22 API/model/business tests passed, including startup model warming. A targeted final recheck passed for the demo, mobile layout and local-only runtime resources.

Hallmark rendered 4 screens at 5 viewport/page configurations (20 captures). Final result: 0 Floor failures, 0 unanswered Reflex findings, 0 open warnings. One stock-input false positive was dismissed using the actual local POST evidence. The intentional scrolling model table was recorded as an answered Finish finding. Prototype fast mode used an in-thread visual review.

Comparison: frontend/.hallmark/compare.html. Machine-readable verification: artifacts/ui_redesign_report.json. No external data/API calls, changed model-training results, public deployment, removed routes or edited original tests.
