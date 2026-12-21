# Changelog

All notable changes are listed here. The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/) and the project uses [Semantic Versioning](https://semver.org/).

## [Unreleased]

### Fixed
- `job-application-assistant` 0.5.3, from second-opinion reviews by Codex and Gemini (Antigravity). Market keyword list: an ad reposted or cross-posted counts once; ads must be from the last 60 days and the list is rebuilt after about three months; what to do when no term reaches two ads; step 2 reports each missing term and why. Sri Lankan CVs include referees only when the candidate names them and each has agreed, with the details they agreed to share, inside the two pages. Finance profile: local standards are paired with IFRS and ISA names only when the work used them; AAT letters only once membership is granted; a CA Sri Lanka answer when no level is passed; "contact block", not "header", in the CV order; sources aligned with the text.

### Added
- `job-application-assistant` 0.5.2: a market keyword list (5 to 8 real ads, terms in at least two) to build and measure a base CV before there is one ad; Sri Lanka in the finance profile (CA Sri Lanka, AAT Sri Lanka and CMA Sri Lanka from their own sites, local standards paired with their IFRS and ISA names, local tax terms and job sites); two referees, with consent, for Sri Lankan CVs; a reworded CV is confirmed with the candidate, not taken as evidence; `ats_check.py` accepts "Professional Qualifications", "Referees" and "References" as headings, and refuses a `--terms` file with no terms instead of reporting 0/0 as 100%.
- `atelier` 0.12.0, the directions on the product itself, and the order a page is read in. Design and research: `docs/superpowers/specs/2026-12-08-atelier-tryon-and-order.md`; tests: `tests/test_atelier_tryon.py`, `tests/test_atelier_order.py`; validation: `docs/atelier/VALIDATION.md`.
  - `atelier.py tryon` paints every proposed direction onto a live page of the product before anything is built: colours by role (a role, a mix of two roles, or a step on the grey ladder; colours no role owns stay, with the text on them), faces by family, corners and shadows. It writes a board of the real page in each direction (`review/tryon/index.html`) with what each would break there: contrast failures new to the direction, text a new face cuts off (`tryon-fit`), faces that fall back, and how much of the first view is imagery no palette touches. A simulation for choosing: it writes `tryon.json`, never `evidence.json`. The run dossier links it. New reference: `references/tryon.md`.
  - `focus-order` and `reading-order`: flex and grid layouts that show content in a different order than keyboard and screen-reader users meet it (WCAG 2.4.3, 1.3.2), with the order seen read by XY-cut so column layouts are not flagged. `focus-order` is measured and cannot be accepted; `reading-order` is uncertain.
  - `capture --primary SELECTOR`: the primary action the composition chose, at every width: missing or hidden, below the first view, covered, or styled like the controls around it.
  - A squint view per width (`<width>-squint.png`, the first view blurred) for the reviewer to judge hierarchy against the Compose step's intended order; `--no-squint` skips it.

### Changed
- `atelier` 0.14.0, the person's bar for every kind of product, and a path for mobile apps. Decisions: `docs/superpowers/specs/2026-12-08-atelier-person-first.md`, "Every kind of product, and mobile apps (0.14.0)".
  - **Every kind of product:** 0.13's asks and the anchors now apply to all of them, not only brand sites. Anchors are products of the same kind as the one being built: sites, apps, work tools or dashboards. The asks table gains "fast", "simple", "native feel" and "playful". The library guidance no longer holds back 3D, smooth scrolling or scroll-linked motion the person asked for.
  - **Mobile apps** (`references/mobile.md`), a new surface:
    - the platform's conventions (iOS HIG, Material 3) as staples, and tokens in each stack's own mechanism (SwiftUI, Compose, Flutter, React Native);
    - reach, safe areas, springs, haptics and reduced motion;
    - 44 pt and 48 dp targets, and the largest text sizes;
    - evidence from a simulator or device (`simctl`, `adb`, `performAccessibilityAudit`, Espresso checks), because `capture` reads web pages only; a web build as a measured proxy; and `atelier.py sheet` beside the anchors' screens;
    - an app's anchors are saved screenshots of apps, with no web capture required;
    - a "Platform" question in the critique, asked only of the platforms the app ships to.
- `atelier` 0.13.0, the person's bar before the skill's taste. A run asked for a "premium, animated, parallax, 3D" personal portfolio, and the person's ideal sites turned out to be personal-brand portfolios. The run delivered a clever concept about the person that passed every measured check, and none of what they meant. Diagnosis and decisions: `docs/superpowers/specs/2026-12-08-atelier-person-first.md`.
  - **The asks:** the person's own words, generic ones included, are written down verbatim, each with what it will look like. Every direction must deliver them, the reviewer checks them, and the report says where each was delivered. "Premium" still fails as a concept, but no longer as an ask.
  - **Taste anchors:** on a brand, marketing or personal surface with no sites named, the skill asks for two to four the person wishes theirs felt like. They are captured first and outrank the skill's own references. What every anchor shares (its staples) stays off the avoid list unless the person drops it.
  - **The pick:** one direction must be in the anchors' language, executed better than any of them. When the asks are about motion, 3D or imagery, each direction's first view is sketched and captured beside the anchors, because a board of type and swatches cannot show any of those.
  - **Recommended answers** never drop an ask or a staple without naming the cost; they offer the safe version (a CV with the phone number removed, not no CV).
  - **Motion the person asked for** is designed as a system, not capped at one set piece. Zero measured findings is hygiene, not done: a missing ask, or a build that loses beside the anchors, is material. Adds a "Personal brand / portfolio" surface.
- `atelier` 0.12.0: every `capture` and `report` now looks for `focus-order` and `reading-order`, and `capture` writes a squint view at each width by default. `focus-order` is measured and cannot be accepted, so a CI gate (`atelier.py check`) that passed on 0.11 can fail on it after the upgrade with no change to the product; fix the layout or baseline it (`references/ci.md`).

## [0.9.0] - 2026-12-08

### Added
- `atelier` 0.11.0, the page as its readers set it. Design and research: `docs/superpowers/specs/2026-12-07-atelier-user-adaptations.md`; tests: `tests/test_atelier_adapt.py` (a fixture with one planted defect per check beside near misses, a page under a content security policy, and a page with no background); validation: `docs/atelier/VALIDATION.md`.
  - `capture --adapt` loads the widest and narrowest widths again under each reader setting and reports what it newly breaks:
    - WCAG 1.4.12 text spacing (`text-spacing`);
    - the browser's own text size doubled through the DevTools protocol (`text-size`), plus the share of text set in px that ignores it;
    - light and dark contrast themes (`forced-colours`): buttons and fields whose only edge was a fill or shadow, and SVG icons that keep a colour the theme cannot see.
  - Text cut off by a box that hides overflow (both axes), text overlapping other text, and sideways scrolling are new measurements in measure.js (`atelierAdaptProbe`, `atelierForcedSnapshot`, `atelierForcedCheck`).
  - Each setting is measured before, with and after; a change still there once the setting is removed is left out and counted, so moving content is never blamed on the reader. Text spacing is applied as a constructed stylesheet, so a content security policy cannot refuse it; text a style attribute holds with !important is named, and any other text the sheet could not reach is counted as not tested.
  - Captures `1440-text-spacing.png`, `-text-size.png`, `-contrast-light.png` and `-contrast-dark.png`; a "User adaptations" table in evidence.md. The findings cannot be accepted. Without `--adapt` nothing changes.
- `atelier` 0.10.0, the contract a product already keeps. Design and research: `docs/superpowers/specs/2026-12-07-atelier-infer-contract.md`; tests: `tests/test_atelier_infer.py`; validation: `docs/atelier/VALIDATION.md`.
  - `atelier.py infer` reads a survey, capture folders or evidence.json files (no browser) and writes the design system the product repeats as a valid direction contract: role and extra colours (by their `:root` token when every route defines one), faces, type-size and button-style budgets, spacing base, radii, shadow and motion stances, accent budget, and dark-scheme colours.
  - A value is kept when it repeats, on two routes or more than once on one; the rest are named as outliers with their routes and widths. `avoid` and `embrace` are never inferred.
  - inferred.md checks every route and width against the inferred contract, exactly as `capture --direction` will, so an existing product goes from survey to contract to `capture --direction` and the `check` gate without writing the contract by hand.
  - `tokens.tokens.json` exports the system as Design Tokens (DTCG 2025.10). A directions.json that `infer` did not write is never overwritten.
- `atelier` 0.9.0, where each value comes from. Design and research: `docs/superpowers/specs/2026-12-06-atelier-source-tracing.md`; tests: `tests/test_atelier_source.py` (a fixture with one element per cascade case and a Dart Sass source map); validation: `docs/atelier/VALIDATION.md`.
  - Each radius, shadow and colour finding (contrast, off-token, off-palette) is traced on the live page, at its width or in its state, to the declaration that won: the rule's selector, file and line (the original line through a source map), the style attribute, an inherited colour, the browser's default, or a script-built sheet. evidence.md shows it in a "Set by" column.
  - A `var()` names where each custom property is defined and its value, so a fix can land on the token.
  - Each trace is checked against the rendered value; a value no declaration reproduces (an animation) is "not traced", never a wrong line.
  - `inherit` is walked past to the rule that decides the value; the corner and border side traced are the ones measured; `currentColor` names where the text colour is set; a narrower width's own rule is shown beside the widest one's.
  - Source maps are read only from a `data:` URI or the captured site's origin, at most 5 MB, refused before the rest is read. Paths are relative to the working folder or the site; never absolute.
  - `check --format github` annotations carry `file=` and `line=` for files in the checkout. `--no-trace` turns tracing off. Finding keys and text are unchanged.
- `atelier` 0.8.0, accepted findings and a CI gate. Design and research: `docs/superpowers/specs/2026-12-06-atelier-accepted-and-gate.md`; tests: `tests/test_atelier_gate.py`; validation: `docs/atelier/VALIDATION.md`.
  - `review/accepted.json` records a measured finding left on purpose: its exact key, the reason, and an optional end date. `--accepted` on `capture` and `report` moves it to an "Accepted" section of evidence.md; evidence.json keeps every finding, so keys and `--compare` are unchanged. The dossier shows the same.
  - Accessibility findings (contrast, target size, names, focus, headings, lang, sideways scrolling, reduced motion, missing alt) cannot be accepted, in a state or a pseudo-locale pass too. Expired and stale acceptances are named.
  - `atelier.py check evidence.json`: exit 0 clean, 1 on an open measured finding, 2 on broken input. Uncertain findings never fail; runtime findings only with `--runtime`. `--write-baseline` and `--baseline` let a gate start on a product with known findings. `--format github` writes escaped error annotations (at most 10) and a step summary.
  - New `references/ci.md`, with an example GitHub Actions job.
- `atelier` 0.7.0, loading, empty and error states. Design and research: `docs/superpowers/specs/2026-12-06-atelier-network-states.md`; tests: `tests/test_atelier_network.py` (a fixture that fetches its list after load, with a planted defect in its skeleton, empty message, error banner and offline note, an error it throws on 500, and an offline-first variant whose service worker answers the API).
  - A state in the `--states` file can carry `network` rules: a URL glob, an optional method, and `hold` (loading), `fail` (network error) or `respond` (a status with JSON or text: empty, server error). `"offline": true` takes the browser offline after the load. Steps become optional.
  - Rules touch only `fetch` and XHR requests, on the state's own browser context, with service workers blocked so a worker cannot answer around them.
  - Capture waits for every rule to meet a request; a rule that matched nothing is noted on the state. The failed requests a state caused are not runtime findings; an error the app throws in response is. Bodies are never recorded.
- `atelier` 0.6.0, states in several steps and the contract at every width. Design and research: `docs/superpowers/specs/2026-12-06-atelier-flows-and-widths.md`; tests: `tests/test_atelier_flows.py` (a fixture with a late form error that echoes what was typed, a nested menu, a keyboard-opened search, a pushState route and a mobile-only radius and shadow under a fluid type scale).
  - `capture --states FILE` runs states of several steps: click, hover, focus, fill, select, check, press and wait. The whole file is checked before the browser starts; a failed step is named and its state is not measured; `--state` is a one-step state with the same evidence.
  - A state that changes the URL without loading a page (a client-side route) is measured and labelled; one that loads another page is noted, as before. This is judged by the document, not the URL.
  - What a step types or chooses is never written down, and is removed from evidence wherever the page echoed it back, percent-encoded forms included. A failed request is now logged without its query.
  - Each state runs in its own browser context, so a cookie or stored setting one state writes (a dismissed banner, a chosen theme) no longer carries into the next.
  - Direction checks run at every captured width, so a radius, shadow, colour or face that only the narrow layout renders is a finding at that width. Type-size and button-style budgets are counted per width, never across widths.
- `atelier` 0.5.0, measured states and the run dossier. Design and research: `docs/superpowers/specs/2026-12-05-atelier-states-and-dossier.md`; tests: `tests/test_atelier_states.py` (a menu fixture that closes on scroll) and `tests/test_atelier_dossier.py`.
  - Every `--state` (an open menu, a dialog, hover, focus) is now measured, not only captured. It gets the page's checks and the direction contract, and evidence.md lists only what the state adds at that width, keyed `state|<name>|…` so `--compare` tracks it. Type-size and button-style budgets count page and state together. Overlays, first-viewport shares, motion and spacing are not checked in a state. A click that navigates is noted with its path, and a click that changed nothing asks for the capture to be checked rather than passing as clean.
  - `dossier` writes `review/dossier.html`, one offline record of a run: the direction and brief, every pass with resolved, new and persisting findings, what is still open, conformance first against last, states, surveys, references, captures, and a named list of what the run is missing. It reads known paths only, escapes all text, has no scripts or remote resources, and links captures by relative path.
- `atelier` 0.4.0, the product, not the page. Design and research: `docs/superpowers/specs/2026-12-05-atelier-survey-and-schemes.md`; tests: `tests/test_atelier_survey.py`, with a small linked fixture site, two dark-theme pages and a signed-in test server on 127.0.0.1.
  - `survey` captures several routes of one product in one browser (`--routes`, opt-in `--discover`, `--max-routes`) and writes `survey.md` beside each route's own evidence.md. It covers:
    - the direction's type-size budget and the new button-style budget (`controls_max`), checked on the union of routes;
    - findings seen on several routes, grouped as "seen on N routes", never claimed as one shared component;
    - an inventory of sizes, faces, radii and button styles with the routes each appears on, where one-offs are inventory, not findings;
    - routes that redirect to one page, such as a sign-in, measured once and reported;
    - routes that answer an HTTP error.

    Discovery follows only same-site page links, by path only, and never ones that look like actions (`logout`, `delete`, `cancel`, `disable`, `checkout`, …). It is refused while signed in, where signed-in routes are named instead. Route folders cannot leave `--out`, and only folders the run made are ever removed. Survey docs: `references/survey.md`.
  - Colour schemes in the contract: `schemes` declares a dark theme's colours (role colours and `colours` only; faces, budgets and stances are shared). `capture --scheme dark` and each scheme in a survey are checked against those colours. When the dark theme did not render, the run reports it in one finding instead of listing every light colour as off-palette.
  - Dark themes switched by a class or a stored setting: `--dark-class`, `--dark-storage` and `--dark-script` run before the page's scripts, under the dark scheme only.
  - Signed-in pages: `--storage-state` (capture and survey) uses a saved Playwright session. It is read in place, never copied, and recorded only as "signed in with --storage-state". A redirected capture says where it landed (scheme, host and path only).
  - `controls_max` is also checked per page, with each button style described (fill, text, corners, border, size, weight, height).

- `atelier` 0.3.0, the direction as a contract. Atelier now measures the design decisions, not only hygiene. Design and research: `docs/superpowers/specs/2026-12-05-atelier-direction-contract.md`; tests: `tests/test_atelier_direction.py`, with conforming and drifting fixture pages.
  - The picked entry of `review/directions.json` (the file the board already renders) is a **direction contract**: faces, role and extra colours (hex or `:root` custom property names), accent budget, type-size budget, spacing base, corner radii, shadow and motion stance, and patterns to avoid or embrace (`references/contract.md`). Unknown keys and bad values stop the run, so a typo cannot switch a check off.
  - `capture` and `report --direction` check the render against it: a "Direction conformance" table (declared, rendered, result) and `direction` findings. They cover a face that never loaded and shows a fallback, an undeclared face, a colour that is neither declared nor a mix of two declared colours, the accent over budget, extra type sizes, gaps off the spacing base, unlisted radii, shadows or animation against the stance, and avoided patterns. Embraced patterns are struck from the pattern questions automatically.
  - `--references`: reference sites are captured with the same tool. evidence.md puts the build's anatomy beside theirs: type sizes and scale step, faces, painted and chromatic colours, accent share, text coverage and content of the first viewport, button styles, radii, shadows, gaps, line length. It is an inventory with "outside the references' range" notes, never a score. Without references, evidence.md lists the build's own anatomy.
  - Contrast failures, the `contrast` command and the board's pre-checks now name a fix: the nearest passing colour (same hue and chroma, lightness moved, gamut-mapped in OKLCH) and a passing token of the same hue when one exists.
  - Colour vision: `colour-vision` findings for colours the page uses that merge under simulated protanopia, deuteranopia or tritanopia (Machado 2009). `vision` checks planned status and chart colours, and `capture --vision` saves screenshots under each simulation.
  - The reviewer agent reads the conformance and reference tables; SKILL.md, direction, critique, design-md, colour and data-product guidance use them.
- `atelier` 0.2.0, measured evidence. The skill now measures the rendered page instead of only looking at it. Design: `docs/superpowers/specs/2026-12-05-atelier-measured-evidence.md`; tests: `tests/test_atelier_tools.py` (browser tests skip without Playwright).
  - `scripts/atelier.py capture` captures every width, the named states and a reduced-motion pass. It writes `evidence.md`, which covers computed contrast through composited backgrounds (oklch included), keyboard focus, overflow, clipped text, 24px target size with the spacing exception, accessible names, images, headings, token adherence against `:root` colour tokens, and console and network errors. Each finding is marked measured or uncertain. Text over images or gradients is reported as not measured, never guessed.
  - `--pseudo-locale` recaptures with accented, roughly 40% longer text and reports layout that only breaks then. `--compare` adds resolved, new and persisting findings to each critique pass.
  - Pattern questions link the measured signals to `patterns.md` entries. They are prompts to check against the brief, not verdicts.
  - `board` renders the three directions as specimens in their own faces and colours, with contrast pre-checks, so a person picks by eye.
  - `sheet` puts the build beside its references, or one pass beside the next, in one image for the reviewer.
  - `ledger` is an opt-in, local record of palettes and faces across projects. It flags when a new direction repeats an earlier project, which validation caught twice. `ATELIER_LEDGER=off` disables it.
  - `scripts/measure.js` works with any browser tool that runs JavaScript; `atelier.py report` turns its output into the same evidence.md.
  - `contrast` checks planned token pairs before anything is built.
  - `review/STATE.md` and `review/BRIEF.md` let an interrupted run resume where it stopped; `capture` keeps the state's latest-capture line current.

### Fixed
- `workbench` 0.1.1: the version moves with the README change that says it reads PR status through `gh`, so `claude plugin update` delivers it to existing installs.
- `atelier`: a failed request on the page's own site is named by its path, so its runtime key is the same on any port or host. Its `--compare` key changes once.
- `atelier`: custom properties are now read from the computed style as well, so pages whose CSS the browser will not expose (cross-origin stylesheets, `file://` pages) get token adherence and contract token checks instead of skipping them.

## [0.8.0] - 2026-12-05

### Added
- `atelier` 0.1.0: an art-direction-first design workflow for websites, dashboards and app UI, run only by `/teran-skills:atelier`. It inspects the product, writes a Direction Brief checked against at least two captured live reference sites, builds in the project's stack (with a default kit of headless primitives, date picker, TanStack Table, Sonner and cmdk for new apps, restyled to the brief), captures the result at three widths, and runs a fresh read-only reviewer for two fix passes plus a verification review. It reads familiar "AI" patterns in context instead of banning them. Validation runs and screenshots: `docs/atelier/VALIDATION.md`; structure checks: `tests/test_atelier_skill.py`.
  - A read-only `atelier-reviewer` agent (Read, Glob and Grep only) for the critique passes, so "edit nothing" is enforced by its tools. Hand-copied installs fall back to a general-purpose subagent.
  - A DESIGN.md that forbids edits stays byte-identical; the Atelier section goes to a `DESIGN.atelier.md` side file, and the report says so.
  - SKILL.md states the contrast thresholds inline: 4.5:1 for body and essential UI text, 3:1 for large text and meaningful non-text UI.
- `job-application-assistant` 0.5.0: any role, not only engineering. Role profiles for 16 role families plus an any-role fallback (`references/roles/`) cover evidence, ATS keywords, CV shape, portfolio and interview material per family. A QA example bank is included.
- Layoff guidance (`references/layoff.md`): explaining the layoff, references from the old employer, notice and garden-leave answers for forms (severance is never asked), a weekly pace plan, and visa grace periods for 10 countries from official sources.
- Adaptive intake: the assistant reads the CV first, asks role family first, branches on the answers, offers personalised recommendations and handles urgent cases first. Work rights are asked before triage. Questions before work starts dropped from 5-6 to 3-5 on the new eval scenarios.
- Home-country and mixed searches: no sponsorship questions when searching at home. Sri Lanka added to the CV and job-site tables.
- Role-neutral answer bank: `role_family` and `experience` keys, with per-key fallback to the 0.4.0 `years` block, used by `answers.mjs` and `triage.py`.
- Six new eval scenarios (roles, layoff, home-country search, urgent intake).
- `job-application-assistant` 0.4.0: assisted applying. A bundled apply engine (`scripts/apply/jaa.mjs`, Node and Playwright) drives one signed-in browser and prints JSON for any agent: LinkedIn search, scan, Easy Apply filling from an answer bank, drafts, approved-only submits, and profile reads and edits. The served browser listens on a random local port recorded in a 0600 file, and scanned ad text is marked untrusted. LinkedIn commands refuse to run until the candidate opts in after a risk warning, with a daily cap (default 15) and human-pace waits; `submit` refuses jobs missing from the candidate's approvals file.
- `scripts/apply/triage.py` sorts scanned ads into apply, check and skip (work-rights, clearance, residence, language and years clauses; sponsorship and relocation signals).
- New references: `setup.md` (check, ask, then install Node, Python, Playwright and LibreOffice; connect the Playwright MCP in Claude Code, Codex and other agents; team rollout) and `assisted-apply.md` (modes, opt-in text, answer bank, apply loop, result codes, batch report, salary fields, form pitfalls, employer ATS pages). `assets/answers.example.json` is a fictional answer bank.
- Tests: `tests/apply_answers.test.js` (answer rules from real form wording) and `tests/test_apply_triage.py`.
- `docs/superpowers/specs/2026-11-23-jaa-roadmap-1.0-design.md`: the roadmap from 0.5.1 to 1.0 (tracker, job sources and sponsor lookup, referrals, interviews and offers).

### Changed
- `job-application-assistant` 0.5.0: `triage.py`'s JSON field `stack_matched` is renamed `skills_matched`; update any script that reads it.
- `job-application-assistant` 0.5.0: the answer rules ask rather than over-claim. A credential answers only at the level held (store `istqb foundation level`, not `istqb`), clearance only through `policy.has_clearance` with any named level asked, total years only for the candidate's own field, and notice dropdowns from the bank's notice.
- The validator now checks `Contents` lists in reference subfolders.
- `job-application-assistant`: batch approval replaces "the candidate presses Submit". Forms are filled to their review page and submitted only after the candidate names the jobs. Required privacy-notice boxes are ticked only with the intake choice; marketing and "follow company" boxes stay off. Salary is a per-country figure from intake, never converted or invented; current salary is a decision and is never stored. Six new eval scenarios cover the opt-in, batch approval, number-only salary fields, pre-filled wrong files, setup on Codex and unknown questions.
- README restructured for readability: a short pitch, "What's inside", a quick start first, one-sentence skill rows, the agentic workflow explained as spec, check and rules, collapsible details, and an FAQ.

### Fixed
- `job-application-assistant` 0.5.1: the answer rules only ever get more cautious. A wrong "Yes" on a credential is a false claim on a real application, so every change here turns a possible wrong answer into a question for the candidate, never the reverse.
  - A credential named after "not", "non-", "other than", "besides", "except" or "instead of" is not claimed ("PRINCE2 (not PMP)", "a non-PMP certification").
  - "Both PMP and PRINCE2" needs every named credential: Yes only when each is held, No when one is not held, otherwise asked.
  - "PMP or PRINCE2" and "PMP and/or PRINCE2" are satisfied by any held credential: Yes when one is held, No only when each is known not held, otherwise asked.
  - Levels written as "L7", "level-7" or "Level Seven" count as levels, so they no longer match a different level.
  - A concentration joined by a hyphen ("CISSP-ISSAP") is not taken for the base credential.
  - No notice picks "immediately", otherwise only a range that starts at zero ("Less than 2 weeks"), never a fixed length.
  - The exact general question ("How many years of experience do you have in object-oriented software development?") counts as total years for software and 0.4.0 answer banks; a named skill before "experience" or after "in" is still asked.
  - Still asked rather than answered (safe, by design): spelled-out names in brackets ("PMP (Project Management Professional)"), versioned keys against version-free questions ("itil 4 foundation" vs "ITIL Foundation?"), and family questions ("ISTQB certification?").
- `job-application-assistant` answer rules (review of #14): a notice range such as "less than 2 weeks" only matches the same range, never "Immediately"; years of a specific skill in the candidate's field ("financial modeling") are asked instead of answered with the total; a one-letter skill key no longer matches C# or C++.
- `job-application-assistant`: the apply engine's `goto` refuses LinkedIn without the opt-in however it is reached: mixed case or a trailing dot in the host, `lnkd.in` short links, server redirect chains (checked hop by hop before navigating; a chain it cannot fully check is refused), client-side redirects, delayed refreshes and popups. The guard lives in the `serve` process, so it covers every tab for as long as the browser runs. It also opens only http and https URLs.
- The validator's privacy scan skips `node_modules` inside skills, as it already did for plugins, so an installed apply engine does not fail it.
- `setup/install.sh --check` now exits 1 when plugins are expected but cannot be verified because the `claude` CLI is missing, instead of reporting success.

## [0.7.0] - 2026-11-18

### Added
- Agentic workflow setup: `setup/install.sh` (profiles `minimal`, `recommended`, `full`; `--dry-run`, `--check`, `--with-tools`), `setup/uninstall.sh`, and `SETUP.md`, which an AI agent follows when someone pastes this repository and asks for it to be set up. The installer backs up anything it replaces, only sets settings that are unset, and records each file's origin, so uninstall removes what it created, restores files it replaced and keeps files that were already there or that you edited. `--check` verifies every recorded plugin and exits 1 when anything is missing.
- Core files the installer places in `~/.claude`: `/kickoff` (interview, `SPEC.md` with checkbox acceptance criteria, scaffold, `scripts/verify.sh`, Stop hook, the matching kit installed per project), `/commit-push-pr`, the `Explore` (Haiku), `ac-reviewer` and `browser-qa` agents, a TypeScript check hook and token-saving routing rules.
- 18 plugins in this marketplace: 14 project kits (web, mobile, API, AI app, CLI/npm, desktop, extension, bot, automation, data, game, media, infra, commerce), `freelance-kit`, `builder-kit`, and the `flowbar` and `workbench` mods.
- `docs/agentic-workflow.md`: the loop, which command to use when, and walkthroughs for a portfolio, a mobile app and a website.
- The validator checks every plugin (manifest, marketplace entry, `kit.json`, executable `verify.sh`), the setup scripts, and scans `plugins/` and `setup/` for secrets, emails and personal home paths. New installer tests and a CI job that runs `claude plugin validate . --strict`.

### Changed
- README: leads with the agentic setup alongside the skills, with the install profiles, the build loop, `/kickoff` examples, single-plugin installs, and the new repository layout and checks.

## [0.6.0] - 2026-11-17

### Changed

- `job-application-assistant` 0.3.0, easier questions: every question lists the recommended answer first, ends with a typed "Other", and the candidate can reply `ok` to take every recommended answer or change only some (`ok, 2c, 5: ~/CV.docx`). Pick-many questions say "(pick any)". The agent uses a structured question tool when it has one, and plays the answers back before starting.
- Without Jira or tracker access, the evidence question is a pick-any list: GitHub, GitLab or Bitbucket pull requests, reviews, issues and commits (recommended, with the `gh search` commands and a per-command work-account token); local repos; other trackers or exports; performance reviews and release notes.
- A new question once the CV and letter pass their checks: which job sites (recommended per region, with a new "Job sites by region" table), accounts and how to apply. On Seek, Indeed and LinkedIn the candidate creates the account from a setup sheet and applies from an answer sheet, because their terms forbid automated tools (Seek Website Terms 9(b), Indeed Terms of Service A.3, LinkedIn User Agreement 8.2; sources in the guide). Passwords, verification and Submit stay with the candidate.
- Four new eval scenarios (easy first message, GitHub evidence with a work account, the job-sites question, a request to create Seek and Indeed accounts and apply). With the skill, Haiku, Sonnet and Opus passed them; without it, Sonnet scored about 5 of 15.

## [0.5.0] - 2026-11-17

### Added

- Evals for `pr-review-with-ticket-context` (6 scenarios: no Jira connected, private ticket data with subagents, a fix that misses the root cause in another file, uncommitted local changes, several `gh` accounts, posting findings) and `sanitize-skill-for-public` (7 scenarios, one hands-on with a fictional private playbook in `evals/files/private-notes/`), each with trigger prompts.
- A test that keeps the sanitizer fixture's scanner hits in step with its eval.

### Changed

- Results from running the evals with subagents on Haiku, Sonnet and Opus, with and without the skills: with them, about 36 to 37 of 39 checks; without, about 22 to 28. Trigger prompts routed 20/20 on every model, against competing code-review, Jira and security skills.
- `pr-review-with-ticket-context` 0.2.0: when the Jira MCP is not connected, asks how to get the ticket as options with one recommended (connect the MCP); when asked to post, shows the exact comments first and posts only Section A rows of Medium and above, with Section B going to the ticket.
- `sanitize-skill-for-public` 0.2.0: asks how to build the term list as options with one recommended (draft it from the source material); a new mistake entry against a quiet name swap that leaves an identifying story.
- Both descriptions now list only when to use the skill, without a summary of the workflow. Routing stayed at 20/20 after the change.
- Hands-on runs of the sanitizer on Haiku and Sonnet produced copies that pass the scanner with a stricter term list than the agents were given.

## [0.4.0] - 2026-11-17


### Added

- `job-application-assistant` 0.2.0: an intake step (`references/intake.md`) that asks for every missing input as a choice with a recommended answer, including the paths to the old CV, degree certificate and transcript, and a fallback ladder when the work tracker (for example a Jira MCP) is not connected.
- `scripts/ats_check.py` in that skill (standard library only): reads a CV .docx the way a parser does and reports contact details hidden in headers or footers, tables, text boxes, images, columns, uncommon fonts, non-standard headings and mixed date styles, plus keyword coverage against a job ad's terms.
- `references/interview-prep.md`: STAR stories, gap answers and questions for the employer, built from the same evidence as the CV.
- Guidance on ad keywords, action-and-result bullets, more regional CV formats, scam and ghost-job checks, job sites' rules on automation, AI-use and voluntary diversity questions, and follow-ups.
- Tests for both scripts (`tests/test_ats_check.py`, `tests/build_letter.test.js`); CI now runs the Node tests too.
- `references/example.md`: a fictional end-to-end run (intake, checker output, tracker, stop-before-Submit report), and `assets/terms-example.txt` for `ats_check.py --terms`.
- The validator's privacy scan now also covers `.js`, `.mjs`, `.cjs` and `.ts` files in skills.
- `evals/evals.json` (8 scenarios: no tracker connected, missing paths, a scam recruiter, a keyword without evidence, a work-rights clause, stop before Submit, current salary, bulk automation) and `evals/triggers.json` for `job-application-assistant`.
- The validator checks the shape of `evals/evals.json` and `evals/triggers.json` when present, and requires a `## Contents` list in reference files over 100 lines.
- `docs/authoring-skills.md`: rules from Anthropic's skill-authoring guide (third-person trigger descriptions, references one level deep, copyable checklists, scripts run through their interpreter, documented constants, cited sources) and a section on evaluations.
- Research-backed guidance: fuller scam signs (payment methods, fake cheques, cloned sites, deepfake interviews), how to verify a recruiter and where to report; checking an employer's AI policy before drafting; asking for human review of a solely automated rejection under GDPR Article 22; a note on how sure the ATS layout rules are. Sources listed with the month checked.

### Changed

- `build_letter.js` checks every field's type, warns on letters under 150 or over 400 words and stops over 450, adds `--check` (no install needed), `--force` and `--help`, refuses to overwrite by default, and loads `docx` only when building. `scripts/package.json` pins `docx` to 9.15.2.
- The tracker table gains Applied and Follow up columns and more statuses.
- Plugin and marketplace descriptions name all three skills; new keywords `job-search`, `cv`, `ats`.
- `job-application-assistant` SKILL.md: a copyable progress checklist; scripts are called through `python`/`node`; `ats_check.py` is re-run until it exits 0; the description lists triggers only.
- Both scripts document why each constant has its value.
- New cover art that names no skill, so it stays current as skills are added: `docs/assets/banner-light.svg` and `banner-dark.svg` (shown by GitHub theme through `<picture>`) and a new `social-preview.svg`/`.png`, all generated by `docs/assets/make_banner.py`. `banner.svg` is removed.
- README: the ATS checker's Python requirement, the `evals/` folder in the layout, and how to run evals. The validator now also checks `srcset` paths in the README.
- After running the evals with subagents on Haiku, Sonnet and Opus (with and without the skill): triage now records every dropped ad in the tracker as `Skipped: <reason>` (Haiku and Sonnet left it out), and the progress checklist is used only for multi-step requests, kept in the agent's todo tool when it has one (Opus had pasted it into every reply). Two expected behaviours added to the evals to cover both, and `docs/authoring-skills.md` describes how to run evals with subagents.
- A second eval round: five more scenarios (profile sync, degree certificate, AI-use and diversity questions, an automated rejection with a follow-up, interview prep) and a hands-on one with a real CV fixture (`evals/files/cv-with-ats-problems.docx`) that the agent fixes with `ats_check.py`. Fixes from it: profile sync on a site that forbids automated tools (LinkedIn) is done through an edit sheet the candidate applies; keyword aliases must be other names for the same term, not broader ones (`REST APIs|API` overstated coverage); a new mistake entry against writing stronger words than the evidence and asking afterwards. A test keeps the fixture's findings in step with the eval.
- A third round: the core rules repeated five times (Haiku three, Sonnet two) all held, and a hands-on cover letter run on Haiku and Sonnet built valid 260-word letters with `build_letter.js --check` first. Haiku passed `--force` on a first build, so `cover-letters.md` now says to leave it off unless rebuilding a letter from the same session.

## [0.3.0] - 2026-11-17

### Added

- `job-application-assistant` skill: builds an ATS-safe CV from the candidate's own evidence, writes one cover letter per job ad, triages ads by work-rights clauses, syncs the job-site profile and fills in applications with a browser agent. It always stops before Submit and keeps salary and ID data out of files.
- `scripts/build_letter.js` inside that skill, with a placeholder template in `assets/cover-letter.json`: builds a one-page cover letter (.docx) and refuses to run while placeholders are left.
- Cover art: `docs/assets/banner.svg` for the README and `docs/assets/social-preview.png` (1280x640) for the GitHub social preview.
- `SUPPORT.md`.
- The validator now checks that every relative link and image in `README.md` exists.

### Changed

- README redesigned: banner, badges, why, skills table with example prompts, install and update steps, how-it-works diagram, repository layout, development and acknowledgements.

## [0.2.0] - 2026-11-16

### Added

- `sanitize-skill-for-public` skill: turns a skill or notes written for private or work use into a fictional, public-safe copy, and proves it with a scan. Prepares only; never publishes.
- `scripts/scan_terms.py` inside that skill: scans files, file names and git history for a private term list and for risky patterns (emails, ticket keys, ids, dates, internal links, secrets, home paths). Refuses a term list stored inside the scanned folder.

## [0.1.0] - 2026-11-16

### Added

- `pr-review-with-ticket-context` skill: reviews a pull request against its Jira ticket and returns two grids, comments on the files the PR changed and gaps outside the PR.
- Claude Code plugin and marketplace manifests.
- `scripts/validate_skills.py` and its tests, run in CI.
- Skill template, contributing guide, security policy and code of conduct.
- Release workflow: pushing a `vX.Y.Z` tag validates the repo and publishes a GitHub release from these notes.
