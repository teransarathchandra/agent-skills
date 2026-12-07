# Layout and composition

Composition is how the screen guides the eye and the hand. Choose it from the content and the user's task, then hold it together with a grid and a spacing rhythm so that even varied sections feel like one design.

## Grid

- Choose the grid from the content, not from a habit of twelve columns. Running text wants a measure; a product grid wants a card width; a dashboard wants panels that align to data widths.
- Define columns, gutters and margins as tokens, with how they change per breakpoint.
- Cap the content container at wide viewports. At 1920 the margins grow; reading measure and component widths do not.
- Align edges deliberately: text blocks, images and controls share a small number of vertical lines. Most "messy" layouts are edge-alignment problems.
- Asymmetry is strong when it is anchored to the grid (text on columns 1–5, image on 7–12). Asymmetry without a grid looks accidental. Centring suits single messages and focused forms; it is weak for content that is scanned.

## Spacing rhythm

- One spacing scale (for example 4, 8, 12, 16, 24, 32, 48, 64, 96, 128) used everywhere.
- Proximity groups: tighter inside a group than between groups. More space above a heading than below it, so the heading belongs to what follows.
- Vertical rhythm on long pages: vary section density and scale deliberately (a dense section, then a quiet one), within one rhythm.
- Whitespace has a job: to group, to separate, to pace, or to give one element importance. If you cannot say which, the space is probably just empty.

## Hierarchy

- Decide the reading order before styling: first, second, third. Then make the first thing unmistakable through size, position, contrast or isolation, not all four at once.
- One focal point per view. Two equal focal points is none.
- The primary action sits where the eye arrives after understanding, not wherever there was room.
- Write the order down in the Compose plan (first, second, third, and the primary action), then check it on render: pass the primary action to `capture --primary` (shown, in the first view, uncovered and unlike the other controls there, at every width), look at each width's squint view for what the eye meets first, and read the `focus-order` and `reading-order` findings for anything a reordering layout shows in a different order than it is read ([evidence.md](evidence.md#capture-and-measure)).

## Density

Density is a property of the use scene:

- **Persuasion and reading:** low to medium. Fewer, larger elements; generous space; strong pacing.
- **Commerce:** medium. Scannable listings, consistent cards, clear price and option hierarchy.
- **Tools and dashboards:** medium to high. Compact rows and controls, but with clear grouping and a legible minimum type size (data-products.md).

Increase density by tightening spacing and using smaller type steps consistently, not by removing grouping.

## Section form

Each section's form comes from what it carries:

- Parallel equal items → a list or a single row of equal items.
- A process → a sequence with numbered steps only when order matters.
- A comparison → a table or side-by-side.
- One important example → a large feature with supporting notes.
- Proof → real quotes, real numbers, real logos only (patterns.md).

Varying form for its own sake is as generic as repeating it. Vary when the content varies.

## Layering and overlap

Overlap (type over image, an image breaking a column, a panel over a map) creates depth and connection. It needs: a clear z-order, preserved contrast, and a plan for how it resolves on small screens.

## Responsive composition

Design the small screen for its use scene, not as a squeezed desktop:

- Re-rank content: what does a person on a phone need first? It may differ from desktop.
- Navigation changes form (a menu, a bottom bar for app-like products, a simplified header).
- Tables need their own small-screen plan (data-products.md).
- Touch targets at least 44×44 CSS px.
- No horizontal page scroll at any width. Use `min-width: 0` on flex and grid children that contain long text, and `minmax(0, 1fr)` tracks.
- Check at the planned breakpoints and also between them (for example 1280 and 768), because layouts break at widths nobody captured.

## Verify on render

- At each viewport, the reading order in the screenshot matches the intended order.
- Edges align; the number of distinct left edges is small.
- No horizontal scroll, no clipped text, no overlapping controls (check the nav at 1024 and 390 especially).
- The primary action is visible without hunting.
