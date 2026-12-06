# Atelier 0.9: where each value comes from

Date: 2026-12-06. Builds on 0.8 (`2026-12-06-atelier-accepted-and-gate.md`).

## Problem

A measured finding says what is wrong and on which element: "corner radius 12px on 1 element(s); the direction allows 0, 4", at `main > section.cards > div.card`. It does not say where 12px is decided. The builder then searches the source, and often fixes the symptom:

- an override (`.card { border-radius: 4px !important }`) instead of the rule that set 12px;
- the wrong one of three rules matching the element;
- a hard-coded value where the real answer was a token (`--radius-lg`) defined once on `:root`;
- nothing at all, when the value comes from a Sass mixin, a CSS module or a utility class that no text search finds.

On a design system, where a value is decided matters as much as the value itself: it says whether the fix is the component, the token or the direction contract.

0.6 deferred mapping findings to source lines, because a heuristic mapping would be noise. That no longer holds. The browser's DevTools protocol reports the cascade as it actually resolved: which rules matched, in which order, from which stylesheet and range. Nothing has to be guessed.

## Landscape

| Tool | What it shows | Gap |
|---|---|---|
| Chrome DevTools, Styles pane | The matched rules for one selected element, the winner, and the source-mapped file and line | Manual, one element at a time; nothing connects it to a finding |
| Lighthouse, axe | The failing element's selector and snippet | No rule, file or line |
| Stylelint and similar linters | The file and line of a declaration, from the source | They see source, not the rendered page: they cannot say which declaration won on which element at which width |

Sources: developer.chrome.com/docs/devtools/css/reference; chromedevtools.github.io/devtools-protocol/tot/CSS (getMatchedStylesForNode); the DevTools frontend's CSSMatchedStyles (rules are walked from the end, in cascade order).

## Decisions

| Candidate | Decision | Why |
|---|---|---|
| Trace on the live page, at each width and inside each state's own context, through `CSS.getMatchedStylesForNode` | **Built** | Media queries and a state's DOM exist only there; a second pass would load a different page |
| Trace the exact element measure.js measured (a reference kept in the page), not its selector | **Built** | measure.js selectors are labels, not unique paths: on react.dev 29 of 40 did not resolve, and a resolved one can be another element |
| Trace only what becomes a finding: the same analysis runs on the live measurement first | **Built** | About 25 ms an element on a large site; tracing every colour and box would add seconds per width. Capped at 40 a width or state, and a capped finding says so |
| Families: corner radius, box, text and drop shadows, text, background and border colours (contrast, off-token, the direction's palette) | **Built** | The values a direction decides. Placeholder, focus, target size, pseudo-elements and shadow DOM are deferred |
| The winner by the cascade: rules in the protocol's order (layers, media and source order included), the style attribute above normal rules, `!important` above that (layered important rules in reverse), an important style attribute above all; inherited text colour from the nearest ancestor that sets it, walking past `inherit`, `unset` and `currentColor` | **Built** | Probed on a fixture with each case, at 1440 and 390. A reset's `a { color: inherit }` reproduces any colour, so the self-check cannot catch it: it is never the source |
| `currentColor` in a border, shadow or background: the rule, plus where the text colour it repeats is decided | **Built** | The fix is the text colour, or replacing `currentColor` |
| A merged finding whose narrower width is set by another rule (a media query) shows both | **Built** | Fixing one leaves the other |
| The direction's findings are traced before contrast and token findings within the cap | **Built** | They are what 0.9 is for; a page with many failing text colours would otherwise cap them out |
| Self-check: the winner must reproduce the rendered value on that element, or the finding is "not traced" | **Built** | A confident wrong line is worse than none. The fixture's animated radius proves the check: the static rule says 4px, the page shows 17px |
| `var()`: the declaration and where each custom property it uses is defined, with its value | **Built** | The fix for a direction finding is usually the token |
| Source maps (v3, read from a `data:` URI or the origin of the address being captured, at most 5 MB read as a stream, never `sourcesContent`) | **Built** | Sass, PostCSS, CSS modules and Vite all map to the original line. The origin is the one the user gave, not the stylesheet's: a page that links a stylesheet from an internal host cannot make the capture fetch from it. Any other address, a local file and a redirect are refused |
| Vite's `data-vite-dev-id` | **Built** | Names the file of each `<style>` the dev server injects, when no map is turned on |
| Paths never absolute: relative to the working folder, a path on the target's own site, or the last two parts (including another machine's path, from a dev server in a container) | **Built** | Evidence travels; a home folder in it would leak who ran it |
| Findings' keys and text unchanged; the trace is a new `source` field | **Built** | 0.8's acceptances and baselines match keys |
| `check --format github` adds `file=` and `line=` when the file exists in the working folder | **Built** | The annotation lands on the line in the pull request's diff |
| `--no-trace` | **Built** | Old browsers, or a run where seconds matter |
| Mapping JavaScript-in-CSS (styled-components, Emotion) to component source | Deferred | Their sheets are built by scripts and carry no position; reported as such |
| Tracing in `survey` | Deferred | The survey stays quiet; trace on the page being worked on |

## Acceptance

- [x] On a fixture with one element per cascade case, each finding is traced to the right rule, file and line: a later rule, a lower-specificity `!important`, the style attribute (normal and important), `@layer`, a longhand on one corner, the `background` and `border` shorthands, inherited text colour two levels up, a media query at 390 only, a `<style>` in the page, a `<style>` with Vite's dev id (in the HTML and added by a script), a script-built sheet, and the browser's default.
- [x] A Sass source map written by Dart Sass resolves to the `.scss` line.
- [x] A token names where it is defined and its value.
- [x] A value an animation holds is "not traced", not traced to the static rule.
- [x] A map on a local file is refused; a cross-origin, a link-local or another port's map is never fetched, nor one beside a stylesheet on an internal host; a map over 5 MB is refused before it is all read.
- [x] `color: inherit` is never the source; `currentColor` names where the text colour is decided.
- [x] A narrower width's own rule is kept; the direction's findings are traced first.
- [x] A state's finding is traced in the state.
- [x] Keys and text are the same with and without tracing; no absolute path or home folder in any written file.
- [x] GitHub annotations carry `file=` and `line=` for files in the working folder, and nothing else.
- [x] Each mechanism fails a test when removed.
- [x] A real dev server: Vite with Sass and `css.devSourcemap`, traced to the `.scss` and token lines. A real site without maps: react.dev, traced to its served stylesheet.
