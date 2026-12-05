# Olist Campaign Lab interface

Locked direction for the prototype, based on user choices on 2 December 2026.

Audience: instructors and assessment panel viewing a demonstration. Primary task: inspect the ranked seller-risk queue, open a preparation plan, and show a cost/delivery scenario.

Visual language: light, open, task-focused; top navigation; few prominent actions. Use a white canvas, royal-blue primary actions and warm-yellow emphasis with locally bundled IBM Plex Sans Thai / IBM Plex Sans. Tokens live in src/tokens.css; source styles consume them. Avoid ornamental labels, tiny metadata and decorative cards. Tables lead; historical charts follow.

Palette preference, updated 3 December 2026: white background, royal blue and warm yellow. Keep OKLCH lightness/chroma deliberate: primary blue L .48 / C .185 / h 262, yellow L .86 / C .15 / h 92, and cool neutral text at h 260. Canvas is pure white; secondary surfaces use L .98 / C .004. Primary actions and links are blue with white button text. Demo actions use yellow with dark navy text. Selected tabs use a pale-yellow fill and yellow underline with blue text. Warning fills share the pale-yellow family; success and error retain restrained semantic hues with text/icon labels. Never use yellow as small text on white. Tokens live in src/tokens.css.

Navigation: five business destinations remain available from top tabs, including the seller impact MVP. Graphify is an internal development reference and is not shown or served by the website (user preference, 2026-12-03). Design system remains available as a utility. The selected screen is reflected by the view URL parameter. Mobile tabs scroll within their own navigation region.

Demonstration: one start button initiates a three-step guide using the first actual seller returned by the local ranked endpoint. It opens the seller plan and then the seller impact MVP. Seller loss is primary and platform commission is an optional separate output. Exposure is not lost sales. Finance inputs start blank; illustrative values require the explicitly labeled example button. No generated customers, inventory quantities or claimed treatment effects. All cost/capacity values remain labeled assumptions.

Data boundaries: local Olist nine-table dataset and trained local artifacts only. No external data or AI APIs. Fonts and API docs remain local. The separate graph renderer remains in graphify-out for developer use. Model uncertainty and existing caveats remain visible; technical WAPE terminology is available by disclosure. No changes to training or financial formulas are authorized by a visual redesign.

Design references, interpreted rather than copied:

- SBB Logistics: https://dribbble.com/shots/27035468-SBB-Logisctics-Truck-Management-Dashboard — a single operational workspace.
- Haulix: https://dribbble.com/shots/27229691-UI-UX-Design-for-Logistics-Dashboard-Haulix — logistics information hierarchy.

No Dribbble images, maps, live fleet tracking or statistics are embedded in the product.

Acceptance: keep all original destinations, forms, API calls and keyboard behavior; add the guided-demo browser journey; pass strict TypeScript/Vite build and original browser suite; verify no page overflow at mobile width and no external runtime requests. Hallmark app-scope verification and before/after records live in .hallmark/.

Operations implementation, 2026-12-03: the default surface now serves Olist platform Operations in local historical/manual-input mode. OperationsApp, OpsEditors, OpsResults and operations.css implement queue → seller-order plan → stock/team input → assumed risk and cost comparison → saved SQLite case. Existing legacy tools remain available by explicit ?view=; model results stay internal. Retain the white/blue/yellow palette, table-first desktop layout, stacked mobile order rows, visible source labels and unchanged no-external-API boundary. See ../docs/OPERATIONS_IMPLEMENTATION.md for current behavior; the wireframe is illustrative, not a claim of measured outcomes.

User preference 2026-12-03: model evaluation reports and test tables are internal development evidence only. Remove model-results links/tabs/page, retain artifacts, and route old ?view=models URLs to Operations. Keep decision-relevant uncertainty and scenario assumptions near operational figures.

Brand badge preference, 3 December 2026: the top-left Olist logo has a deep blue background and yellow lettering/icon, including its subtitle. Use --color-brand-paper / --color-brand-ink for both Operations and legacy headers; keep the rest of the page white.

Navbar refinement, 4 December 2026: the blue Operations brand panel extends to the viewport left edge and fills the full 80px desktop header height with square corners, matching the annotated user reference. The logo icon/text group is centered horizontally and vertically within the blue panel at every viewport width (user refinement, 4 December 2026). Desktop tabs remain 44px and vertically centered. Below 760px, a full-width 64px blue brand row sits above four equal icon/label tabs without horizontal scrolling.

