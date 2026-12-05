# Atelier 0.4: the product, not the page

Date: 2026-12-05. Builds on 0.3 (`2026-12-05-atelier-direction-contract.md`), which made the picked direction a contract and checked one rendered page against it.

## Problem

0.3 checks a page. Products are many pages, and the drift a design system exists to prevent happens between them:

- Four pages that each use four type sizes can still use eleven in all.
- A button style that is fine on one page is the third style in the product.
- A dark theme exists for half the routes.

Three gaps kept atelier from seeing a real product:

1. **One route at a time.** Nothing aggregated across routes, so product-level budgets could not be checked, and the same finding on every page read as one page's problem.
2. **One colour scheme.** The contract had one palette. A dark theme was either not checked, or checked against the light palette and reported as dozens of off-palette colours. Many apps switch theme with a class or a stored setting, so emulating `prefers-color-scheme` alone renders their light theme.
3. **Signed-out only.** Dashboards and web apps, atelier's main surfaces, sit behind a sign-in. A capture of `/reports` silently measured the login page.

## Landscape

The 0.3 research deferred a cross-route survey. This release builds on that research rather than redoing it.

| Tool or approach | What it measures | Gap |
|---|---|---|
| CSS Stats, Project Wallace | Unique colours, font sizes and other values declared in a site's CSS | Declared, not rendered; per stylesheet, not per route; no direction to compare with |
| Omlet, Figma library analytics | Component usage in code or design files | Usage, not the rendered language; nothing about the colours and sizes users see |
| Chromatic, Percy (visual regression) | Pixel changes per story or page between builds | Change, not drift from a declared direction; a consistent wrong style passes |
| Playwright `colorScheme`, DevTools emulation | Renders `prefers-color-scheme` | Class- and storage-switched themes stay light |
| Hallmark audit, Impeccable | Judge one page or the source with a model or fixed rules | No product-level budgets, no per-scheme palette |

Atelier is the only one of these that has the direction contract. 0.4 checks that contract across routes and themes, on what rendered.

## Decisions

| Candidate | Decision | Why |
|---|---|---|
| `survey` command: many routes in one browser, per-route evidence, one survey.md | **Built** | The core of the release |
| Product budgets on the union of routes (`type_sizes_max`, new `controls_max`) | **Built** | These budgets only add up across a product |
| One-off values (a size or style on one route) as findings | **Rejected**, inventory only | A home hero is always a one-off; flagging it breaks "judgment over rules" |
| "Seen on N routes" grouping of per-route findings | **Built**, worded honestly | Contrast and budget keys group cleanly; selector-keyed findings group only when the DOM path matches, so it never claims "shared component" |
| `schemes` in the contract (colour overrides only) | **Built** | Faces, budgets and stances are the direction; a theme that changes them is a different direction |
| Dark-theme hooks: `--dark-class`, `--dark-storage`, `--dark-script` | **Built** | Run before the page's scripts; cover Tailwind's class strategy, next-themes and anything else |
| "Theme did not render" as one finding | **Built** | Otherwise a missed hook produces a wall of off-palette findings |
| `--storage-state` (signed-in pages) | **Built**, treated as a secret | Read in place, never copied, never recorded (not even its path) |
| Sign-in wall detection | **Built** | Most routes landing on one page (query ignored: `/login?return_to=…`) is reported once and measured once |
| HTTP error routes | **Built** | A 404 at the requested URL is measured as the error page it is, and flagged |
| Link discovery | **Built, opt-in, signed out only** | Same site, path only, pages only, never paths that look like actions, never a form or a click. Refused with `--storage-state`: a block list cannot promise that a GET link in an app is safe, so signed-in routes are named |
| Crawling beyond the first route's links | Deferred | Unbounded cost; named routes choose better than a crawler |
| Survey inside every critique pass | Rejected | Minutes per pass, repeating the pass's own capture; the survey runs at the baseline and before the report |
| Per-route conformance diffs across surveys (`--compare` for survey) | Deferred | Each route's evidence.json already diffs with `capture --compare` |
| Interaction states in the survey (menus, dialogs) | Deferred | Needs per-route state scripts; `capture --state` covers the page being worked on |

## Related fixes found while building

- **Custom properties from unreadable stylesheets.** Token adherence and contract tokens read custom properties only from stylesheets the page can read. Cross-origin CSS (a CDN) and `file://` pages hid every token. Chromium lists custom properties in a computed style, so measure.js now reads them from there too. Pages served from a CDN get token checks for the first time.
- **Capture records where it landed.** A capture that was redirected (to a sign-in, a locale, a consent page) says so in evidence.md.

## Acceptance

- [x] A survey of a local three-page site finds a type-size budget and a button-style budget broken across routes while every route passes on its own.
- [x] A defect on every route (the same low-contrast footnote) shows as one row seen on 3 routes.
- [x] Discovery skips sign-out, `?delete=1`, a PDF, an external link, a path outside the site and fragments; the test server never sees `/logout`; discovery is refused while signed in.
- [x] Route folders cannot escape `--out` (`/../../etc/passwd` becomes `etc-passwd`).
- [x] Without a session, routes that redirect to `/login?return_to=…` are measured once and reported as a wall; with `--storage-state` every route is measured, and the session token appears in no written file.
- [x] A dark theme switched by media query, class or localStorage renders and is checked against the contract's dark colours; without the hook, one "did not render" finding and no palette findings.
- [x] Scheme overrides that are not colours, unknown schemes and typos stop the run.
- [x] Real sites: nextjs.org surveyed in light and dark across four routes; GitHub's signed-in routes report the sign-in wall and a 404.
