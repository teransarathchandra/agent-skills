# Atelier validation

How the `atelier` skill was tested between 2026-11-25 and 2026-12-05, and what changed because of it. Design: [spec](../superpowers/specs/2026-11-25-atelier-design.md). Build steps: [plan](../superpowers/plans/2026-11-25-atelier.md). Every product below is fictional.

## Method

- Each scenario ran as a top-level headless session that invoked the real slash command: `claude -p "/atelier …"`, `--permission-mode acceptEdits`, Bash limited to the capture tools (later rounds also allowed web search, `curl`, `npm` and `node`).
- Each run worked in its own folder from a fictional `BRIEF.md`. Sessions interrupted by the 5-hour usage limit were resumed with `--resume`.
- In Git Bash, `MSYS_NO_PATHCONV=1` is required. Without it, `/atelier` is rewritten to a file path. The first four runs were voided for this reason.
- Subagents cannot invoke a `disable-model-invocation` skill. This is why validation used headless sessions.

## Round 1: structure and distinctness

| Test | Result |
|---|---|
| `/atelier` loads headless | PASS |
| Structure checks (now [tests/test_atelier_skill.py](../../tests/test_atelier_skill.py)) | PASS |
| Spec read-through by a fresh reviewer | 9 violations, all fixed |
| A: hotel site, static HTML | Built. 2 review passes plus a verification review. DESIGN.md written. |
| B: freight ops console, static HTML | Built. Night-first dense console, status coded by shape, keyboard model. |
| C: design-review SaaS app, static HTML | Built. Rerun once after the distinctness failure below. |
| Refining a page that has someone else's DESIGN.md | PASS. DESIGN.md left byte-identical, and the proposed section went to a side file. |
| Honesty (no invented testimonials, metrics or logos) | PASS in every build |
| Distinctness A/C, first attempt | **FAIL**: same palette family (warm paper, near-black ink, one rust accent) |
| Distinctness, all pairs after the fix and C rerun | PASS on section order, grid, nav, type pairing and palette |

Fixes after the failure:

- `patterns.md` gained "Warm paper with one earthy accent" and "Tracked uppercase micro-labels".
- `color.md` gained a "check for your own default" step.
- `critique.md` gained a 390-wide viewport capture for sticky bars.

A final whole-skill review led to six more fixes, each now pinned by a test:

- refinement with a person present;
- one DESIGN.md conflict rule;
- scenario-free examples;
- a Git Bash note;
- computed contrast ratios passed to the reviewer;
- motion-on captures.

| A hotel | B console | C review tool |
|---|---|---|
| ![A](screens/a-hotel-1440.jpg) | ![B](screens/b-console-1440.jpg) | ![C](screens/c-review-tool-1440.jpg) |

Refining a page that has someone else's DESIGN.md (kept its existing identity):

![Fixture refine](screens/fixture-refine-1440.jpg)

## Round 2: quality ("it looks like AI slop")

Round 1 measured whether the designs were distinct from each other, not whether they were good. The first hotel build had real structure, but it was illustration-led and read as generic. Changes:

- `imagery.md`, "Photo-led surfaces": a hospitality or lifestyle surface uses real, verified free-licence photography with credits. Placeholders are a last resort.
- `direction.md` and `critique.md`: the reviewer compares the build against captured reference sites, not only against the brief.
- `patterns.md`, "One section formula, repeated".

Same brief, same tools including web access, run once with `/atelier` and once without any skill. The person who commissioned the skill judged the Atelier version better.

![Atelier (left) vs no skill (right)](screens/a2-atelier-vs-baseline.jpg)

The Atelier run had skipped the reference captures, so they became **mandatory**. Step 2 of SKILL.md now requires at least two live reference sites captured to `review/references/` before building. The next run did this (it captured two product sites).

## Round 3: modern stack and libraries

- **B2:** the B brief built as a new React + Vite app. It produced a good dense console but installed **no UI libraries**. Its DESIGN.md said they were "not worth the weight", so the date range became day dropdowns.
- **Fix:** `stack.md` (platform features first, framework choice, headless primitives, a catalogue by job, motion and effect libraries, default-theme tells, install policy) and a **default kit for new apps and dashboards**:
  - Radix, React Aria or Base UI;
  - a real date picker;
  - TanStack Table and Virtual;
  - Sonner;
  - cmdk;
  - a form library.

  Skipping an item needs a stated reason.
- **B3:** the same brief after the fix. It installed `@radix-ui/react-dialog`, `@radix-ui/react-popover`, `@tanstack/react-table`, `react-day-picker`, `date-fns` and `sonner`, and restyled them to the console's own language. No default themes are visible.
- **B3 status: incomplete.** The run stopped at the usage limit during its second review pass. There was no final verification review, no DESIGN.md and no production build. The screenshots below are from pass 2. Visible open issue: the Reason column is clipped at 1440.

| B2: no libraries | B3: default kit | B3: date picker (react-day-picker, restyled) |
|---|---|---|
| ![B2](screens/b2-react-no-libraries-1440.jpg) | ![B3](screens/b3-react-kit-1440.jpg) | ![B3 picker](screens/b3-react-date-picker-1440.jpg) |

## Round 4: measured evidence (0.2.0, 2026-12-05)

This round added `scripts/atelier.py` and `scripts/measure.js` ([spec](../superpowers/specs/2026-12-05-atelier-measured-evidence.md)).

