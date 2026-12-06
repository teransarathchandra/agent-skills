# States: menus, forms, loading, empty and errors

How `capture` measures a page in a state other than at rest, and how to write the states file. Captures and evidence.md are described in [evidence.md](evidence.md).

## Contents

- What a state reports
- States with steps
- Loading, empty and error states

## What a state reports

Each `--state` (an open menu, a dialog, hover, focus, an error) is measured with the same checks as its page and the direction contract. evidence.md lists only what the state adds to the page at that width, in a "States" section and in the findings as `state|<name>|…`, so `--compare` tracks a state across passes like anything else:

- the type-size and button-style budgets count page and state together, so the third button style inside a dialog is the page's third;
- overlays, first-viewport shares (the accent budget), motion, the spacing rhythm and unused faces describe the page at rest and are not checked in a state;
- a page control that the open state covers is not counted against the state's target sizes; a small close button inside it is;
- a click that navigates to another page is noted with its path and not measured: capture that page on its own;
- a name used at two widths (`390:menu` and `1440:menu`) is kept for both, as `menu-390` and `menu-1440`;
- "nothing new measured" comes with how many more visible text elements the state showed than the page. For a click that changed nothing, it asks you to check the capture rather than calling the state clean.

Write states for every surface that opens or changes in place: menus, dialogs, popovers, validation errors, empty and loading states. Measuring reads the page without scrolling, blurring or moving the pointer, so a menu that closes on scroll stays open while it is measured.

## States with steps

A state that needs more than one action goes in a JSON file, passed with `--states review/states.json` (alongside any `--state` flags):

```json
[
  {"name": "signup-error", "width": 390, "steps": [
    {"fill": "#email", "text": "not-an-email"},
    {"click": "button[type=submit]"},
    {"wait": "[role=alert]"}]},
  {"name": "rates-submenu", "width": 1440, "steps": [{"click": "#more"}, {"click": "#rates"}]},
  {"name": "search", "width": 1440, "steps": [
    {"press": "Control+k"}, {"wait": "[role=dialog]", "timeout": 3000}, {"fill": "[role=dialog] input", "text": "harbour"}]}
]
```

Each step is one object with one verb, whose value is a selector (Playwright syntax, so `text=Rates` and `>>` work):

| Verb | Does | Also takes |
|---|---|---|
| `click`, `hover`, `focus`, `check` | Acts on the first match | |
| `fill` | Types into a field | `text` (required) |
| `select` | Chooses an option of a `<select>` | `value` (required) |
| `press` | Presses a key such as `Escape`, `Enter` or `Control+k` | `on`: a selector to press it in; without it the key goes to the page |
| `wait` | Waits until the selector is visible | `timeout` in milliseconds, 100 to 30000 (default 5000) |

- The whole file is checked before the browser starts, and every problem is listed at once.
- A state ends after its last step: when that step is a `wait`, it is measured as soon as the wait is met, otherwise after a short pause.
- A step that fails (a selector that matches nothing, a wait that times out) is reported with its number, verb and selector, and the state is not measured.
- A state whose steps load another page is noted, as with `--state`. One whose steps load the same address again (a server-rendered form showing its errors; the query is ignored) is measured and labelled "the page loaded again". One that changes the URL without loading a page (a client-side route: `pushState` or a hash) is measured and labelled "client route /path". This reaches routes that live only in an app's memory. Its findings are what the route adds to the page the steps started from; to audit the route as a page of its own, capture it by URL or with `survey`.
- What is typed or chosen is never written down: evidence records "fill #email (12 characters)". Where the page shows the value back ("No account for …") and a finding quotes that text, or a console line repeats it (as typed or percent-encoded in an address), it is removed, for values of four characters or more. A word typed in one state is removed from all finding text, so type distinctive values. Screenshots do show it, so type test values, never a real password.
- On a signed-in app (`--storage-state`), a submit can create records. Use a test account on a local or staging server; capture prints a note whenever states run while signed in. Steps are always written by you, never discovered.
- A `--state` flag is a one-step state and gives the same evidence as the same step in a file.

## Loading, empty and error states

These states depend on the server, not on the user, so a builder with a seeded local server never sees them. A state can make them by holding, failing or answering the page's requests:

```json
[
  {"name": "list-loading", "width": 1440, "network": [{"match": "**/api/moorings*", "hold": true}]},
  {"name": "list-empty", "width": 1440, "network": [{"match": "**/api/moorings*", "respond": {"status": 200, "json": []}}]},
  {"name": "list-error", "width": 390, "network": [{"match": "**/api/moorings*", "respond": {"status": 500, "body": "oops"}}]},
  {"name": "save-failed", "width": 1440, "network": [{"match": "**/api/bookings", "method": "POST", "fail": true}],
   "steps": [{"fill": "#berth", "text": "A1"}, {"click": "button[type=submit]"}, {"wait": "[role=alert]"}]},
  {"name": "offline", "width": 390, "offline": true}
]
```

| Rule key | Means |
|---|---|
| `match` | A URL glob, as Playwright reads it: `*` stays within one path segment, `**` crosses them. `**/api/items` does not match `/api/items?page=1`; `**/api/items*` does |
| `method` | Optional: GET, POST, PUT, PATCH or DELETE. Without it, any method |
| `hold: true` | The request never completes while the state is measured: the loading state |
| `fail: true` | The request fails as a network error would: the offline or unreachable state |
| `respond` | An answer: `status` (default 200) and `json` (any JSON value, `null` included; sent as `application/json` unless `content_type` says otherwise) or `body` (text, `text/plain` unless `content_type` says otherwise): the empty state, a server error |

- `steps` are optional when a state has `network` or `offline`. `"offline": true` takes the browser offline after the page has loaded, for offline banners and retry prompts.
- Rules touch only requests the page makes with `fetch` or XHR. The page itself, its scripts, styles, images and fonts load normally, so a rule cannot break the capture.
- After the steps, capture waits up to 5 s for every rule to meet a request, because apps fetch after they start, often after the page's load. A rule that matched nothing is noted on the state ("may show the normal page"): check the glob, the method and the capture.
- Each state has its own browser context, so its rules never touch the page's own capture or the other states. Service workers are blocked in a state with rules; otherwise an offline-first app answers from its worker and every rule silently does nothing.
- The failed requests a state caused (the 500 it answered, the request it failed, anything the app tries once a state takes it offline) are not runtime findings. An error the app throws in response is: "the app throws when the API fails" is a defect.
- Evidence records each rule as "GET `**/api/moorings*` answered 200 JSON (matched 1)". Bodies are never written down, and a glob is cut at its query (`…?…`), since a query can carry a key. A rule that matched nothing gets a capture note under the state's heading, which is not a finding. What each rule met is kept when a step fails.
- A held request stays held until the capture closes the state's browser; it is never failed afterwards, which would make an app with no error handling throw an error the capture caused.
- No request a rule matches reaches the server, so these states are safe on a real site. A request no rule matches still does.
- Not covered: GraphQL (one endpoint serves every query, so a glob cannot tell them apart), WebSockets and server-sent events, and pages whose data arrives inside the HTML (seed the server instead).
