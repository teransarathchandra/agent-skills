# Atelier 0.7: loading, empty and error states

Date: 2026-12-06. Builds on 0.6 (`2026-12-06-atelier-flows-and-widths.md`).

## Problem

SKILL.md step 6 asks every run to capture empty, error and loading states, and the reviewer checklist asks for "at least one empty, error or loading state for data surfaces". 0.6 can click, type and wait, but it cannot produce any of these states, because they depend on the server rather than on the user:

- **Loading:** the data has not arrived yet. Skeletons and spinners are where a fourth grey, a shimmer under `motion: none` or a low-contrast placeholder turn up.
- **Empty:** the data arrived and there is none. Empty states are often written last and styled least.
- **Error:** the server answered 500, or the network failed. Error banners bring new colours, new radii and new copy. Pages also break here: an app that throws when its API fails is a real defect.

A builder working on a local server with seeded data never sees these states unless the tool makes them. 0.6 deferred them because they need control of the network.

## Landscape

| Tool | Network control | Gap |
|---|---|---|
| Playwright `route` | Hold, abort or answer any request in a test | A library call; checks nothing about how the resulting state looks |
| Storybook with MSW | Mock handlers per story, so a story can render loading, empty and error | Component-level; the state is checked only if someone adds a test, and never against a design direction |
| Chrome DevTools request blocking and throttling | Block a URL pattern, slow the network by hand | Manual; nothing measured |

Sources: playwright.dev/python/docs/network; playwright.dev/python/docs/service-workers; storybook.js.org/addons/msw-storybook-addon; developer.chrome.com/docs/devtools/network/reference.

Playwright's own documentation notes that requests a service worker answers are not seen by `route`, and recommends blocking service workers when requests are intercepted.

## Decisions

| Candidate | Decision | Why |
|---|---|---|
| An optional `network` list on each state in the `--states` file | **Built** | One file for everything a state needs; `steps` become optional when a state has `network` or `offline` |
| Rules: `match` (a URL glob), optional `method`, and exactly one of `hold`, `fail`, `respond` (`status`, then `json` or `body`) | **Built** | `hold` gives loading, `respond` with an empty list gives empty, `respond` with 500 or `fail` gives error |
| Rules touch only `fetch` and `xhr` requests, never the page itself, scripts, styles or images | **Built** | Holding a script or the document would block the page's `load` and time the capture out; a design state is about data |
| Delays | **Rejected** | A sleep in a route handler blocks the browser's message loop; `hold` is the deterministic loading state |
| After the steps, wait until every rule has matched a request (up to 5 s), then measure | **Built** | Apps fetch after hydration, often after `load`; measuring before the request was made would show the normal page |
| A rule that matched nothing is a note on the state | **Built** | A wrong glob is the likeliest mistake, and without the note an "empty state" that is really the full page passes as clean |
| Rules recorded as "GET `**/api/moorings*` → 200 JSON, matched 1"; bodies never recorded | **Built** | Enough to reproduce; a body can hold data that should not travel with evidence |
| Errors the state caused (the HTTP 500 it answered, the failed request it aborted) are not runtime findings | **Built** | They are the state working as asked. An uncaught page error the app throws in response is kept: that is a defect |
| Service workers blocked in a state with rules | **Built** | Otherwise a PWA answers from its worker and every rule silently does nothing (Playwright documentation) |
| `"offline": true` on a state | **Built** | Offline banners and retry prompts; the browser goes offline after the page loads |
| States with held requests skip waiting for the network to go quiet | **Built** | It never would; each state would wait out the full timeout |
| Each state's load and settle inside its own error handling | **Built** | A state now breaks loading on purpose; one broken state must not lose the capture |
| GraphQL operation matching | Deferred | One endpoint serves every query; matching on the request body is a second rule language |
| WebSockets and server-sent events | Deferred | Different interception API; few design states depend on them |
| Server-rendered loading and empty states | Not possible this way | The data is in the HTML; seed the server instead |
| Import Chrome Recorder JSON; crawling; paired reviewer runs | Deferred again | As in 0.6 |

## Acceptance

- [x] A states file with a rule missing `match`, a rule with both `hold` and `fail`, a `respond` with a status of 700, a `respond` with both `json` and `body`, an unknown rule key, and a state with neither steps nor network exits before the browser starts, listing all six.
- [x] A held request shows the fixture's skeleton; the skeleton's planted defect is reported as `state|loading|…`, and nothing the loaded page has.
- [x] An empty answer shows the empty message, with its planted defect.
- [x] A 500 answer shows the error banner with its planted defect; the HTTP 500 is not a runtime finding; the error the app throws on 500 is.
- [x] A failed request (`fail`) and `offline` each reach their error states.
- [x] A rule that matches nothing is noted on the state.
- [x] The base page and the other states are unaffected by any state's rules.
- [x] A rule on the page's own address, a script or a stylesheet leaves it alone.
- [x] Response bodies appear in no written file.
- [x] Each mechanism fails a test when removed: the fetch-and-XHR filter, waiting for matches, skipping the quiet-network wait for held requests, offline, quieting the failures a state caused (rules and offline), service-worker blocking, and keeping held requests held. Not tested this way: moving each state's load inside its own error handling, which has no deterministic failing load.
- [x] A real site, read-only by nature (matched requests never reach the server): a search's request held and failed after typing a query, confirmed from the screenshots.