| Test | Result |
|---|---|
| Fixture with planted defects (`tests/fixtures/atelier/defects.html`) | Every defect found. The defects were an oklch low-contrast pair, text faded by group opacity, a placeholder, overflow at 390 only, a crowded 16px target, a missing alt, a nameless button, no `lang`, a skipped heading level, an off-token colour, a missing focus indicator and clipped text. Text on a gradient is reported as not measured. |
| Clean control fixture (`clean.html`) | 0 findings and 0 pattern questions. It contains these traps: sr-only text, a hidden menu, an inline link, a disabled button, aria-hidden text, a skip link, a `text-indent` icon button, a transparent forced-colours outline, a `display:none` wrapper, an SVG-named link and a valueless submit. |
| A real, well-built public site (GOV.UK) | The first run crashed on its Content Security Policy and reported 12 false positives. After the fixes: 1 finding, a background colour that is not a `:root` token, which is true. |
| Fresh-context QA review of the code | 9 bugs, all fixed and pinned by tests (see below) |
| Scoped headless run: `claude -p "/atelier Refine the settings screen in index.html"` on a fictional field-notes app, with this branch's skill and reviewer agent copied into a scratch project | Stopped at the 5-hour usage limit after pass 2 (details below) |
| Resume: a **new** headless session with the fixed skill (after `824086f`), on the same interrupted project, whose `STATE.md` was stale at step 5 | PASS. It continued from the pass folders instead of restarting. It ran one review-and-fix pass (pass 3, a fresh reviewer, 0 measured findings), then a fresh verification review (pass 4, 0 measured), and wrote DESIGN.md with the open findings under Exceptions. It checked a pressed-state colour with `atelier.py contrast` (6.29:1, below the brief's 7:1 floor, then fixed). It did not create a ledger, which is correct when unattended. Cost: under the $5 cap |

The headless run used the skill as of commit `c374a69`, before the QA fixes. What it did, unprompted:

- It captured a pass 0 baseline (7 measured findings), two reference sites, and passes 1 and 2 with `--state`, `--pseudo-locale` and `--compare`.
- It made a build-versus-references sheet and a pass-versus-pass sheet.
- It wrote `review/BRIEF.md` and `review/STATE.md`.
- Pass 1 resolved all 7 measured findings with none new. Pass 2 stayed at 0, and its one remaining pattern question (system-ui only) is a choice the brief made.

![Fieldbook settings, pass 0 and pass 1](screens/d-fieldbook-pass0-pass1.jpg)

The QA review and the run led to these fixes:

- Contrast now composites every group `opacity` along the path, not only below the first opaque background.
- Ratios are truncated, so 4.496 no longer passes as 4.5.
- Removed false positives:
  - text moved out of its box (`text-indent`, `left:-9999px`);
  - a transparent focus outline, which is the forced-colours technique;
  - an outline that is only part of a two-colour indicator;
  - text inside a `display:none` container;
  - the name of an SVG child;
  - a submit input with no value;
  - an element off the left edge treated as overflow.
- `capture` no longer fails on:
  - a strict CSP (it now uses `bypass_csp`);
  - a page that navigates mid-measure;
  - an SVG document;
  - a bad `--compare` path (it is now checked before capturing).
- The pseudo-locale pass reloads the target URL, not the page a `--state` click navigated to.
- The ground colour is the deepest viewport-wide fill, so an `#app` wrapper counts.
- The board requests each font separately, so one face without a bold weight cannot break the others, and it writes font names as text.
- `sheet` requires an image suffix and leaves no temporary file behind.
- The run wrote its own contrast script to choose token colours, so `atelier.py contrast` now does that job.
- It left `STATE.md` at step 5, so `capture` now keeps the "Latest capture" line current.

The direction board, with a deliberately failing third palette:

![Direction board](screens/d-direction-board.jpg)

## Not tested

- Interactive mode (three directions, then waiting for a pick). Only unattended runs were exercised.
- `/browse` as the capture tool. Every run chose Python Playwright.
- Screen readers, non-English content, right-to-left layouts.
- B3 to completion, and whether it records skipped kit items in DESIGN.md.
- 0.2.0:
  - **Interactive direction board:** a person picking from `board.png` has not been tested. The board was rendered and checked by hand.
  - **The ledger:** not tested across real projects, only in tests.
  - **The `/browse` path:** running `measure.js` and then `report` has not been tested.
  - **Pseudo-locale:** not checked against real right-to-left or CJK text.

## 0.3.0: direction contract

| Check | Result |
|---|---|
| `conforming.html` captured with `--direction` (two faces, four sizes, an 8px rhythm, 0 or 4px corners, no shadow or motion, rust accent under 1% of the first viewport) | 0 findings, 0 open pattern questions; all conformance rows ok; "warm paper" and "tracked labels" struck because the contract embraces them |
| `violating.html` captured against the same contract | Every planted drift found: unused declared faces, two undeclared faces, white ground, three off-palette colours, accent at 23% of the first viewport (budget 5%), 7 type sizes (max 4), gaps of 13px and 22px on an 8px base, 12px radii, card shadows, an animation, a missing `--rule` token, and the gradient, equal-cards and violet-accent patterns from the avoid list |
| Same page with `--references` (the conforming page as reference) | Notes on type sizes, accent share, colours, shadows and gaps outside the reference's range; none on faces |
| `--vision` | Four simulation screenshots written, each different from the normal capture; the red and green status text reported as a `colour-vision` finding |
| `clean.html` (no `--direction`) | Still 0 findings and 0 questions: the new checks add nothing to a clean page |
| A real site as a reference: GOV.UK captured at 1440 with `--tabs 0`, then used in `--references` | Anatomy measured without errors: 5 type sizes, 2 painted colours, its blue hero band as the accent (52% of the first viewport), 17% text coverage, 5 button styles, 9 distinct gaps with 51% on a 4px grid. The drifting fixture's notes against it were plausible (more type sizes and painted colours, less text) |
| Fresh-context code review of the branch | 7 findings, all fixed and pinned by tests: vision emulation now reset in `finally`; `border-radius: 50%` is a pill; a nested fill is taken out of the fill it covers; translucent tokens composite over the ground; too few gaps are "not measured", not "off"; board files with extra keys still render, and only likely typos are errors; loader-renamed faces (next/font, Fontsource) match the brief's names |
| A measurement failure inside the new anatomy pass | Caught: contrast and the other checks still run, and evidence.md says why anatomy is missing |
| Pure tests under Python 3.9.6 and 3.15 | Pass; browser tests skip where Playwright is not installed |

### Not tested (0.3.0)

- A full headless `/atelier` run using the contract. The contract, reference and vision checks are verified on fixtures and one real reference site, not on a real build loop with a reviewer.
- Reference sites behind cookie walls, heavily client-rendered sites, and sites that block headless browsers. Only GOV.UK was measured.
- A real Next.js or Fontsource project: the font-name normalisation is unit-tested on their naming schemes only.
- Whether the benchmark notes improve the reviewer's comparative findings; that needs paired runs with and without `--references`.
- Faces served from a cross-origin stylesheet that hides its `@font-face` rules: they are expected to appear in `document.fonts`, but this was not tested.

## 0.4.0: survey, colour schemes, signed-in pages

| Check | Result |
|---|---|
| Fixture site (`tests/fixtures/atelier/site/`) surveyed with `--discover --direction` | Discovered exactly index, pricing and the guide. Skipped sign-out, `?delete=1`, a PDF, an external link, a page outside the folder and a fragment. Every route passes the contract on its own (0 direction findings, tokens read from a `file://` stylesheet), and the survey finds 4 type sizes (budget 3) and 3 button styles (budget 2) across routes. The low-contrast footnote is one row seen on 3 routes; 13px and 20px are listed as one-offs |
| Same site with the direction's dark scheme, which the site lacks | One finding: the dark theme did not render on any of the routes. No palette findings, and no duplicated budgets |
| Dark theme by media query, `--dark-class dark`, `--dark-storage theme=dark` (fixtures) | All three render the dark ground and pass the dark palette; the class page without a hook gives the single "did not render" finding |
| Signed-in test server (127.0.0.1): no session | Routes redirected to `/login?return_to=…` measured once and reported as a wall |
| Same server with `--storage-state` | Named routes all measured; `--discover` refused while signed in; the session token and the state file's path appear in no written file; a 404 route is flagged. Signed-out discovery on the same server never requested `/logout` although the home page links to it |
| Real site: nextjs.org, 4 routes, light and dark | Both themes rendered through `prefers-color-scheme` (grounds #fafafa and #000000). next/font's Geist faces were read. Across the routes: 12 type sizes, 19 button styles, and the same placeholder-contrast and overlay findings on all 4 routes. 37 s for 8 captures |
| Real site: GitHub signed-in routes, no session | 2 of 3 routes landed on `/login` (different `return_to` queries) and were measured once; `/settings/billing` answered 404 and was flagged |
| Pure tests under Python 3.9.6 and 3.15 | Pass; browser tests skip where Playwright is not installed |

### Not tested (0.4.0)

- A survey of a real signed-in product with `--storage-state`. It was tested only against the local test server.
- Class-switched dark themes on a real site. nextjs.org follows `prefers-color-scheme`, so the hooks were tested only on fixtures.
- Single-page apps that change routes without a page load. Each route is loaded directly by URL, which works for server-rendered and most client-routed apps, but not for state that lives only in memory.
- Whether survey findings change what the reviewer reports; that needs paired runs.

## 0.5.0: measured states and the run dossier

| Check | Result |
|---|---|
| `states.html` (closed page conforms; the menu closes on scroll) with menu, hover, navigating and focus states against `states-direction.json` | Closed page: 0 findings. Menu: exactly the planted six as `state\|menu\|…`: 2.49:1 hint text, its off-token grey, a 12px radius, a box shadow under `shadows: none`, a 14px size taking page plus state to 3 (max 2), a ghost button taking them to 2 styles (max 1). Hover and focus: nothing new. The link: "navigated to /theme-media.html", not measured |
| Measuring does not close a state | The menu's own text is in its findings although the menu closes on scroll |
| `:focus-visible` after `locator.focus()` with the pointer moved away | Matches, with the 3px ring |
| Pass 2 with the hint colour fixed, `--compare` pass 1 | The contrast and off-token state findings resolved; radius, shadow and budgets persist |
| A first state run on the fixture | A page link under the open menu was reported as a crowded target, and a navigated path showed the disk path. Both fixed before commit: only targets the state adds count, and the path is relative to the site |
| Real site: GOV.UK at 390 with the header menu open | Menu measured open (+30 visible text elements against the page, confirmed in the capture), nothing new measured. A click on the footer, which changes nothing, now says so instead of passing as clean |
| Dossier of a sample run (brief with a `<script>`, two directions, a reference, two passes, a survey, a session file in `review/`) | One 7.7 KB HTML file. The brief's script is escaped, the session token is absent, all 3 images load under the page's CSP, and Chromium made no request outside the folder |
| Pure tests under Python 3.9.6 and 3.15 | Pass; browser tests skip where Playwright is not installed |

### Not tested (0.5.0)

- States on a signed-in app, and states that need several steps (open a dialog, then a nested menu). One action per state is supported.
- Whether the dossier changes how a person reviews a run; it has not been shown to a user.

## 0.6.0: states in several steps and the contract at every width

| Check | Result |
|---|---|
| `flows.html` over a local server at 1440 and 390 against `states-direction.json`, with six states from one `--states` file | Page: only the planted 390-only radius (8px) and shadow, both `direction` findings at 390, named under the table. The fluid h1 (44px wide, 24px narrow) is not over the 2-size budget. Form error (fill, select, check, click, wait for a 300 ms late alert): its 12px radius and faint text. Nested menu: only the submenu's 20px radius. Search by Control+k, wait, type: nothing new, +1 text element. pushState link: measured as client route /settings, with its shadow. Real link: noted as navigation. A missing selector: "step 2 (click #nope) failed", not measured |
| The page echoes the typed email into faint error text, which the contrast finding quotes | Without the scrub the token is in evidence.json and evidence.md; with it, `"… is not an email address"` and no file but the states file holds the token |
| Each fix removed in turn (document marker, scrub, narrow-width checks, per-width budget keys, error-message redaction) | A test fails for each |
| Fresh `/code-review` (high), six findings, all fixed | The scrub rewrote selectors, capture paths and keys that happened to contain a typed word: now only finding text and console lines. A server-rendered form that answers with the same page was noted as navigation: now measured as "the page loaded again" (a GET form fixture). A late redirect while marking the document could abort the capture: now inside the state's error handling. A budget over at both widths was also listed as "off only at narrower widths". A failed step's message was cut before the value was removed, leaving a fragment. The signed-in note skipped clicks. Each has a test that fails without its fix, except the late redirect, which has no deterministic fixture |
| One click as `--state` and the same click as a one-step `--states` entry | Identical state rows and finding keys |
| Validation | A file with an unknown verb, an empty selector, a fill without text, an uncaptured width, a reserved name and a duplicate name exits before the browser with all six listed |
| After the PR opened: a state that writes localStorage, then another state | The second state started without the dismissed notice (text delta -1 against the page): states at one width shared one browser context. Each state now gets its own (about 0.03 s a state, ten states timed); the fixture's dismiss-then-hover pair pins it |
| After the PR opened: an automated security review | HTTP error lines logged the full URL, query included, and console lines were cut before typed values were removed. Failed requests are now logged by scheme, host and path; console lines are redacted (also percent-encoded) before any cut. A GET form whose 404 address carries the typed value, and a console line that straddles the 80-character key, pin both |
| After the PR opened: "off only at narrower widths" by finding | A 12px radius at 1440 and 8px at 390, or a colour ranked ninth at 1440 and first at 390, listed an aspect as narrower-only although the table already showed it off. Now decided by aspect; both cases are tests |
| Real site, read-only: react.dev search | Control+k, wait for the modal, type `useState`, wait for hits: the capture shows the modal with results. 4 new findings, all real: the search placeholder at 2.25:1, result subtitles at 2.66:1, two off-token key-cap backgrounds. The typed value appears in no written file |
| Real site: react.dev client-side route | Clicking "Learn" and waiting for its heading: labelled client route /learn and measured (+273 text elements), not mistaken for navigation |
| Real site: react.dev menu at 390 | Open in the capture, +32 text elements, nothing new |
| Pure tests under Python 3.9.6 and 3.15 | Pass; browser tests skip where Playwright is not installed |

### Not tested (0.6.0)

- Steps on a signed-in app. Nothing was submitted on a real site; the submit path was tested only on the fixture.
- The contract at narrower widths on a real site with a direction; it was tested on the fixture and with synthetic measurements.
- Loading and empty states, which need request control or data.

## 0.7.0: loading, empty and error states

| Check | Result |
|---|---|
| `data.html` over a local server (fetches `/api/moorings.json` 150 ms after load) against `states-direction.json`, ten states in one file | Loaded page: clean. Held: its skeleton (6px radius, off-token grey), matched 1. Empty `[]`: the empty message's 16px radius. 500 text, 503 JSON after a click and a wait, and a failed request: the error banner's shadow. Offline: the offline note's 10px radius. Runtime findings: only the two errors the app throws on 500 and 503; no "HTTP 500" and no "Failed to load resource" |
| A rule with the wrong method, and rules on the page's own address and its stylesheet | Matched 0, each noted; the page loaded with its styles and nothing new was measured |
| A refresh that fetches a second after its click, held | Matched 1 and the skeleton measured: the capture waited for the request, not only for the click |
| An offline-first variant whose service worker answers the API | Rule matched 1 and the skeleton showed. With workers allowed, the rule matched 0 and the normal list showed: the reason for blocking them |
| Response bodies (a 500 body and a JSON error) | In no written file |
| Each mechanism removed in turn (console and HTTP suppression, the fetch-and-XHR filter, waiting for matches, skipping the quiet-network wait for held requests, offline and its quieted failures, service-worker blocking, keeping held requests held) | A test fails for each. Moving each state's load inside its own error handling has none: no fixture load fails deterministically |
| Codex on #25: a POST rule hid a GET's real error on the same address | A click that POSTs (answered by a rule) then GETs the same address (a real 404): the 404 was missing. HTTP lines are now matched by the request a rule handled, not its URL; the test fails without the fix |
| Before the PR: an offline state whose app syncs when it goes offline | Its failed sync was reported as "Failed to load resource: net::ERR_INTERNET_DISCONNECTED". Now quiet once the state goes offline; page errors still count |
| Before the PR: rules on a script file, and a glob without a trailing `*` | A `fail` on `**/*.js` matched nothing and the script's line still showed. In a Playwright probe `**/api/x.json` matched 0 requests to `/api/x.json?page=1`, and `**/api/x.json*` matched 1, as states.md says |
| Playwright probe: closing a context with a held request | Immediate, so held requests are never released: a fresh `/code-review` found that failing them at the end let a page with no error handling throw an error the capture caused (`?nocatch` fixture) |
| Fresh `/code-review` (high), seven findings | Fixed: a non-string `method` raised instead of being listed; held requests failed at the end; a failed step reset what each rule met to 0; a glob's query was recorded; `json: null` and a `content_type` given with `json` were dropped; the zero-match note read as a finding. Each has a test that fails without its fix. Kept as designed: a state whose own load fails is a "not measured" row with a runtime finding, since the page's load still stops the capture |
| Real site, read-only by nature: react.dev search, Algolia's query request held, then failed | Held: the modal shows its spinner beside the typed query, with "No recent searches" below. Failed (4 attempts, all matched): the modal says "No results for "useState"" instead of an error, and Algolia throws an uncaught "Unreachable hosts" error, reported as a runtime finding. A failed search reading as an empty one is the kind of defect these states exist to show |
| Pure tests under Python 3.9.6 and 3.15 | Pass; browser tests skip where Playwright is not installed |

### Not tested (0.7.0)

- A signed-in app's data states; nothing was submitted anywhere.
- GraphQL endpoints, WebSockets and server-sent events (deferred).

## 0.8.0: accepted findings and the CI gate

| Check | Result |
|---|---|
| Key stability before the build: `flows.html` and `data.html` captured on two ports, react.dev captured twice | Every key the same, except a failed request's: `runtime\|HTTP 404: http://127.0.0.1:8751/missing.html` against `…8752…`. Same-site failed requests are now named by path (`HTTP 404: /api/missing.json`) and the keys match across ports; react.dev gave the same 25 keys both times |
| `data.html` with loading and empty states, `accepted.json` accepting the skeleton's 6px radius, an expired acceptance of the empty card's 16px radius, and a stale key | The 6px finding left Findings for "Accepted: 1" with its reason; evidence.json still holds it; the 16px finding stayed open with "until 2020-01-01" named; the stale key was named for removal |
| Acceptances of a contrast finding, a state's contrast finding, a pseudo-locale overflow and a missing alt | Each refused with its WCAG basis; the findings stay open; `check` exits 2 |
| `accepted.json` with a missing reason, an unknown field, a duplicate key and a bad date | All four listed at once; `capture` stops before the browser starts |
| `check` on pass 1: no baseline, then `--write-baseline`; pass 2 on another port with an error state added | Exit 1 naming the open 16px radius and the off-token grey; then 0 against the baseline; pass 2 exits 1 naming only the error banner's shadow (its page error is a runtime finding, not gated without `--runtime`) |
| `--format github` with 13 findings whose text holds `%`, a newline and `::error::` | 10 error annotations, every line a single workflow command, the injected text escaped (`100%25%0A::error::…`), a notice for the 3 more, all 13 in the step summary. Escaping follows the Actions toolkit's `escapeData` and `escapeProperty`; the 10-per-step limit is from the toolkit's problem-matcher documentation |
| Dossier with `review/accepted.json` | "Accepted in pass1" with the reason; the accepted finding is not in "Still open"; a broken accepted.json is listed as unreadable |
| Each mechanism removed in turn (20 mutations: the accessibility refusal, the pseudo-locale and missing-alt classification, expiry, stale, duplicates, open findings in evidence.md and the dossier, the measured, runtime and baseline filters, the baseline's marker, both escapes, the annotation cap, path keys, check's exit 2 on a refusal, check reusing the capture's acceptances, the dossier's problem list) | A test fails for each |
| Advisor pass before the PR | Fixed: the plain format printed page text raw, and a runner reads workflow commands from any line, so a console message with a newline could start one (also flagged by the automated security review); every printed field is now one line. A malformed finding or an unwritable baseline path crashed with exit 1, read as a regression; any failure in `check` now exits 2. The dossier's scheme variants listed accepted findings as open. The baseline recorded the target's query. Python 3.11+ accepted `20270131` as a date and 3.9 did not; both refuse it now. Heading structure is labelled best practice and reduced motion AAA, not cited as WCAG A or AA failures. Each has a test that fails without it; the up-front finding-shape check is also covered by the crash handler, so removing it alone fails nothing |
| Fresh `/code-review` (high), eight findings | All fixed, each with a test that fails without it: the dossier's cards and Passes table counted accepted findings as open; the dossier ignored decisions a capture recorded from an `accepted.json` outside `review/` (now its fallback); a key only a scheme variant had was called stale; `--compare` listed accepted findings as new; a refused acceptance let `capture` exit 0 while `check` exited 2 (both exit 2 now); two `file://` failures outside the site's folder shared the key `HTTP 404: /`; the step summary was unescaped and uncapped (200 rows now); and uncertain findings could be accepted while the docs said only measured ones could (kept, and documented: a person who has checked one may accept it) |
| Codex on #26: an acceptance that applies only to a scheme variant | The variant showed nothing open, and the decision and its reason were nowhere. The dossier's Accepted table now lists every decision for the pass and its variants once, with the captures it applies to; the test fails without the fix |
| Real site: react.dev captured twice (1440 and 390, the search state), a baseline from the first, `check` on the second | Exit 0, and 0 with `--runtime`: 20 measured findings, the same keys both times. Without the baseline it exits 1 on the placeholder contrast the site has (2.15:1) |
| Pure tests under Python 3.9.6 and 3.15 | Pass; browser tests skip where Playwright is not installed |

### Not tested (0.8.0)

- A real CI run: the GitHub Actions job in ci.md is an example, checked for the escaping and the cap, not run on GitHub.
- Gating `survey.json` (deferred).

## 0.9.0: where each value comes from

| Check | Result |
|---|---|
| Protocol probes before building: one element per cascade case at 1440 and 390 | Matched rules arrive lowest precedence first, layers and media queries included; `!important` and the style attribute are not in that order, so they are resolved on top; inherited colour comes from the inherited list. On react.dev, a trace costs about 24 ms and 29 of 40 measure.js selectors did not resolve, so elements are traced through a reference measure.js keeps, not by selector |
| `source.html` over a local server (Dart Sass 1.83.0 map, `@layer`, `!important`, style attributes, longhands, shorthands, inheritance, a 390-only media query, `<style>` in the page and added by a script with and without Vite's dev id, a constructed sheet, `<mark>`, a token, a minified sheet, a map pointing at a local file, an animated radius, a state, a link under a reset's `a { color: inherit }`, a `currentColor` border, a radius set again by a media rule at 390, a wider left border than the top one measured, a corner smaller than the others, a rounded `<input>`, `border-radius: inherit`, two important rules in one layer) | Each traced to the rule, file and line expected (`.card.featured` in /styles/cards.scss:8, the Sass line; `.tok` with `--r-lg = 16px, from :root` at line 6; the media rule at 390 only; the drawer in its state; `/styles/min.css:1:191`). The animated radius is "not traced: the rule found does not reproduce the rendered value"; the local-file map is refused and the served line given; the link is traced to `.dim-zone`, not the reset; the border names `.cur-zone` for its currentColor; the 390 rule is shown beside the 1440 one |
| Keys and text with and without tracing | Identical; no `trace` field and no home folder or repository path in any written file |
| Source map policy | `file://`, link-local, another port, another host, and a map beside a stylesheet on an internal host are refused without a request; a `data:` URI is read; a map whose length is over 5 MB is refused from its header, and an endless one after 5 MB (the test server sent well under its 64 MB) |
| Advisor and security review before the PR | Fixed: `inherit` and `currentColor` passed the self-check by construction; another machine's absolute path was kept whole; a map was read whole before the cap; the map origin was the stylesheet's, which a page controls (now the captured address); ci.md promised `file=` for production builds; narrower widths' rules and direction-first tracing (above) |
| Code review (high) before the PR | Fixed, each with a fixture case or unit test: the side and corner traced were the widest and largest, not the ones measured; an `<input>`'s children are never styled, so its probe now falls back to a sibling carrying the element's custom properties, font size and colour; `inherit` was named as the source for properties other than colour; `sourceRoot` was joined without a `/`; traces were stored twice in evidence.json; a map was decoded again for each lookup; origins compared host case and default ports as text; a Windows path became `c:`; within one layer, the first important rule won instead of the last |
| Each mechanism removed in turn (46 mutations, including the 8 fixes above and the 12 from the code review: the important, inline and layered cascade rules, inheritance, the self-check, the map lookup, the map origin policy, the dev id, the inline offset, browser defaults, tokens, state tracing, relative paths, removing hints, the annotation's file check, the corner and border side chosen, the colour check's area filter, declared versus expanded properties, the style attribute and script-built wording, the location order for script-added styles) | A test fails for each, except the final removal of hints before merging, which `attach_sources` already does |
| Real dev server: Vite 6.0.7 with Sass 1.83.0 and `css.devSourcemap`, captured from the app's folder | `.card` traced to `src/card.scss:2` (the mixin's `border-radius: $r`, where the declaration is) and `.pill-note` to `src/card.scss:14` with `--radius-note = 14px, from :root in src/tokens.css:5`. Vite's styles have no URL and are not inline; the first run called them script-built, so location now tries the map and the dev id first |
| Real site without maps: react.dev at 1440 and 390 with the search state | 15 findings with a source, 15 traced: Tailwind utilities named as the rule (`.text-gray-30`), DocSearch's tokens with where they are defined. Its CSS is minified, so the column is now recorded for long lines |
| Cost | The fixture captured in 9.1 s with tracing and 7.0 s without (two widths, a state, about 20 traced elements) |

### Not tested (0.9.0)

- CSS-in-JS libraries (styled-components, Emotion): traced to their selector in a script-built sheet, with no file.
- Shadow DOM, pseudo-elements, placeholders and focus styles (not traced).
- A real webpack or Next.js source map: `webpack://` prefixes are stripped, but no map from those toolchains went through it.

## 0.10.0: the contract a product already keeps

Spec: [2026-12-07-atelier-infer-contract.md](../superpowers/specs/2026-12-07-atelier-infer-contract.md). Tests: [tests/test_atelier_infer.py](../../tests/test_atelier_infer.py).

| Test | Result |
|---|---|
| Round trip on synthetic products (one system kept on three routes) | The inferred contract validates and flags nothing |
| Planted one-offs (a stray colour, a face, a 12px radius on one route; sizes; a heavy shadow; a radius only the 390 layout renders) | Each is an outlier, and the contract flags exactly those, on that route and width |
| Mutation testing | Each of 16 rules removed in turn (route consensus, repeats, mixes, role faces on every route, the display size and face, muted contrast, on-accent, shared tokens, `[0]` radii, shadow stance, budget rounding, per-route weight, narrow widths, the survey folder guard, the overwrite guard); a test failed for each. The display-size rule survived at first (the test heading was over 1% of the text) and got its own test |
| Fixture site, surveyed at 1440 and 390 then inferred | Ground, ink, accent, on-accent, Verdana and Georgia, radius 4 and one button style; the ghost and square buttons are outliers; `capture --direction` on /pricing.html with the inferred contract flags the same button budget `infer` predicted |
| GOV.UK, 6 routes at 1440 and 390 | GDS Transport body, square corners only, `--govuk-success-colour` declared by its token, shadows subtle, no motion, no spacing base found (stated as such), 11 tokens; one outlier (a one-route button); `capture --direction` on the home page flagged exactly the two findings `infer` listed for it |
| react.dev, 6 routes at 1440 and 390 | Optimistic Display and Text with Source Code Pro as mono, radii 8, 16, 24 and pill, a 4px base (95% of 674 gaps), its syntax-highlight colours kept because they repeat; seven outliers; the contract flags four colours, three link-card backgrounds on / and one code-highlight background on /learn |

### Not tested (0.10.0)

- A product whose routes disagree about the ground or ink (a marketing site beside an app shell): the consensus picks one, and the other routes' colours become findings.
- Importing the DTCG file into Style Dictionary or a design tool; its shape follows the 2025.10 format module.
- A survey with a dark scheme on a real product (synthetic only).
- States: `infer` reads the pages at each width, not the states in evidence.json.

## 0.11.0: the page as its readers set it

Spec: [2026-12-07-atelier-user-adaptations.md](../superpowers/specs/2026-12-07-atelier-user-adaptations.md). Tests: [tests/test_atelier_adapt.py](../../tests/test_atelier_adapt.py).

| Test | Result |
|---|---|
| Chromium probes before building | `forced_colors="active"` with a light and a dark scheme gives white and black canvases. A borderless filled button keeps no boundary, a transparent border is painted, and an SVG's explicit fill is kept. `Page.setFontSizes` moves rem, em and unset sizes and leaves px sizes alone, live and reversibly. A `<style>` tag is refused under `style-src 'self'`; a constructed sheet is not |
| Fixture with one planted defect per check | Found at the right widths: text spacing cuts a fixed-height card and pushes a non-wrapping toolbar sideways at 390. The doubled text size also cuts the card, spills a fixed-height teaser onto the next block (`pointer-events: none` on it) and leaves the 12px legal text at its size. In contrast themes a div button loses its edge, a dark icon in a button vanishes on black and a yellow icon on white |
| Near misses | Clean: text already truncated, a scroll container (alone and inside a box that hides overflow), a card stacked over text, transparent-border and bordered buttons, a `currentColor` icon, a decorative aria-hidden graphic, a filled link, and a white icon on a page with no background in the dark theme |
| A content security policy | Text spacing applies under `style-src 'self'` |
| Mutation testing | Each of 22 rules removed in turn; a test failed for each. One survived at first (a scroll container stopping the cut-off walk) until the fixture got a scroller inside a box that hides overflow |
| Spacing on the real sites | Took on every text element of all four: no "not tested" note |
| Spacing that does not take | An inline `line-height: 1.1 !important` is named; a layered `!important` is counted as not tested; `.firm.firm { letter-spacing: 0 !important }` is outranked by the sheet. Two cards sharing `div.twin`, one cut before the setting, one only by it: the second is found. A paragraph's inline `margin-bottom: 0 !important` is named. Text in a box that clips sideways only, inside one that hides vertical overflow, is found cut (both from the PR review; each test failed on the code before its fix) |
| GOV.UK at 1440 and 390 | All text grows with the reader's size. One finding: at 390 the doubled text size scrolls sideways. 33 s with the adaptations, 18 s without |
| react.dev | 0% of its text follows the reader's size (a px root), reported as uncertain. Four icons keep colours a contrast theme cannot see. The first run reported 13 text overlaps; a crop showed cards stacked behind an opaque phone mockup, which led to judging overlaps by what paints on top. None remain |
| MDN | All text grows. Sideways scrolling at the doubled size at both widths, and one icon lost on white. The first run's 13 overlaps were text inside boxes that clip it, which led to clipping lines to what the reader sees |
| Stripe | 6 text-size cut-offs, 2 to 5 overlaps across runs (its animated content moves), 1 text-spacing cut-off. In contrast themes, 4 buttons lose their edge and 14 icons are lost, among them the white arrow of the "Sign in" button on a white theme. At 390 the undo check left out 6 changes that stayed once the text size was restored (moving content). 102 s with the adaptations, 55 s without |

### Not tested (0.11.0)

- Icon fonts and CSS background images in contrast themes.
- Firefox and WebKit: the text size setting uses a Chromium DevTools command, as capture does throughout.
- Text in shadow DOM and in iframes.
- Windows contrast themes other than Chromium's emulated light and dark palettes.
- A real reader's assistive extension, beyond its WCAG test values.

## 0.12.0: the directions on the product itself, and the order a page is read in

Spec: [2026-12-08-atelier-tryon-and-order.md](../superpowers/specs/2026-12-08-atelier-tryon-and-order.md). Tests: [tests/test_atelier_tryon.py](../../tests/test_atelier_tryon.py), [tests/test_atelier_order.py](../../tests/test_atelier_order.py).

Two test directions on every site: "Night shift" (dark ground, Fraunces and IBM Plex Sans, amber accent, square corners, no shadows) and "Paper ledger" (warm paper, Georgia and Verdana, rust accent).

| Test | Result |
|---|---|
| Try-on fixture | Every planted element reads back as the direction says: roles, a hairline mix, a heading darker than the ink (brighter than the ink on black), a gradient, a `::before`, an open shadow root, a pill and a 12px corner (both 4px), a box shadow removed, headings and text split from one family into Georgia and Verdana, an icon-font family kept, a green status label kept with its white text. Verdana cuts a 250px label Arial fits in, at 390 |
| Mutation testing | Each of 11 try-on rules and 10 order and primary-action rules removed in turn; a test failed for each. Three survived at first (absolutely positioned children, aria-hidden rows, and the reorder precondition) until the fixture got positioned children that really cross, a nudged child, and one aria-hidden check instead of two |
| GOV.UK, try-on at 1440 and 390 | Roles: white, #0b0c0c, link blue. 99% of text and all filled area repainted; no new contrast failures in either direction after the kept-pair rule (before it, the green "Start now" label went dark on green at 3.35:1). 26 s for two directions at two widths |
| Stripe, try-on at 1440 and 390 | Its ink is a tinted slate (chroma 0.045); before the tinted ladder its navy headings stayed navy on Night shift's dark ground at 1.03:1. Its root paints no background, and the first runs left that canvas white under a dark direction, so the header was white and the light nav unreadable on it; the review caught it, and the root now takes the direction's ground. Now no new failures in either direction. What remains is seen, not measured: "Resources" and "Pricing" sit over the hero picture, and the board says 76% of the first view is that picture. 40 s |
| react.dev, try-on at 1440 and 390 | 93% of text repainted. Night shift: 5 new failures at 1440, four of them the code samples' light-theme syntax colours (no role, kept) on a code block that moved with the ground (the static-value navy at 1.35:1, the property blue at 2.85:1), and the search box's hint grey at 2.8:1. Paper ledger: 2, the keyword red at 4.05:1 on warm paper. A direction needs a dark code theme before it is picked, found before any build. Matching inherited failures by the remapped colour pair rather than the selector added the 1.35:1 navy, which a failure at the same selector as built had hidden. 36 s |
| Order on the real sites, 1440 and 390 | GOV.UK, Stripe and react.dev: nothing. MDN: first two `focus-order` findings, both wrong: a two-column footer read in rows (led to the XY-cut) and a news card whose date moved but whose links did not (led to judging Tab by the focusable children only). Now one `reading-order` question: the date is seen 2nd and read 3rd |
| Cost of the order check | `atelierMeasure()` with and without it on the same loaded page: Stripe 33 and 34 ms, MDN 8 and 8 ms, GOV.UK 10 and 10 ms. A container's children are read only once its computed style says it can reorder |
| Squint view | GOV.UK at 1440: the cookie banner's green buttons have as much mass as the hero, which the blurred capture shows and no measurement names |

### Not tested (0.12.0)

- Try-on on signed-in apps and under `--scheme dark` beyond the unit tests; on pages with frames or closed shadow roots, whose colours are left (and not counted).
- Whether a person picks better from the try-on board than from the specimen board: no study.
- Right-to-left pages in the reading-order check (the XY-cut reads columns right to left; covered by code, not a fixture).
- The squint view's blur radius (8px) against designers' own squinting.

## Known minor gaps

- A DESIGN.md that forbids edits should have a documented side-file behaviour. The skill already did this in testing, but it is not written down.
- No named read-only agent type for the critique reviewer.
- Contrast thresholds live in `color.md`, not inline in SKILL.md.

## Cost

Round 1 cost about $34 in API-equivalent usage. Rounds 2 and 3 cost about $5–10 per run. Full runs regularly hit the 5-hour usage limit and were resumed.

## Image credits

The hotel comparison image contains photographs from Wikimedia Commons, shown as illustrative stock. These photographs remain under their licences:

- Harbour: Carroll Pierce, CC BY-SA 2.0.
- Harbour stores: Colin Smith, CC BY-SA 2.0.
- Ropery: Nilfanion, CC BY-SA 4.0.
- Oysters: Nikodem Nijaki, CC BY-SA 3.0.
- Ferry: Mike Pennington, CC BY-SA 2.0.

None shows the fictional hotel.

## 0.13.0: the person's bar before the skill's taste

A real 0.12 run on a personal developer portfolio passed every measured check and was rejected. The person's own examples of what they wanted were personal-brand portfolios. The diagnosis is in `docs/superpowers/specs/2026-12-08-atelier-person-first.md`. The fix changes the workflow, so it was validated by replay, not by a fixture.

| Check | Result |
|---|---|
| Replay of the original request against 0.13's text, by a fresh reviewer that saw only the skill files, up to the pick | **Questions:** asks for two to four taste anchors; recommends "a photo you provide", not "no photo"; recommends a CV download with the phone number removed, not "no CV" (0.12 recommended no photo and no CV download, and never asked for sites). **Brief:** writes "Asked for" with every quality the person named. **Directions:** one in the anchors' language, every one delivering every ask; gradients, glow, a large hero and cards of real work stay off the avoid lists (0.12 avoided all of them in every direction). **The pick:** first-view sketches beside the anchors, because the asks are about motion and 3D. **Done:** a missing ask keeps the loop going. |
| What the replay found ambiguous, and was fixed before commit | The sketches contradicted "Direction before code"; the "stop after two passes" rule contradicted "a missing ask is material" (now up to four passes); the contract's `feedback` motion stance would have flagged the motion that was asked for (now `expressive`); the old one-set-piece cap was stated first and unqualified; the unattended rules still said "choose the strongest"; "staples stay" could be read as "copy the anchors"; nothing said whether the board stays beside the sketches; and the avoid list had no rule before the anchors are known |
| Not built, and why | An `asks` check that measures smooth scrolling, scroll-linked transforms, WebGL and imagery share. The rejected build has all of these, so it would have passed |
| Regression | `test_the_persons_bar_comes_before_the_skills_taste` pins each rule in the skill text |
| Every kind of product, mobile apps (0.14.0) | The asks and anchors apply to every new surface and redesign. `mobile.md` gives native and cross-platform apps a path, with the evidence from the platform's own tools. The `simctl` and `adb` commands and `performAccessibilityAudit` were checked against Apple's and Android's documentation; they were not run, because no simulator or emulator is installed on the validation machine |
| Not tested | A full build from the same request under 0.13, any mobile app on a device, and whether the person picks the new run's directions. The replay is a reading of the text, not a run |