Navbar reference refinement, 4 December 2026. Visual thesis: a light blue bar with rounded outer top corners, a centered yellow-on-blue wordmark and calm typography. Content plan: brand left, four working destinations centered, existing demo action right; the main workspace retains a white canvas. Interaction thesis: active destination uses a yellow underline, hover/focus stay visible, and compact layouts place four equal menu tabs beneath the brand/demo row. Use a plain locally defined surface; no background photograph is needed for the operational tables. This supersedes the previous full-width mobile blue brand row.

Logo-panel refinement, 4 December 2026: square upper-left corner, blue panel width equal to the 160px demo control plus the outer gutter; yellow wordmark remains centered. Keep the upper-right Navbar curve. On compact layouts clamp the brand panel to its grid cell to prevent overlap.

Read-first panels, 4 December 2026: inventory/stock uses a plain data table (stacked rows on mobile); team/time uses label/value rows. Both have one Edit action below their data. Explicit edit mode reuses existing labeled controls in a local draft with Confirm/Cancel below; only confirmed values update the plan. Calculation, persistence and navigation wait for confirmation. Action buttons follow the latest reference: 8px corners, blue primary and white outlined secondary, icon plus label, 44px minimum height. Hover darkens blue, adds a soft shadow and a 2px lift; secondary hover turns its border/text blue. Press removes the lift, keyboard focus is visible, and reduced-motion users get no movement.

Product title refinement, 4 December 2026: inventory summaries omit the generated short product ID appended to the name when a full ID is already shown below. Preserve stored names, full product IDs and user-entered names.

Product-title consistency: the shared productTitle helper in opsTypes.ts removes generated short-ID suffixes from inventory summaries, editable names, per-order selection labels and aggregate quantity labels. Full IDs remain the data keys and are shown below the product where needed; dropdowns include price to help distinguish products in the same category.

Historical shop presets: default to the labeled trend scenario; offer tight/ready and original data in a select-plus-apply control. Keep observed orders/deadlines separate from assumed stock, reservations, team and finance. Explain 7/28-day demand evidence and the 4-day reservation proxy under a disclosure. Warn about already missed deadlines. Applying a preset replaces the current displayed plan; save persists its provenance.

### Queue decision hierarchy — 4 December 2026

Keep a plain table on desktop and labeled stacked rows on mobile. Above it, three mutually exclusive seller groups separate no-overdue, any-overdue and all shops; start in no-overdue. Show full years and both past/future job counts for mixed shops. Primary risk is late jobs / total jobs for the explicitly selected assumed scenario. Operational reasons and stock/team confirmation status follow; historical scores use a disclosure. Opening the plan preserves the scenario. Retain the shared search-control focus ring and blue/yellow/white IBM Plex styling.

### Navigation palette update — 4 December 2026

The Operations header now uses a continuous blue surface and yellow menu text. Hover and mobile active states retain blue backgrounds with yellow text, and keyboard focus uses a yellow inset ring. The demo remains yellow with dark text. Shared nav colors live in tokens.css; geometry and logo alignment are unchanged.

### Typography update — 4 December 2026

The user supplied font/K2D.zip. K2D is now the shared body/display font for Thai, Latin and numerals, with real 400/500/600/700 weights loaded from src/assets/fonts/k2d/ via fonts.css. main.tsx no longer imports IBM Plex runtime fonts. Monospace identifiers retain the existing outlier token. The SIL Open Font License is included in public/licenses/k2d/OFL.txt. Browser platform-font inspection confirmed K2D rendering; no remote font request is used.

### Finance display/edit behavior — 5 December 2026

Finance assumptions now use the same read-only definition grid and bottom Edit/Confirm/Cancel pattern as Team. The existing two-column desktop / one-column mobile layout applies. Example-fill and explicit-zero actions appear only inside the draft form; their values take effect only after confirmation.

## Current application boundary — 5 December 2026

Operations is the only frontend. All former campaign/standalone seller-loss/design pages and their navigation are deleted; earlier sections describing them are historical design records. App.tsx is a minimal Operations entry, styles.css contains shared controls only and operations.css owns layouts. The blue/yellow square-corner header, local K2D fonts, queue and section editing workflows remain current.
