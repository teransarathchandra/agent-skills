# Surveying a product

A capture judges one page. A product is many pages, and the drift a design system exists to stop only shows across them: a third button style on the settings page, a fifth type size on pricing, a dark theme that half the routes never got. `survey` captures several routes of one product in one browser and writes what only shows across them.

## Contents

- When to survey
- Running it
- Reading survey.md
- Choosing routes
- Themes
- Signed-in pages
- Limits

## When to survey

A survey is a product check, not a critique pass. Run it:

- at the start of work on an existing product (`--out review/survey0`), next to the pass0 capture, to see the language the product actually has;
- once before the report (SKILL.md step 8) when the work touched more than one route, or a shared component or token.

The critique loop stays per page (critique.md); a survey per pass would cost minutes and repeat what the pass captures already show.

## Running it

```bash
python <skill>/scripts/atelier.py survey http://localhost:3000/ --out review/survey \
  --routes /pricing /settings /reports/42 [--discover] [--max-routes 8] \
  [--direction review/directions.json] [--schemes light,dark] [--dark-class dark] [--storage-state auth.json]
```

- The target is the first route. `--routes` adds paths (`/pricing`; for a local HTML site, paths inside its folder such as `docs/guide.html`) or full URLs on the same site. Another site stops the run.
- `--discover` also follows the first route's same-site links in page order, until there are `--max-routes` routes in all (default 8, at most 40). Routes you name are never cut.
- Hash-routed apps: name routes as `/#/settings` (or `/#!/settings`); discovery follows those links too. A plain anchor (`#main`) is never a route.
- Each route is captured once per scheme at 1440 (change with `--widths`), with no keyboard probe, states, pseudo-locale or reduced-motion pass: `capture` does those for the page being worked on.
- `--direction` checks each route against the contract and the product budgets across routes.
- `--schemes` lists the colour schemes to survey. The default is light, plus each scheme the direction declares.

Output in `--out`: `survey.md`, `survey.json`, and a folder per route (and per scheme when there are several) holding that route's `evidence.md` and screenshot. Route folders are made from the path with only letters, digits, `-` and `_`, so a route can never write outside `--out`. A folder is removed only when this run made it (a route that did not load, or landed on a page already measured); use a fresh `--out` for each survey.

## Reading survey.md

- **Routes**: each route's measured and uncertain findings and direction aspects off, with a link to its evidence.md. A route that redirected says where it landed; two routes that landed on the same page are measured once ("same page as").
- **Findings across routes** (check `survey`, measured): a product budget exceeded on the union of routes (`type_sizes_max`, `controls_max`), a theme that did not render, most routes landing on one page (a sign-in), a route that answered an HTTP error or did not load.
- **Product budgets**: declared against the union of routes. Radii are listed for the union too; a radius outside the contract is already a finding on its route.
- **Seen on more than one route**: findings grouped by their key. A contrast pair or a budget groups across pages; a finding tied to an element groups only where the element's path matches, so one component on many routes can still show as separate rows. It says "seen on N routes", never "shared component": check the code before fixing it in one place.
- **Inventory**: type sizes, faces, corner radii and button styles with the routes each is used on. "only /pricing" marks a one-off. A one-off is not a finding: a home hero is always a one-off. It is where to look when a budget is over.
- **No contract yet?** `atelier.py infer review/survey --out review/inferred` turns the survey into the contract the product already keeps, with its outliers ([contract.md](contract.md#inferring-the-contract-a-product-keeps)). Survey at two widths or more so a narrow layout's one-offs are found too.

Budgets and the inventory use the first scheme surveyed that rendered (a dark theme that never rendered hands them to the next); a scheme only changes colour (contract.md), so each other scheme adds its routes' colour checks and its own "seen on more than one route".

## Choosing routes

Pick routes that differ in kind, not instances of one template: the landing page, a list, a detail page, a form, settings, an empty state. Ten blog posts survey one template ten times.

Discovery is opt-in and conservative:

- same site only: the same scheme and host, or for a local site, files inside the first page's folder;
- the path only: queries and anchors are dropped, so `?action=delete` is never followed;
- pages only: no `.pdf`, images or other files;
- never a path that looks like an action (`logout`, `delete`, `cancel`, `disable`, `unsubscribe`, `revoke`, `reset`, `approve`, `checkout`, `pay`, `publish`, `impersonate`, and similar);
- never while signed in: with `--storage-state`, `--discover` stops the run, because a plain link in an app can still change data. Name signed-in routes with `--routes`;
- no form is submitted and nothing is clicked.

Discovery reads the first route's links, usually its navigation. Name deeper routes with `--routes`.

## Themes

`--scheme dark` on `capture` (and each scheme in a survey) emulates `prefers-color-scheme`. Many apps switch theme another way: a class on `<html>` (Tailwind's `dark:` with the class strategy, next-themes) or a stored setting read by a script before first paint. For those, add one of these hooks. They run before the page's own scripts, and only under the dark scheme:

| Flag | Does | For |
|---|---|---|
| `--dark-class dark` | adds the class to `<html>` | Tailwind class strategy, `.dark` / `.theme-dark` themes |
| `--dark-storage theme=dark` | sets a localStorage entry | next-themes (`theme=dark`) and apps that remember the choice |
| `--dark-script FILE` | runs a script you write | anything else (a `data-theme` attribute, a cookie) |

Read how the app switches before choosing (search for `classList`, `data-theme`, `localStorage` in its theme code). If the dark ground still did not render, the run says so in one finding instead of listing every light colour as off-palette.

## Signed-in pages

Dashboards usually sit behind a sign-in. Without one, every route redirects to the sign-in page; the survey reports that the routes landed on `/login` (when at least half of them did) and measures that page once. A route that answers 404 or another error is measured as the error page it shows and flagged.

To survey signed in, save a session once with Playwright, then pass it with `--storage-state` (to `capture` too):

```bash
python -c "from playwright.sync_api import sync_playwright as s
with s() as p:
    b = p.chromium.launch(headless=False); c = b.new_context(); pg = c.new_page(); pg.goto('http://localhost:3000/login')
    input('Sign in in the browser window, then press Enter here')
    c.storage_state(path='auth.json'); b.close()"
```

The file holds live session cookies:

- Keep it out of `review/` and out of version control (add it to `.gitignore`), and delete it after the run.
- Never sign in as a real customer.
- The tools read it in place, never copy it, and record only "signed in with --storage-state": not its path or contents.

Use a test account on a local or staging server. Discovery is refused while signed in: name each route, and choose pages that only show data.

## Limits

- One width per route (1440 unless `--widths` says otherwise); responsive problems are capture work.
- Sizes, button styles and radii are the union of what rendered at load. Menus, dialogs and states that need a click are not surveyed.
- The theme check compares grounds. A theme that changes only the ink or accent is not detected as missing.
- Same-page detection uses the URL each load lands on (for a redirect, its path without the query). A sign-in page shown without a redirect, at the requested URL and with status 200, is measured as if it were the route.
