# Typography

Type is usually the strongest identity signal and the main carrier of hierarchy. Decide it deliberately. No face is banned and none is safe by default: the question is always whether this face, set this way, serves this product.

## Choosing families

Start from roles, not fonts. List what the type must do: display moments, headings, running text, UI labels and controls, numerals and data, code, captions and metadata. Many products need one family; some need two; a third is justified only for a distinct job (code, data, a single display voice).

Evaluate each candidate on:

- **Character against the brief.** What does it say? Geometric sans reads constructed and neutral; humanist sans reads warm and readable; grotesque reads plain and factual; transitional or modern serif reads literary or formal; slab reads sturdy; mono reads technical, and belongs where things actually are code, data or measurement.
- **Proportions.** x-height, width and aperture. A large x-height and open apertures hold up at small UI sizes; a small x-height wants larger sizes and more leading.
- **Legibility at the sizes it will actually be used.** Test the real copy at real sizes. A display face that is beautiful at 72px may fail at 14px.
- **Numerals.** Does it have tabular and lining figures? Do 1, 7 and 0 disambiguate? Essential for any product with data.
- **Coverage.** Weights you need, italics, the languages and scripts the product ships in.
- **Availability, licence and performance.** Free (Google Fonts, Fontsource, open licence) or a foundry licence the client holds. Self-hosting a variable font usually costs less than loading several static weights. Name a paid upgrade in the report rather than using an unlicensed face.

Pairing works through contrast of one kind with harmony of another: a serif and a sans with similar proportions, or two sans of very different personalities with one used only for display. Two faces that are almost the same look like a mistake.

Common defaults (the platform sans, Inter, Geist, Roboto, a popular geometric display face) are fine when the rationale holds. Tune them: optical sizes where available, a real scale, tracking adjusted for size, tabular figures on.

## The scale

- Define a type scale of named roles (for example display, h1, h2, h3, body, small, label, caption) with size, line height, weight and tracking for each. Use the same role everywhere it applies.
- Adjacent steps must be clearly different; if two steps are less than about 1.15x apart they read as the same size set carelessly.
- Marketing and editorial surfaces can use a wide ratio (dramatic display sizes). Tools and dashboards want a compact ratio, because most text sits in a narrow band.
- Responsive display sizes use `clamp()` with a rem floor so text respects user zoom.
- Set sizes in rem and never put a px size on the root: the reader's text size setting then scales the text. Leave room for WCAG text spacing (line height 1.5, letters 0.12em, words 0.16em): no fixed heights on boxes of text. `capture --adapt` checks both.

## Setting text

- **Running text measure:** about 60–75 characters per line for reading; shorter for captions. Constrain with `max-width` in `ch`.
- **Line height:** around 1.45–1.6 for body; tighter (1.05–1.2) for large display; UI labels around 1.2–1.4.
- **Tracking:** slightly negative for large display sizes, neutral for body, slightly positive for small caps and very small labels. Uppercase labels need positive tracking; whether to use uppercase labels at all is a voice decision for the brief.
- **Weights:** use few, with clear jobs (for example 400 body, 600 emphasis and headings). Faux bold and faux italic are always wrong; load the real styles.
- **Headings:** balance multi-line headings (`text-wrap: balance`); avoid single-word last lines in display type (`text-wrap: pretty` for body).
- **Hierarchy:** build it from size, weight and space first; colour is a secondary signal.

## Numerals and data

- Use `font-variant-numeric: tabular-nums` wherever numbers are compared in columns, change live, or sit in tables, timers and prices in lists. This is the one place in this skill that rule is defined; other references point here.
- Lining figures for UI and data; old-style figures can suit editorial running text.
- Consider slashed zero (`font-feature-settings: "zero"`) where 0 and O can be confused (codes, IDs).
- Keep numeric formats consistent: same decimal places within a column, thousands separators per locale, units in the column header rather than repeated in each cell.

## OpenType and variable fonts

Use features the face offers when they help: ligatures for running text, case-sensitive forms for punctuation in all-caps, fractions for recipes and specs, stylistic sets when the brand wants a specific character form. Variable fonts allow precise weights (for example 450 for body on dark backgrounds) and optical size axes; use them, but keep the set of values small and named.

## Loading

Self-host or use a reliable CDN; preload the one or two files above the fold; `font-display: swap`; size-adjusted fallback metrics to limit layout shift; subset when the language set is known.

## Verify on render

- Hierarchy is obvious at a glance in the screenshot, without reading.
- No orphaned single words in display headings; no overflow at 390px.
- Numerals line up in every column.
- Body measure stays within range at 1440 and 1024.
- Only the intended families, weights and styles appear in the network panel or computed styles.
