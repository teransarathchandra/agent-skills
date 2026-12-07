# Atelier 0.11: the page as its readers set it

Date: 2026-12-07. Builds on 0.10 (`2026-12-07-atelier-infer-contract.md`); a new kind of evidence beside 0.2's capture and the pseudo-locale pass.

## Problem

Every capture atelier makes shows the page the way its author sees it: default text size, default spacing, the author's colours. Many readers never see that page. They change their browsers:

- **Text spacing.** People with dyslexia or low vision widen letter, word and line spacing, with an extension or a user stylesheet. WCAG 2.1 made this a level AA criterion (1.4.12): content must survive line height 1.5, letter spacing 0.12em, word spacing 0.16em and paragraph spacing 2em.
- **Text size.** Every browser has a default text size setting. Text set in rem or em follows it; text set in px, or under a px size on the root, ignores it. A layout built for 16px can cut off or overlap text at 32px.
- **Contrast themes.** Windows contrast themes (forced colours) replace the author's palette with the reader's. A button whose only edge is its fill becomes plain text, and an SVG icon with a fixed fill can vanish into the theme's background.

The design decisions that break these are atelier's decisions: a fixed-height card, a px type scale, a borderless filled button, a brand-coloured icon. A design workflow that stands for "accessibility is never traded for decoration" checked none of them.

## Landscape

