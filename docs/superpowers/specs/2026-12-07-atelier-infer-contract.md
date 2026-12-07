# Atelier 0.10: the contract a product already keeps

Date: 2026-12-07. Builds on 0.9 (`2026-12-06-atelier-source-tracing.md`), 0.8 (the gate) and 0.4 (survey).

## Problem

From 0.3 on, everything atelier measures against a design rests on the direction contract: the conformance table, direction findings at every width, the survey's product budgets, source traces of off-contract values, and the CI gate. All of that only works once someone has written the contract by hand.

On a new product the direction step writes it. Most real work is on products that already exist, and there nobody knows the contract:

- the faces, how many sizes, which radii and which button styles the product actually uses are spread across years of CSS;
- a hand-written contract either pins values the product never kept, so every route fails, or is so loose it checks nothing;
- the survey (0.4) already lists sizes, radii and button styles by route, but it is an inventory: nothing turns it into a contract, and nothing separates the system from the one-offs.

So the most capable parts of atelier were out of reach for the products that need them most.

## Landscape

| Tool | What it does | Gap |
|---|---|---|
| Dembrandt (github.com/dembrandt/dembrandt) | Renders a URL with Playwright and extracts colours, type, spacing and borders as confidence-scored tokens, with DTCG export | It extracts tokens, not a contract. Nothing checks the product against what it extracted or separates the system from drift across routes |
| Project Wallace design tokens (projectwallace.com/design-tokens) | Statically analyses CSS and lists every possible token: colours, sizes, families, line heights | Reads source, not the render: it cannot say which values the visitor sees, on which route, at which width |
| CSS Stats-style analysers | Counts of declarations, colours and sizes in a stylesheet | Statistics, not a system, and no check |
| Browser extensions (Design Token Extractor, CSS DNA and similar) | One page's computed values as JSON | One page, by hand |
| DTCG Format Module 2025.10 (designtokens.org/tr/2025.10/format/) | The first stable design token exchange format: `color` (`colorSpace`, `components`, `hex`), `dimension` (`value` and `unit` in px or rem), `fontFamily`; `$description` on tokens and groups; `.tokens.json` | A format, not a source of values |

The difference atelier can make: it infers an **enforceable** contract, not a token dump. The contract is checked against the same captures it came from, so the drift it names is exactly what `capture --direction` and the gate will hold the product to. It also uses agreement across routes to tell the system from one-offs.

## Decisions

The options were weighed against what earlier releases built and what a builder needs next.

| Candidate | Decision | Why |
|---|---|---|
| `infer`: the as-built contract from survey or capture evidence, offline | **Built** | evidence.json already keeps every width's raw measurement, so no new browser work is needed. It opens 0.3 to 0.9 to existing products |
| Consensus across routes: a value is system when it repeats (on two routes, or more than once on one route) | **Built** | One route's hero size or a single odd card is exactly what a contract should surface. Paint and text are weighed per route so a long page does not outvote the rest |
| Shares as thresholds: 1% of a route's paint for a colour, 1% of its text for a size, 2% of its characters for a face | **Built** | Below these on a single route, a value is a stray span. Each threshold is named in the outlier's "why" |
| The largest size on a route, and the face that sets it, are always kept | **Built** | A display size is a deliberate one-off; a heading face carries few characters |
| Role faces only when on every route | **Built** | Otherwise conformance would call the display face "not used" on a route without headings. Any other kept face goes to `extra_faces` |
| A colour that is a mix of two declared colours gets no entry | **Built** | That is how the palette check reads the contract: tints and hairlines are mixes |
| `on_accent` from text set on the accent; `muted` only for neutral text at 3:1 or more on the ground | **Built** | White button text is not secondary text. Found on the fixture's first run |
| Extra colours named by their `:root` custom property when every route defines one with that value | **Built** | The contract then follows the token, as contract.md recommends. A token missing on one route would become an uncertain finding there |
| `radii: [0]` when no rounded corner repeats | **Built** | An empty list switches the radius check off; `[0]` keeps square corners checked |
| Accent budget: the most any route paints, rounded up to the next percent | **Built** | A new page that paints more becomes a finding; nothing today does |
| The round trip, run by `infer` itself: every route and width checked against the inferred contract | **Built** | The drift report is the conformance code, so it cannot disagree with what capture will say |
| Dark and other schemes as colour overrides | **Built** | The contract allows only colours to change per scheme; the survey captures them |
| DTCG export (`tokens.tokens.json`) | **Built** | The format is stable since 2025.10, and the export is about 30 lines. It brings the system into Style Dictionary and design tools. Base scheme only: themes need the Resolver Module |
| Inferring `avoid` and `embrace` | Rejected | Which patterns a brand rejects is a judgment. An as-built "embrace" would bless every default |
| Overwriting `review/directions.json` | Refused | A person's contract is never replaced; `infer` only replaces a file it wrote |
| A fix plan from 0.9's traces (patches that replace off-contract values with the nearest declared one) | Deferred | Strong next step once products have contracts. The agent can already act on file, line and suggested value |
| Visual-weight ranking of the first viewport | Deferred | No reliable measure without heuristics the skill would have to defend as a verdict |

## Acceptance

- [x] The inferred contract passes `validate_direction` and loads with `--direction`.
- [x] A product that keeps one system infers a contract it passes: no outliers, no findings.
- [x] Planted one-offs are named as outliers, and the contract flags exactly them, on their route and width. The planted one-offs are a colour, a face, a radius, sizes, button styles, a heavy shadow and a radius only the 390 layout renders.
- [x] One capture keeps what repeats within it.
- [x] A dark scheme becomes colour overrides that its own routes pass.
- [x] Design Tokens follow the 2025.10 shapes, and no token name holds `{`, `}`, `.` or `$`.
- [x] A survey folder entry outside the survey folder is not read; a contract `infer` did not write is not overwritten; broken input exits 2 and writes nothing.
- [x] No absolute path in any written file.
- [x] Each rule fails a test when removed.
- [x] The fixture site end to end (survey, infer, capture with the inferred contract) and two real products (GOV.UK, react.dev), where a live capture with the inferred contract flagged exactly what `infer` predicted.
