# Atelier 0.5: measured states and the run dossier

Date: 2026-12-05. Builds on 0.4 (`2026-12-05-atelier-survey-and-schemes.md`).

## Problem

1. **States are pictures, not evidence.** SKILL.md step 6 tells every run to capture states: an open menu, hover, focus, an error, an empty state, loading. `capture --state` loads the page, performs the action and takes a screenshot, but measures nothing. Menus, popovers and dialogs are where a third button style, a stray radius, a shadow under `shadows: "none"` or low-contrast text on a new surface turn up. All of that was left to a reviewer reading pixels, and contrast cannot be read from pixels.
2. **A run leaves a folder, not a record.** An atelier run writes a brief, a directions file, reference captures, three or more passes of evidence, a survey, sheets and a state file. Nobody can open one thing to see what was decided, what was found, what each pass fixed and what is still open. That matters most for unattended runs, a standard way to use the skill, where the person arrives after it has finished.

## Landscape

| Tool | States | Gap |
|---|---|---|
| Storybook a11y addon and test runner | Run axe on a story; a play function brings a component to a state first | Component-level, accessibility only, no design direction |
| Chromatic | Snapshots a story once its play function has finished; split stories for mid-sequence states | Visual change between builds, not conformance; a consistently wrong style passes |
| Lighthouse user flows, snapshot mode | Audits accessibility and SEO of a page in a given state without reloading it | No design checks; reports the whole page again, not what the state added |

Sources: storybook.js.org/docs/writing-tests/accessibility-testing; chromatic.com/docs/interactions; web.dev/articles/lighthouse-user-flows.

None of these checks a state against the product's own direction, or separates what the state adds from what the page already had.

## Decisions

| Candidate | Decision | Why |
|---|---|---|
| Measure every `--state` capture with the same checks as the page | **Built** | Closes the gap above; `measure.js` reads the page without scrolling, blurring or moving the pointer, so it does not close the state it measures |
| Report only what the state adds (absent from the base page at that width) | **Built** | The same rule as pseudo-locale: an existing problem is reported once, on the page |
| State keys `state\|<name>\|<key>` | **Built** | Stable across passes, so `--compare` tracks them |
| Budgets over page plus state (type sizes, button styles) | **Built** | The third button style inside a dialog is the product's third style |
| Overlay findings and first-viewport shares in states | **Dropped** | A menu or dialog covers the page by design; first-viewport accent share describes the page at rest |
| A click that navigates away | **Noted, not measured** | Another page is not a state of this one; the note gives the path only |
| `atelier.py dossier`: one offline HTML record of a run | **Built** | Brief, direction, references, every pass with resolved, new and persisting findings, what is still open, conformance first and last, survey, captures |
| Dossier reads only known paths | **Built** | Never globs arbitrary JSON, so a session file in `review/` cannot leak into it |
| Dossier embeds screenshots as base64 | **Rejected** | Full-page captures run to megabytes; relative links still work when `review/` is zipped |
| States in `survey` | Deferred | 0.4 kept the survey quiet; states belong to the page being worked on |
| Crawling beyond the first route's links | Deferred again | Unbounded cost; refused while signed in anyway |
| Paired reviewer runs to measure the effect of the evidence on reviews | Deferred | $5–34 a run and the 5-hour limit |

## Acceptance

- [x] A fixture menu that opens with low-contrast text, an undeclared button style, a 12px radius and a heavy shadow gives `state|menu|…` findings for each, and nothing the closed page already had.
- [x] The menu element is visible in the state's own measurement (measuring does not close it).
- [x] A focus ring that exists only under `:focus-visible` is present in a `focus:` state.
- [x] A state whose click navigates is noted with the path and not measured.
- [x] `--compare` reports a state finding as resolved once the fix lands.
- [x] `dossier` on a fixture run folder writes one HTML file with no external requests, escaped page text, every pass in order, the open measured findings of the last pass, and named gaps for anything missing.
- [x] A real site: one open state measured, with the screenshot confirming it stayed open.