| Tool | What it does | Gap |
|---|---|---|
| WCAG 1.4.12 Understanding document and the text-spacing bookmarklet (w3.org/WAI/WCAG22/Understanding/text-spacing; Steve Faulkner's bookmarklet) | The test values and a bookmarklet that applies them | Manual: apply, then look for anything cut off |
| axe-core's `avoid-inline-spacing` (dequeuniversity.com/rules/axe/4.10/avoid-inline-spacing) and the W3C ACT rules on !important spacing in style attributes (w3.org/WAI/standards-guidelines/act/rules/78fd32) | Flag one precondition of 1.4.12: spacing a style attribute holds with !important | Neither applies the spacing, a text size or forced colours, so the breakage itself goes unmeasured; the ACT rule notes that a page can pass and still fail 1.4.12 |
| Chrome DevTools rendering panel (developer.chrome.com/docs/devtools/rendering/emulate-css) | Emulates `forced-colors: active` | One page, by eye; nothing says what broke |
| WCAG 1.4.4 Understanding and the US Access Board baseline 22 | Resize text 200%, "an evaluation of visual content after text has been resized" | Treated as manual; met by zoom, so px text passes even when it ignores the reader's setting |
| MDN and Microsoft's forced-colours guidance (developer.mozilla.org, `forced-colors`; blogs.windows.com, 2020-09-17) | Explains the failures: box shadows forced to none, backgrounds replaced, SVG fill not adjusted | Guidance, not measurement |

The probes behind this spec, in Chromium through Playwright:

- `forced_colors="active"` with a light and a dark `color_scheme` gives the white and the black contrast palette.
- Under it, a filled button without a border keeps no boundary.
- A transparent border is painted in the theme's text colour.
- An SVG's explicit fill is left as the author set it.
- `Page.setFontSizes` changes the default text size live and can be undone. rem, em and unset sizes follow it and px sizes do not, as a reader's setting behaves.

## Decisions

| Candidate | Decision | Why |
|---|---|---|
| `capture --adapt [spacing text contrast]`: each reader setting applied to the live page at the widest and narrowest widths, measured against the same page just before | **Built** | Atelier already captures and measures the page. The gap is the settings, and only what they newly break matters |
| Text spacing as a constructed stylesheet (`adoptedStyleSheets`) | **Built** | A `<style>` element is refused by a content security policy that forbids inline styles. The fixture proves it: the plain style tag fails its test |
| Text size by the DevTools protocol's `Page.setFontSizes` (16 to 32px) | **Built** | It is the reader's own setting, not an emulation. Root `font-size: 200%` would not reproduce a px root that ignores it, and zoom is the one adaptation already covered (390 wide is a reflow test) |
| Contrast themes in both palettes | **Built** | An icon that disappears on black is fine on white, and the other way round |
| New measurements in measure.js: text cut by an ancestor that hides overflow (both axes), text lines of different elements that cross, page overflow, each text element's size | **Built** | measure.js's clipped-text check only saw horizontal truncation. Spacing and size break text vertically |
| Lost boundary: a button or field whose fill or shadow was its edge has no border, outline or distinct fill in the theme | **Built** | The failure Microsoft's guidance leads with. Links are left out: the theme colours them as links |
| Icons: inline SVG at 8 to 128px (illustrations excluded) whose kept colour is under 3:1 on what is behind it in the theme, judged on the theme's canvas colour | **Built** | The second failure in the guidance. The canvas is read from the `Canvas` system colour. A page with no background is otherwise judged on white, which reported a white icon on a black theme at 1:1 (found on react.dev) |
| The undo check: measure again with the setting removed; a finding must be absent before and after | **Built** | The same principle as 0.9's self-check: never blame the reader's setting for content that moves on its own |
| px text as a share of characters, uncertain | **Built** | A fact about the design, not a WCAG failure (zoom still works), so it never fails the gate |
| These checks cannot be accepted | **Built** | text-spacing is WCAG 1.4.12; the other two are accessibility in practice |
| Scroll containers and fixed or sticky elements are not judged; each line is trimmed to what clipping ancestors show | **Built** | A reader can scroll to the rest; a fixed header overlaps text by design; text a box clips cannot overlap anything (13 false overlaps on MDN before this) |
| Overlaps judged by what paints at the crossing point (`elementsFromPoint`): nothing opaque may lie between the two texts | **Built** | A card stacked over another hides the text below; react.dev's 13 overlaps were all such cards. Text with `pointer-events: none` is missing from that stack, so it is reported without the check |
| Elements compared by their place in the probe's list, not by selector | **Built** | Selectors are labels: two cards share `div.card`, and one already cut would hide the other cut only by the setting |
| Whether the spacing took: each text element's computed spacing against WCAG's minimums. A style attribute's !important is a finding (what axe's rule flags, here measured); a layered !important is counted as not tested. The sheet matches with three ids' specificity (`:is(#_#_#_, *)`) | **Built** | An unapplied sheet measures nothing and would pass the page. A reader's own stylesheet beats an author's !important; an author-level sheet can only come near it |
| An aria-hidden SVG outside any control is decoration and not judged | **Built** | Losing it loses nothing; an icon in a button is checked whatever its aria-hidden |
| Real Windows contrast themes (Aquatic, Desert, Night sky) | Not built | Chromium emulates two palettes; the system colours of the others need Windows itself |
| Full-page zoom to 200% and 400% | Not built | It is reflow, which `--widths 320` or 390 already measures |
| `prefers-contrast: more` and `prefers-reduced-transparency` | Deferred | Few sites respond to them; there is nothing to measure unless the site opts in |
| Icon fonts and CSS background images in contrast themes | Deferred | An icon font's glyph is text and is forced like text; background images need pixel sampling |
| Adaptations in `survey` | Deferred | The survey stays quiet; adapt the page being worked on |

## Acceptance

- [x] A fixture plants one defect per check. Text spacing cuts a fixed-height card and pushes a non-wrapping toolbar sideways at 390. The doubled text size also overlaps a fixed-height teaser with the next block and leaves the px legal text at its size. A div button loses its boundary, a dark icon vanishes on black and a yellow icon on white. Each is found, at the right widths, and nothing else is.
- [x] Near misses stay clean: a box already truncated before the setting, a scroll container (alone and inside a box that hides overflow), a card stacked over text, a decorative graphic, a transparent-border button, a bordered button, a `currentColor` icon, a filled link, and a white icon on a page with no background in the dark theme.
- [x] Text spacing applies under a content security policy that refuses inline styles, and over an author !important of two classes. An inline !important is a finding; a layered one is counted as not tested.
- [x] Two cards with one selector: the one cut only by the setting is found.
- [x] Without `--adapt` the evidence is unchanged.
- [x] A theme that did not apply is said, never silently passed. A run that failed is a row, not a finding.
- [x] Content still changed after the setting is removed is left out and counted.
- [x] Each rule fails a test when removed (mutation pass).
- [x] Real sites: GOV.UK, react.dev, MDN and Stripe, with the cost of the pass measured.
