# Colour

A palette belongs to the product when it comes from the product's world: its materials, place, subject, existing brand, or the conditions it is used in. A palette chosen because it is fashionable or "looks premium" belongs to no one. There is no default palette here: not blue, not purple, and not beige, black and gold.

## Finding the palette

1. **Start from what exists.** Brand colours, logo, packaging, photography, the physical product. Preserve deliberate brand colours.
2. **Read the world.** A ceramics studio's glaze tests and kiln brick; an air-quality monitor's dawn readings and warning ambers; a music tool's stage light. Pick colours from that world, then adjust them for screens.
3. **Decide light or dark from the use scene,** not the category. Who uses it, where, in what light, for how long. A trading floor at night and a planning tool in a sunny office want different grounds.
4. **Decide the colour temperature of the neutrals.** Neutrals are most of the screen. Tint them slightly toward the palette's hue (warm or cool) so the whole interface feels of one material. Pure grey is a choice too, for very technical products.
5. **Check for your own default.** Models drift toward a few "safe" families: purple-on-white, dark slate with neon, and now warm cream with near-black ink and one rust or red accent. If your palette lands in one of these, confirm the product's world really supplies it; otherwise move ground, ink or accent toward what the world actually offers. Your own recent work is a default too: when the user keeps the ledger, `atelier.py ledger check` compares the planned palette and faces with other projects (evidence.md).
6. **Choose accent strategy.** How much colour, where. Options range from one accent used only for primary actions and key data, to a richer palette where colour carries content (editorial, consumer, entertainment). Most product UIs want colour scarce in the chrome and meaningful in the content.

## The system

Define semantic tokens, never raw values in components. A practical set:

- **Surfaces:** `--bg` (page), `--surface-1` (panels), `--surface-2` (raised: menus, popovers), `--surface-sunken` (wells, inputs if needed). Each step is a small, consistent change in lightness, not a new hue.
- **Text:** `--text` (primary), `--text-muted` (secondary), `--text-faint` (disabled, placeholders that still meet contrast), `--text-on-accent`.
- **Lines:** `--border`, `--border-strong`, `--divider`.
- **Accent:** `--accent`, `--accent-hover`, `--accent-pressed`, `--accent-subtle` (tinted backgrounds).
- **Semantic states:** `--success`, `--warning`, `--danger`, `--info`, each with a text-safe version and a subtle background version. These must be distinguishable from the accent.
- **Data:** a categorical series palette and, if needed, sequential and diverging scales, defined separately from UI colours (data-products.md).
- **Focus:** a focus ring colour that contrasts with every surface it can sit on.

Work in a perceptual space (OKLCH) when adjusting lightness steps, so that equal steps look equal across hues.

## Contrast and accessibility

This is the one place these thresholds are defined; other references point here.

- Body text and essential UI text: at least **4.5:1** against its background (WCAG AA).
- Large text (about 24px regular or 19px bold and up) and meaningful non-text graphics (icons, input borders, chart marks, focus indicators): at least **3:1**.
- Placeholder and disabled text that a user needs to read still needs 4.5:1; truly inert disabled controls are exempt but should still be perceivable.
- Never use colour as the only signal: pair state colours with icons, text or shape.
- Contrast themes (forced colours) replace the palette with the reader's. A control whose only edge is a fill or shadow loses it: give it a border or outline, transparent in your palette, which the theme paints. Draw icons with `currentColor`. `capture --adapt` checks both (evidence.md, "User adaptations").
- While choosing tokens, check each planned pair with `atelier.py contrast FG BG …` (evidence.md) rather than estimating; a failing pair comes with the nearest colour that passes. Check status, chart and category colours with `atelier.py vision`. After building, check the actual rendered pairs, including text over images and tinted surfaces, from evidence.md's computed colours, not from memory.

## Dark and light

When both are needed, define both through the same tokens. Dark mode is not inverted light mode: lift surface lightness for elevation instead of shadows, reduce saturation of accents slightly, avoid pure black grounds under long-reading text, and re-check every contrast pair. Declare the dark colours in the contract's `schemes` (contract.md) and capture with `--scheme dark`, so the dark theme is measured, not assumed.

## Effects

Gradients, textures, grain and transparency are materials. Use them when the concept names them (a sunrise product, printed paper, frosted glass over a moving map), at a scale and frequency that keeps them special. Check text contrast over them at every viewport.

## Verify on render

- The screenshot reads as one palette, and colour is distributed as the brief's accent strategy specifies (scarce in chrome, or rich across content).
- State colours are distinguishable from each other and from the accent, including for common colour-vision deficiencies (check in greyscale as a quick proxy).
- Computed contrast meets the thresholds above for body, muted text, placeholders, buttons and focus rings (evidence.md's contrast table lists every rendered pair, lowest first).
- No off-token colours in evidence.md that the system did not intend, and no browser-default colours.
- Both themes, if shipped, were captured (`--scheme dark`) and checked.
