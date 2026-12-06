# Atelier 0.6: states with steps, and the contract at every width

Date: 2026-12-06. Builds on 0.5 (`2026-12-05-atelier-states-and-dossier.md`).

## Problem

1. **A state is one action.** `--state WIDTH:NAME=ACTION:SELECTOR` clicks, hovers or focuses one element. The states SKILL.md step 6 asks for most often need more than one step:
   - an error message: fill a field, then submit;
   - a nested menu: open the menu, then open the submenu;
   - a search dialog: press a shortcut, type a query, then wait for the results;
   - a route that lives only in memory: click through a client-side router.

   0.5 listed states on a signed-in app and states with several steps as untested. 0.4 listed single-page apps whose routes are not reachable by URL. All three come down to the same limit.
2. **The contract is checked at one width.** contract.md says "Everything is measured at the widest captured width; responsive variants are judged from the captures." The narrow layout is where a second corner radius, a shadow under a mobile drawer or a fallback face turns up, often inside a media query that the widest width never applies. A reviewer cannot see a 12px radius in a screenshot against a contract that allows 4.

## Landscape

| Tool | Multi-step flows | Gap |
|---|---|---|
| Chrome DevTools Recorder | Records a flow as JSON steps (click, change, keyDown, waitForElement, navigate) and replays it or measures its performance | No design or accessibility checks on the states it reaches |
| Lighthouse user flows | Puppeteer script; snapshot mode audits a page in a state without reloading | No design checks; reports the whole page again, not what the state added |
| Storybook play functions | A component's interactions run before axe or a snapshot | Component-level; no product direction |

Sources: developer.chrome.com/docs/devtools/recorder/reference; web.dev/articles/lighthouse-user-flows; storybook.js.org/docs/writing-tests/accessibility-testing.

None of these checks a reached state against the product's own design direction, or separates what the state adds from what the page already had. Atelier already does both for a single action (0.5); the gap is the steps.

## Decisions

| Candidate | Decision | Why |
|---|---|---|
| `--states FILE`: a JSON list of `{name, width, steps}` | **Built** | Any separator inside the `--state` string collides with selectors: `>` is the child combinator, `=` and `[...]` appear in attribute selectors, `>>` chains Playwright selectors |
| Verbs: click, hover, focus, fill (with `text`), select (with `value`), check, press (a key, optionally `on` a selector), wait (for a visible selector, with `timeout`) | **Built** | Covers forms, menus, dialogs and keyboard shortcuts; each is one Playwright call |
| Validate the whole file before the browser starts, listing every problem | **Built** | The same rule as the direction contract: a typo found after five minutes of capture wastes the run |
| `--state` unchanged; it becomes a one-step state internally | **Built** | No change for existing users; a one-step file entry gives the same evidence |
| A failed step names its number, verb and selector; the state is not measured | **Built** | A half-reached state measured as if complete would be wrong evidence |
| A final `wait` step replaces the 450 ms pause | **Built** | What was waited for is already there |
| Navigation is judged by the document, not the URL: a marker set on `window` after the load | **Built** | Marker gone means a new page loaded (noted, not measured). Marker kept with a new URL is a client-side route (pushState, hash): measured as a state, labelled "client route /path". Closes 0.4's gap for routes that live only in memory |
| Typed text and chosen values never written down | **Built** | Evidence, the report, the dossier and error messages record "fill #password (12 characters)". A failed step's error text has the value removed |
| A note on stderr when states fill, choose or press keys while `--storage-state` is set | **Built** | A submit on a signed-in app can create records; the docs say to use a test account on a local or staging server. Steps are written by the user, never discovered |
| Direction checks at every captured width | **Built** | A radius, shadow, off-palette colour or extra face that only a narrow layout renders is a finding at that width. Findings merge by key, so one seen at 1440 and 390 is one finding at both widths |
| At narrower widths, drop the accent budget, spacing rhythm, avoid list, unused faces and theme check | **Built** | The accent budget is a first-viewport share of the widest layout; spacing and patterns describe the page at rest; a face hidden on mobile is not missing; the theme is the same at every width |
| Budgets (type sizes, button styles) keyed per narrower width, never unioned across widths | **Built** | Fluid type (`clamp()`) renders different sizes at each width; a union would always break the budget |
| The conformance table stays widest-only, with a line naming aspects off only at narrower widths | **Built** | Keeps "each off row has a finding" true without tripling the table |
| Import Chrome Recorder JSON | Deferred | A second step format to keep in step; the native file is short to write |
| States in `survey` | Deferred again | The survey stays quiet; states belong to the page being worked on |
| Loading and empty states | Deferred | Loading needs throttling or request interception; empty states need data |
| Mapping findings to source lines | Deferred | The builder already searches the source; a heuristic mapping would be noise |
| Crawling beyond the first route's links; paired reviewer runs | Deferred again | Unbounded cost; $5–34 a run and the 5-hour limit |

## Acceptance

- [ ] A states file with an unknown verb, a missing selector, a fill without text, a width not captured, a reserved name and a duplicate name exits before the browser starts, listing all six.
- [ ] A form error state (fill, then click submit, then wait for the alert) is reached and measured, and only what it adds is reported, keyed `state|<name>|…`.
- [ ] A nested menu (click, then click) reaches the submenu; a finding planted only in the submenu is reported.
- [ ] A one-step file entry gives the same state findings as the equivalent `--state`.
- [ ] A failed step is reported with its number, verb and selector, and the state is not measured.
- [ ] A pushState route is measured and labelled as a client route; a real link is noted as navigation and not measured.
- [ ] A token-like fill value appears in no file the run writes, nor in the console line of a failed step.
- [ ] A radius and a shadow that only a mobile media query applies are direction findings at 390 only; the conformance table notes them.
- [ ] A fluid type scale within budget at each width is not reported as over budget.
- [ ] A real site, read-only: a search dialog reached by a shortcut, a typed query and a wait, confirmed from the screenshot.
